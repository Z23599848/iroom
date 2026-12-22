"""Opt-in real PostgreSQL experiment. Never point at a production database."""
import os
from pathlib import Path
import secrets
import subprocess
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]


class PostgresLabTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if (os.environ.get("IROOM_POSTGRES_LAB") != "1"
                or os.environ.get("PGDATABASE") != "iroom_lab"
                or os.environ.get("PGHOST") not in {"127.0.0.1", "localhost"}
                or os.environ.get("PGUSER") != "postgres"):
            raise RuntimeError("Use a fresh local iroom_lab database with explicit opt-in")
        cls.password = secrets.token_hex(24)
        cls.admin = dict(os.environ, PGOPTIONS="-c statement_timeout=15000")
        cls.app = dict(cls.admin, PGUSER="iroom_lab_app", PGPASSWORD=cls.password)
        result = cls.query((ROOT / "experiments/postgres/schema.sql").read_text(),
                           env=cls.admin)
        if result.returncode:
            raise RuntimeError(result.stderr)
        result = cls.query("ALTER ROLE iroom_lab_app PASSWORD '" + cls.password + "';",
                           env=cls.admin)
        if result.returncode:
            raise RuntimeError("Could not provision ephemeral lab login")
        version = cls.query("SHOW server_version;", env=cls.admin)
        if version.returncode or not version.stdout.startswith("17."):
            raise RuntimeError("Expected PostgreSQL 17")
        print("Database version:", version.stdout.strip())

    @staticmethod
    def command():
        return ["psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1", "-v", "VERBOSITY=verbose"]

    @classmethod
    def query(cls, sql, env=None):
        return subprocess.run(cls.command(), input=sql, text=True, capture_output=True,
                              env=env if env is not None else cls.app, timeout=20)

    @staticmethod
    def scoped(sql, tenant="a"):
        return "BEGIN; SET LOCAL iroom.tenant = '" + tenant + "'; " + sql + "; COMMIT;"

    @staticmethod
    def insert(ident, start="18:00", end="19:00", tenant="a", table="main",
               status="confirmed"):
        # Constants and synthetic fixtures only, never untrusted user input.
        return ("INSERT INTO lab.reservations VALUES ('" + tenant + "','venue','"
                + table + "','" + ident + "','2027-01-01 " + start + "Z','2027-01-01 "
                + end + "Z','" + status + "')")

    def success(self, sql, env=None):
        result = self.query(sql, env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def denied(self, sql, state):
        result = self.query(sql)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(state + ":", result.stderr)

    def test_role_is_not_owner_or_bypass(self):
        self.assertEqual(self.success(
            "SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb FROM pg_roles "
            "WHERE rolname=current_user;"), "f|f|f|f")
        self.assertEqual(self.success(
            "SELECT tableowner FROM pg_tables WHERE schemaname='lab' AND tablename='reservations';"),
            "postgres")
        self.denied("SET ROLE postgres;", "42501")

    def test_missing_context_and_reset(self):
        self.assertEqual(self.success("SELECT count(*) FROM lab.reservations;"), "0")
        self.denied(self.insert("missing-context", "22:00", "23:00") + ";", "42501")
        self.assertEqual(self.success(self.scoped("SELECT count(*) FROM lab.reservations WHERE id='seed-a'")
                                     + " SELECT count(*) FROM lab.reservations;"), "1\n0")

    def test_tenant_reads_and_writes(self):
        sql = "SELECT id FROM lab.reservations WHERE id IN ('seed-a','seed-b') ORDER BY id"
        self.assertEqual(self.success(self.scoped(sql)), "seed-a")
        self.assertEqual(self.success(self.scoped(sql, "b")), "seed-b")
        self.denied(self.scoped(self.insert("foreign-insert", "22:00", "23:00", tenant="b")),
                    "42501")
        self.assertEqual(self.success(self.scoped(
            "WITH changed AS (UPDATE lab.reservations SET status='cancelled' "
            "WHERE id='seed-b' RETURNING id) SELECT count(*) FROM changed")), "0")
        self.denied(self.scoped("UPDATE lab.reservations SET tenant_id='b' WHERE id='seed-a'"),
                    "42501")
        self.denied(self.scoped("DELETE FROM lab.reservations WHERE id='seed-a'"), "42501")

    def test_foreign_inventory_and_invalid_interval(self):
        self.denied(self.scoped(self.insert("wrong-inventory", "22:00", "23:00",
                                            table="foreign-only")), "23503")
        self.denied(self.scoped(self.insert("bad-interval", "22:00", "22:00")), "23514")

    def test_overlap_adjacency_and_cancelled(self):
        self.denied(self.scoped(self.insert("overlap", "18:30", "19:30")), "23P01")
        self.success(self.scoped(self.insert("adjacent", "19:00", "20:00")))
        self.success(self.scoped(self.insert("cancelled", "18:30", "19:30",
                                             status="cancelled")))
        self.success(self.scoped(self.insert("to-cancel", "20:00", "21:00")))
        self.success(self.scoped("UPDATE lab.reservations SET status='cancelled' "
                                 "WHERE id='to-cancel'"))
        self.success(self.scoped(self.insert("rebook", "20:00", "21:00")))

    def test_concurrent_overlapping_transactions(self):
        env = dict(self.app, PGAPPNAME="iroom-lab-first-writer")
        first = subprocess.Popen(self.command(), stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 text=True, env=env)
        try:
            first.stdin.write(self.scoped(self.insert("race-1", table="race")
                                          + "; SELECT pg_sleep(5)") + "\n")
            first.stdin.close()
            first.stdin = None
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                active = self.success("SELECT count(*) FROM pg_stat_activity "
                                      "WHERE application_name='iroom-lab-first-writer' "
                                      "AND wait_event='PgSleep';", self.admin)
                if active == "1":
                    break
                time.sleep(0.05)
            else:
                self.fail("Could not observe first open transaction")
            second = self.query(self.scoped(self.insert("race-2", table="race")))
            _, err = first.communicate(timeout=20)
            self.assertEqual(first.returncode, 0, err)
            self.assertNotEqual(second.returncode, 0, second.stdout)
            self.assertIn("23P01:", second.stderr)
            self.assertEqual(self.success(self.scoped(
                "SELECT count(*) FROM lab.reservations WHERE table_id='race'")), "1")
        finally:
            if first.poll() is None:
                first.kill()
                first.communicate(timeout=5)

    def test_documented_context_trust_limitation(self):
        # A SQL-capable app login can set another tenant. RLS protects against
        # omitted filters, NOT an attacker who controls arbitrary SQL.
        self.assertEqual(self.success(self.scoped(
            "SELECT id FROM lab.reservations WHERE id='seed-b'", "b")), "seed-b")
