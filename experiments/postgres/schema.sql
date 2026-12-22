-- Ephemeral synthetic database only; never apply to production.
BEGIN;
CREATE EXTENSION btree_gist;
CREATE ROLE iroom_lab_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
CREATE SCHEMA lab;
REVOKE ALL ON SCHEMA lab FROM PUBLIC;
GRANT USAGE ON SCHEMA lab TO iroom_lab_app;
CREATE TABLE lab.inventory (
    tenant_id text NOT NULL,
    venue_id text NOT NULL,
    table_id text NOT NULL,
    PRIMARY KEY (tenant_id, venue_id, table_id)
);
CREATE TABLE lab.reservations (
    tenant_id text NOT NULL,
    venue_id text NOT NULL,
    table_id text NOT NULL,
    id text NOT NULL,
    starts_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL,
    status text NOT NULL CHECK (status IN ('confirmed', 'cancelled')),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, venue_id, table_id)
        REFERENCES lab.inventory (tenant_id, venue_id, table_id),
    CHECK (starts_at < ends_at),
    EXCLUDE USING gist (
        tenant_id WITH =, venue_id WITH =, table_id WITH =,
        tstzrange(starts_at, ends_at, '[)') WITH &&
    ) WHERE (status = 'confirmed')
);
INSERT INTO lab.inventory VALUES ('a','venue','main'), ('b','venue','main'),
    ('a','venue','race'), ('b','venue','foreign-only');
INSERT INTO lab.reservations VALUES
    ('a','venue','main','seed-a','2027-01-01 18:00Z','2027-01-01 19:00Z','confirmed'),
    ('b','venue','main','seed-b','2027-01-01 18:00Z','2027-01-01 19:00Z','confirmed');
ALTER TABLE lab.inventory ENABLE ROW LEVEL SECURITY;
ALTER TABLE lab.inventory FORCE ROW LEVEL SECURITY;
ALTER TABLE lab.reservations ENABLE ROW LEVEL SECURITY;
ALTER TABLE lab.reservations FORCE ROW LEVEL SECURITY;
CREATE POLICY inventory_scope ON lab.inventory TO iroom_lab_app
    USING (tenant_id = NULLIF(current_setting('iroom.tenant', true), ''));
CREATE POLICY reservation_scope ON lab.reservations TO iroom_lab_app
    USING (tenant_id = NULLIF(current_setting('iroom.tenant', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('iroom.tenant', true), ''));
GRANT SELECT ON lab.inventory TO iroom_lab_app;
GRANT SELECT, INSERT, UPDATE ON lab.reservations TO iroom_lab_app;
COMMIT;
