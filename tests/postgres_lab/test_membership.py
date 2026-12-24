"""Opt-in persistent membership experiment against a fresh local PostgreSQL lab."""
import os
from pathlib import Path
import secrets
import subprocess
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]


class PersistentMembershipTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if (os.environ.get("IROOM_POSTGRES_LAB") != "1"
                or os.environ.get("PGDATABASE") != "iroom_lab"
                or os.environ.get("PGHOST") not in {"127.0.0.1", "localhost"}
                or os.environ.get("PGUSER") != "postgres"):
            raise RuntimeError("Fresh local iroom_lab and explicit opt-in required")
        password = secrets.token_hex(24)
        cls.admin = dict(os.environ, PGOPTIONS="-c statement_timeout=15000")
        cls.app = dict(cls.admin, PGUSER="iroom_membership_executor", PGPASSWORD=password)
        result = cls.query((ROOT / "experiments/postgres/membership.sql").read_text(), cls.admin)
        if result.returncode:
            raise RuntimeError(result.stderr)
        result = cls.query("ALTER ROLE iroom_membership_executor PASSWORD '" + password + "';", cls.admin)
        if result.returncode:
            raise RuntimeError("Could not provision ephemeral executor")
        result = cls.query("SHOW server_version;", cls.admin)
        if result.returncode or not result.stdout.startswith("17."):
            raise RuntimeError("Expected PostgreSQL 17")
        print("Membership database version:", result.stdout.strip())

    @staticmethod
    def command():
        return ["psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1", "-v", "VERBOSITY=verbose"]

    @classmethod
    def query(cls, sql, env=None):
        return subprocess.run(cls.command(), input=sql, text=True, capture_output=True,
                              env=env if env is not None else cls.app, timeout=20)

    def ok(self, sql, env=None):
        result = self.query(sql, env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def denied(self, sql, state="42501", env=None):
        result = self.query(sql, env)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(state + ":", result.stderr)

    def test_executor_cannot_bypass_functions(self):
        self.assertEqual(self.ok(
            "SELECT rolsuper,rolbypassrls,rolcreaterole,rolcreatedb FROM pg_roles WHERE rolname=current_user;"),
            "f|f|f|f")
        for sql in (
            "SELECT * FROM membership_lab.memberships;",
            "SELECT * FROM membership_lab.reservations;",
            "SELECT * FROM membership_lab.audit;",
            "UPDATE membership_lab.memberships SET role='owner';",
            "UPDATE membership_lab.reservations SET status='cancelled';",
            "DELETE FROM membership_lab.audit;",
            "SELECT membership_lab.require_scope('owner','a','one',false);",
            "SET ROLE iroom_membership_owner;",
            "CREATE TABLE membership_lab.untrusted(x int);",
        ):
            with self.subTest(sql=sql):
                self.denied(sql)
        self.assertEqual(self.ok(
            "SELECT rolcanlogin,rolsuper,rolbypassrls FROM pg_roles WHERE rolname='iroom_membership_owner';"),
            "f|f|f")

    def test_membership_and_venue_scope(self):
        for actor in ("host", "manager", "reader"):
            self.assertEqual(self.ok(
                f"SELECT count(*) FROM membership_lab.list_reservations('{actor}','a','one');"), "3")
            self.denied(f"SELECT * FROM membership_lab.list_reservations('{actor}','a','two');")
            self.denied(f"SELECT * FROM membership_lab.list_reservations('{actor}','b','one');")
        self.assertEqual(self.ok(
            "SELECT reservation_id FROM membership_lab.list_reservations('owner','a','two');"), "a-other")
        self.assertEqual(self.ok(
            "SELECT reservation_id FROM membership_lab.list_reservations('owner','b','one');"), "b-seed")
        self.denied("SELECT membership_lab.cancel_reservation('owner','b','one','b-seed');")

    def test_missing_revoked_and_unknown_identity(self):
        for actor in ("NULL", "''", "'unknown'", "'revoked'"):
            self.denied(f"SELECT * FROM membership_lab.list_reservations({actor},'a','one');")
        self.denied("SELECT * FROM membership_lab.list_reservations('owner','a','missing');")

    def test_bounded_keyset_pagination(self):
        self.assertEqual(self.ok(
            "SELECT reservation_id FROM membership_lab.list_reservations('host','a','one',NULL,1);"),
            "a-seed")
        self.assertEqual(self.ok(
            "SELECT reservation_id FROM membership_lab.list_reservations('host','a','one','a-seed',1);"),
            "cancel-me")
        for limit in ("0", "101", "NULL"):
            self.denied(f"SELECT * FROM membership_lab.list_reservations('host','a','one',NULL,{limit});",
                        "22023")

    def test_cross_scope_cancellation_and_read_only(self):
        self.denied("SELECT membership_lab.cancel_reservation('reader','a','one','a-seed');")
        for ident in ("a-other", "b-seed", "unknown"):
            self.assertEqual(self.ok(
                f"SELECT membership_lab.cancel_reservation('host','a','one','{ident}');"), "f")
        self.assertEqual(self.ok(
            "SELECT count(*) FROM membership_lab.reservations "
            "WHERE id IN ('a-other','b-seed','a-seed') AND status='confirmed';", self.admin), "3")
        self.assertEqual(self.ok(
            "SELECT count(*) FROM membership_lab.audit WHERE reservation_id IN "
            "('a-other','b-seed','a-seed','unknown');", self.admin), "0")

    def test_atomic_cancellation_and_single_audit(self):
        sql = "SELECT membership_lab.cancel_reservation('host','a','one','cancel-me');"
        self.assertEqual(self.ok(sql), "t")
        self.assertEqual(self.ok(sql), "f")
        self.assertEqual(self.ok(
            "SELECT status FROM membership_lab.reservations WHERE id='cancel-me';", self.admin),
            "cancelled")
        self.assertEqual(self.ok(
            "SELECT tenant_id,venue_id,actor_id,action FROM membership_lab.audit "
            "WHERE reservation_id='cancel-me';", self.admin), "a|one|host|reservation.cancel")

    def test_rollback_restores_reservation_and_audit(self):
        self.assertEqual(self.ok(
            "BEGIN; SELECT membership_lab.cancel_reservation('host','a','one','rollback-me'); ROLLBACK;"), "t")
        self.assertEqual(self.ok(
            "SELECT status FROM membership_lab.reservations WHERE id='rollback-me';", self.admin),
            "confirmed")
        self.assertEqual(self.ok(
            "SELECT count(*) FROM membership_lab.audit WHERE reservation_id='rollback-me';", self.admin), "0")

    def test_revocation_serializes_with_authorized_transaction(self):
        env = dict(self.app, PGAPPNAME="iroom-membership-active-transaction")
        first = subprocess.Popen(self.command(), stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        try:
            first.stdin.write("BEGIN; SELECT count(*) FROM membership_lab.list_reservations("
                              "'race','a','one'); SELECT pg_sleep(5); COMMIT;\n")
            first.stdin.close()
            first.stdin = None
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                active = self.ok("SELECT count(*) FROM pg_stat_activity WHERE "
                                 "application_name='iroom-membership-active-transaction' "
                                 "AND wait_event='PgSleep';", self.admin)
                if active == "1":
                    break
                time.sleep(0.05)
            else:
                self.fail("Could not observe authorized transaction")
            update = "UPDATE membership_lab.memberships SET active=false WHERE tenant_id='a' AND user_id='race';"
            self.denied("SET lock_timeout='250ms'; " + update, "55P03", self.admin)
            self.denied("SET lock_timeout='250ms'; DELETE FROM membership_lab.assignments "
                        "WHERE tenant_id='a' AND user_id='race' AND venue_id='one';", "55P03", self.admin)
            _, err = first.communicate(timeout=20)
            self.assertEqual(first.returncode, 0, err)
            self.ok(update, self.admin)
            self.denied("SELECT * FROM membership_lab.list_reservations('race','a','one');")
        finally:
            if first.poll() is None:
                first.kill()
                first.communicate(timeout=5)

    def test_trusted_actor_limitation_explicit(self):
        # Executor credentials are NOT end-user identity. A compromised
        # executor can supply an authorized actor; no arbitrary client access.
        self.assertEqual(self.ok(
            "SELECT reservation_id FROM membership_lab.list_reservations('owner','a','two');"), "a-other")
