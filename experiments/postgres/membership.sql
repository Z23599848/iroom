-- EXP-0003: isolated synthetic database only, not a production migration.
BEGIN;
CREATE ROLE iroom_membership_owner NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
CREATE ROLE iroom_membership_executor LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
CREATE SCHEMA membership_lab AUTHORIZATION iroom_membership_owner;
REVOKE ALL ON SCHEMA membership_lab FROM PUBLIC;
SET LOCAL ROLE iroom_membership_owner;
CREATE TABLE membership_lab.users (id text PRIMARY KEY);
CREATE TABLE membership_lab.tenants (id text PRIMARY KEY);
CREATE TABLE membership_lab.venues (
    tenant_id text NOT NULL REFERENCES membership_lab.tenants(id),
    id text NOT NULL, PRIMARY KEY (tenant_id,id)
);
CREATE TABLE membership_lab.memberships (
    tenant_id text NOT NULL REFERENCES membership_lab.tenants(id),
    user_id text NOT NULL REFERENCES membership_lab.users(id),
    role text NOT NULL CHECK (role IN ('owner','manager','host','read_only')),
    active boolean NOT NULL DEFAULT true,
    PRIMARY KEY (tenant_id,user_id)
);
CREATE TABLE membership_lab.assignments (
    tenant_id text NOT NULL, user_id text NOT NULL, venue_id text NOT NULL,
    PRIMARY KEY (tenant_id,user_id,venue_id),
    FOREIGN KEY (tenant_id,user_id) REFERENCES membership_lab.memberships(tenant_id,user_id),
    FOREIGN KEY (tenant_id,venue_id) REFERENCES membership_lab.venues(tenant_id,id)
);
CREATE TABLE membership_lab.reservations (
    tenant_id text NOT NULL, venue_id text NOT NULL, id text NOT NULL,
    status text NOT NULL CHECK (status IN ('confirmed','cancelled')),
    PRIMARY KEY (tenant_id,id),
    FOREIGN KEY (tenant_id,venue_id) REFERENCES membership_lab.venues(tenant_id,id)
);
CREATE INDEX reservation_venue_idx ON membership_lab.reservations(tenant_id,venue_id,id);
CREATE TABLE membership_lab.audit (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id text NOT NULL, venue_id text NOT NULL, actor_id text NOT NULL,
    reservation_id text NOT NULL, action text NOT NULL CHECK (action='reservation.cancel'),
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

-- All references qualified, fixed trusted search path, no dynamic SQL.
-- Row locks serialize membership/assignment revocation with the operation.
CREATE FUNCTION membership_lab.require_scope(p_actor text, p_tenant text,
    p_venue text, p_write boolean) RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, pg_temp AS $$
DECLARE v_role text;
BEGIN
    IF p_actor IS NULL OR p_actor='' OR p_tenant IS NULL OR p_venue IS NULL
       OR p_write IS NULL THEN
        RAISE EXCEPTION 'Access denied' USING ERRCODE='42501';
    END IF;
    SELECT m.role INTO v_role FROM membership_lab.memberships m
      WHERE m.user_id=p_actor AND m.tenant_id=p_tenant AND m.active
      FOR SHARE;
    IF NOT FOUND OR (p_write AND v_role='read_only') THEN
        RAISE EXCEPTION 'Access denied' USING ERRCODE='42501';
    END IF;
    PERFORM 1 FROM membership_lab.venues v
      WHERE v.tenant_id=p_tenant AND v.id=p_venue FOR SHARE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Access denied' USING ERRCODE='42501';
    END IF;
    IF v_role <> 'owner' THEN
        PERFORM 1 FROM membership_lab.assignments a
          WHERE a.tenant_id=p_tenant AND a.user_id=p_actor AND a.venue_id=p_venue
          FOR SHARE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Access denied' USING ERRCODE='42501';
        END IF;
    END IF;
END;
$$;

CREATE FUNCTION membership_lab.list_reservations(p_actor text, p_tenant text,
    p_venue text, p_after text DEFAULT NULL, p_limit integer DEFAULT 100)
RETURNS TABLE(reservation_id text, reservation_status text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    PERFORM membership_lab.require_scope(p_actor,p_tenant,p_venue,false);
    IF p_limit IS NULL OR p_limit < 1 OR p_limit > 100 THEN
        RAISE EXCEPTION 'Invalid page size' USING ERRCODE='22023';
    END IF;
    RETURN QUERY SELECT r.id,r.status FROM membership_lab.reservations r
      WHERE r.tenant_id=p_tenant AND r.venue_id=p_venue
        AND (p_after IS NULL OR r.id>p_after)
      ORDER BY r.id LIMIT p_limit;
END;
$$;

CREATE FUNCTION membership_lab.cancel_reservation(p_actor text, p_tenant text,
    p_venue text, p_id text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    PERFORM membership_lab.require_scope(p_actor,p_tenant,p_venue,true);
    UPDATE membership_lab.reservations r SET status='cancelled'
      WHERE r.tenant_id=p_tenant AND r.venue_id=p_venue
        AND r.id=p_id AND r.status='confirmed';
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO membership_lab.audit(tenant_id,venue_id,actor_id,reservation_id,action)
      VALUES (p_tenant,p_venue,p_actor,p_id,'reservation.cancel');
    RETURN true;
END;
$$;

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA membership_lab FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA membership_lab FROM PUBLIC;
GRANT USAGE ON SCHEMA membership_lab TO iroom_membership_executor;
GRANT EXECUTE ON FUNCTION membership_lab.list_reservations(text,text,text,text,integer),
    membership_lab.cancel_reservation(text,text,text,text) TO iroom_membership_executor;

INSERT INTO membership_lab.users VALUES ('owner'),('host'),('reader'),('revoked'),('race'),('manager');
INSERT INTO membership_lab.tenants VALUES ('a'),('b');
INSERT INTO membership_lab.venues VALUES ('a','one'),('a','two'),('b','one');
INSERT INTO membership_lab.memberships VALUES
    ('a','owner','owner',true), ('a','host','host',true),
    ('a','reader','read_only',true), ('a','revoked','host',false),
    ('a','race','host',true), ('a','manager','manager',true),
    ('b','owner','read_only',true);
INSERT INTO membership_lab.assignments VALUES
    ('a','host','one'),('a','reader','one'),('a','revoked','one'),
    ('a','race','one'),('a','manager','one'),('b','owner','one');
INSERT INTO membership_lab.reservations VALUES
    ('a','one','a-seed','confirmed'),('a','two','a-other','confirmed'),
    ('b','one','b-seed','confirmed'),('a','one','cancel-me','confirmed'),
    ('a','one','rollback-me','confirmed');
RESET ROLE;
COMMIT;
