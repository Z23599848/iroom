"""Independent hospitality domain prototype; not an authenticated API."""
from contextlib import contextmanager
from datetime import datetime, timezone
import sqlite3
from uuid import uuid4

SCHEMA = """
CREATE TABLE IF NOT EXISTS tenants (
 id TEXT PRIMARY KEY, name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS venues (
 tenant_id TEXT NOT NULL REFERENCES tenants(id), id TEXT NOT NULL,
 name TEXT NOT NULL, PRIMARY KEY (tenant_id,id)
);
CREATE TABLE IF NOT EXISTS dining_tables (
 tenant_id TEXT NOT NULL, venue_id TEXT NOT NULL, id TEXT NOT NULL,
 label TEXT NOT NULL, capacity INTEGER NOT NULL CHECK(capacity > 0),
 PRIMARY KEY (tenant_id,venue_id,id),
 FOREIGN KEY (tenant_id,venue_id) REFERENCES venues(tenant_id,id)
);
CREATE TABLE IF NOT EXISTS guests (
 tenant_id TEXT NOT NULL REFERENCES tenants(id), id TEXT NOT NULL,
 name TEXT NOT NULL, PRIMARY KEY (tenant_id,id)
);
CREATE TABLE IF NOT EXISTS reservations (
 tenant_id TEXT NOT NULL, venue_id TEXT NOT NULL, id TEXT NOT NULL,
 table_id TEXT NOT NULL, guest_id TEXT NOT NULL,
 starts_at TEXT NOT NULL, ends_at TEXT NOT NULL,
 party_size INTEGER NOT NULL CHECK(party_size > 0),
 status TEXT NOT NULL CHECK(status IN ('confirmed','cancelled')),
 CHECK(starts_at < ends_at),
 PRIMARY KEY (tenant_id,id),
 FOREIGN KEY (tenant_id,venue_id,table_id)
 REFERENCES dining_tables(tenant_id,venue_id,id),
 FOREIGN KEY (tenant_id,guest_id) REFERENCES guests(tenant_id,id)
);
CREATE INDEX IF NOT EXISTS reservation_overlap
 ON reservations(tenant_id,venue_id,table_id,status,starts_at,ends_at);
"""


class Conflict(ValueError):
    """Requested reservation conflicts with inventory."""


def utc(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timezone-aware datetime required")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


class Store:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, isolation_level=None, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def _insert(self, sql, args):
        ident = str(uuid4())
        self.db.execute(sql, (*args, ident))
        return ident

    def tenant(self, name):
        return self._insert("INSERT INTO tenants(name,id) VALUES (?,?)", (name,))

    def venue(self, tenant, name):
        return self._insert(
            "INSERT INTO venues(tenant_id,name,id) VALUES (?,?,?)",
            (tenant, name),
        )

    def table(self, tenant, venue, label, capacity):
        if type(capacity) is not int or capacity < 1:
            raise ValueError("Positive integer capacity required")
        return self._insert(
            "INSERT INTO dining_tables(tenant_id,venue_id,label,capacity,id)"
            " VALUES (?,?,?,?,?)", (tenant, venue, label, capacity),
        )

    def guest(self, tenant, name):
        return self._insert(
            "INSERT INTO guests(tenant_id,name,id) VALUES (?,?,?)",
            (tenant, name),
        )

    def reserve(self, tenant, venue, table, guest, start, end, party_size):
        a, b = utc(start), utc(end)
        if a >= b or type(party_size) is not int or party_size < 1:
            raise ValueError("Invalid interval or party size")
        with self.transaction():
            capacity = self.db.execute(
                "SELECT capacity FROM dining_tables WHERE tenant_id=?"
                " AND venue_id=? AND id=?", (tenant, venue, table),
            ).fetchone()
            if capacity is None:
                raise ValueError("Unknown table")
            if party_size > capacity[0]:
                raise Conflict("Party exceeds table capacity")
            if self.db.execute(
                "SELECT 1 FROM guests WHERE tenant_id=? AND id=?", (tenant, guest)
            ).fetchone() is None:
                raise ValueError("Unknown guest")
            if self.db.execute(
                "SELECT 1 FROM reservations WHERE tenant_id=? AND venue_id=?"
                " AND table_id=? AND status='confirmed'"
                " AND starts_at < ? AND ends_at > ?",
                (tenant, venue, table, b, a),
            ).fetchone():
                raise Conflict("Table already reserved")
            return self._insert(
                "INSERT INTO reservations(tenant_id,venue_id,table_id,guest_id,"
                "starts_at,ends_at,party_size,status,id) VALUES (?,?,?,?,?,?,?,?,?)",
                (tenant, venue, table, guest, a, b, party_size, "confirmed"),
            )

    def cancel(self, tenant, reservation):
        with self.transaction():
            result = self.db.execute(
                "UPDATE reservations SET status='cancelled'"
                " WHERE tenant_id=? AND id=? AND status='confirmed'",
                (tenant, reservation),
            )
            return result.rowcount == 1

    def reservations(self, tenant, venue):
        return [dict(row) for row in self.db.execute(
            "SELECT * FROM reservations WHERE tenant_id=? AND venue_id=?"
            " ORDER BY starts_at,id", (tenant, venue),
        )]
