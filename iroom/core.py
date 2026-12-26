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
CREATE TABLE IF NOT EXISTS waitlist_entries (
 tenant_id TEXT NOT NULL, venue_id TEXT NOT NULL, id TEXT NOT NULL,
 guest_id TEXT NOT NULL,
 requested_start TEXT NOT NULL, requested_end TEXT NOT NULL,
 party_size INTEGER NOT NULL CHECK(party_size > 0),
 status TEXT NOT NULL CHECK(status IN ('waiting','promoted','cancelled')),
 seq INTEGER PRIMARY KEY AUTOINCREMENT,
 created_at TEXT NOT NULL,
 reservation_id TEXT,
 CHECK(requested_start < requested_end),
 CHECK((status = 'promoted' AND reservation_id IS NOT NULL)
   OR (status != 'promoted' AND reservation_id IS NULL)),
 UNIQUE (tenant_id,id),
 FOREIGN KEY (tenant_id,venue_id) REFERENCES venues(tenant_id,id),
 FOREIGN KEY (tenant_id,guest_id) REFERENCES guests(tenant_id,id),
 FOREIGN KEY (tenant_id,reservation_id) REFERENCES reservations(tenant_id,id)
);
CREATE INDEX IF NOT EXISTS waitlist_lookup
 ON waitlist_entries(tenant_id,venue_id,status,requested_start,requested_end,seq);
"""


WAITLIST_STATUSES = frozenset({"waiting", "promoted", "cancelled"})


class Conflict(ValueError):
    """Requested reservation conflicts with inventory."""


def utc(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timezone-aware datetime required")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _validate_window(start: datetime, end: datetime, party_size: int) -> tuple[str, str]:
    a, b = utc(start), utc(end)
    if a >= b or type(party_size) is not int or party_size < 1:
        raise ValueError("Invalid interval or party size")
    return a, b


def _validate_optional_interval(start, end):
    if start is None and end is None:
        return None, None
    if start is None or end is None:
        raise ValueError("Both start and end are required for window filtering")
    a, b = utc(start), utc(end)
    if a >= b:
        raise ValueError("Invalid interval")
    return a, b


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
        a, b = _validate_window(start, end, party_size)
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

    def find_available_tables(self, tenant, venue, start, end, party_size,
                              max_capacity=None):
        a, b = _validate_window(start, end, party_size)
        if max_capacity is not None and (
            type(max_capacity) is not int or max_capacity < 1
            or max_capacity < party_size
        ):
            raise ValueError("Invalid max capacity")
        return [dict(row) for row in self.db.execute(
            "SELECT t.tenant_id, t.venue_id, t.id, t.label, t.capacity"
            " FROM dining_tables t"
            " WHERE t.tenant_id=? AND t.venue_id=?"
            " AND t.capacity >= ?"
            " AND (? IS NULL OR t.capacity <= ?)"
            " AND NOT EXISTS ("
            "   SELECT 1 FROM reservations r"
            "   WHERE r.tenant_id=t.tenant_id AND r.venue_id=t.venue_id"
            "   AND r.table_id=t.id AND r.status='confirmed'"
            "   AND r.starts_at < ? AND r.ends_at > ?"
            " )"
            " ORDER BY t.capacity ASC, t.label ASC, t.id ASC",
            (tenant, venue, party_size, max_capacity, max_capacity, b, a),
        )]

    def add_to_waitlist(self, tenant, venue, guest, start, end, party_size):
        a, b = _validate_window(start, end, party_size)
        created_at = utc(datetime.now(timezone.utc))
        with self.transaction():
            if self.db.execute(
                "SELECT 1 FROM venues WHERE tenant_id=? AND id=?",
                (tenant, venue),
            ).fetchone() is None:
                raise ValueError("Unknown venue")
            if self.db.execute(
                "SELECT 1 FROM guests WHERE tenant_id=? AND id=?",
                (tenant, guest),
            ).fetchone() is None:
                raise ValueError("Unknown guest")
            return self._insert(
                "INSERT INTO waitlist_entries(tenant_id,venue_id,guest_id,"
                "requested_start,requested_end,party_size,status,created_at,"
                "reservation_id,id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (tenant, venue, guest, a, b, party_size, "waiting",
                 created_at, None),
            )

    def list_waitlist(self, tenant, venue, status=None):
        if status is not None and status not in WAITLIST_STATUSES:
            raise ValueError("Invalid waitlist status")
        if status is None:
            rows = self.db.execute(
                "SELECT * FROM waitlist_entries"
                " WHERE tenant_id=? AND venue_id=? ORDER BY seq ASC",
                (tenant, venue),
            )
        else:
            rows = self.db.execute(
                "SELECT * FROM waitlist_entries"
                " WHERE tenant_id=? AND venue_id=? AND status=?"
                " ORDER BY seq ASC",
                (tenant, venue, status),
            )
        return [dict(row) for row in rows]

    def match_waitlist(self, tenant, venue, start, end, max_party_size,
                       min_party_size=1):
        a, b = _validate_window(start, end, max_party_size)
        if type(min_party_size) is not int or min_party_size < 1 or min_party_size > max_party_size:
            raise ValueError("Invalid party size bounds")
        return [dict(row) for row in self.db.execute(
            "SELECT * FROM waitlist_entries"
            " WHERE tenant_id=? AND venue_id=? AND status='waiting'"
            " AND party_size >= ? AND party_size <= ?"
            " AND requested_start >= ? AND requested_end <= ?"
            " ORDER BY seq ASC",
            (tenant, venue, min_party_size, max_party_size, a, b),
        )]

    def promote_waitlist_entry(self, tenant, venue, entry_id, table):
        with self.transaction():
            entry = self.db.execute(
                "SELECT id, guest_id, requested_start, requested_end,"
                " party_size, status FROM waitlist_entries"
                " WHERE tenant_id=? AND venue_id=? AND id=?",
                (tenant, venue, entry_id),
            ).fetchone()
            if entry is None:
                raise ValueError("Unknown waitlist entry")
            if entry["status"] != "waiting":
                raise Conflict("Waitlist entry is not waiting")
            capacity = self.db.execute(
                "SELECT capacity FROM dining_tables"
                " WHERE tenant_id=? AND venue_id=? AND id=?",
                (tenant, venue, table),
            ).fetchone()
            if capacity is None:
                raise ValueError("Unknown table")
            if entry["party_size"] > capacity[0]:
                raise Conflict("Party exceeds table capacity")
            if self.db.execute(
                "SELECT 1 FROM reservations"
                " WHERE tenant_id=? AND venue_id=? AND table_id=?"
                " AND status='confirmed' AND starts_at < ? AND ends_at > ?",
                (tenant, venue, table,
                 entry["requested_end"], entry["requested_start"]),
            ).fetchone():
                raise Conflict("Table already reserved")
            reservation_id = self._insert(
                "INSERT INTO reservations(tenant_id,venue_id,table_id,guest_id,"
                "starts_at,ends_at,party_size,status,id)"
                " VALUES (?,?,?,?,?,?,?,?,?)",
                (tenant, venue, table, entry["guest_id"],
                 entry["requested_start"], entry["requested_end"],
                 entry["party_size"], "confirmed"),
            )
            updated = self.db.execute(
                "UPDATE waitlist_entries SET status='promoted', reservation_id=?"
                " WHERE tenant_id=? AND venue_id=? AND id=? AND status='waiting'",
                (reservation_id, tenant, venue, entry_id),
            )
            if updated.rowcount != 1:
                raise Conflict("Waitlist entry is not waiting")
            return reservation_id

    def summarize_reservations(self, tenant, venue=None, start=None, end=None):
        a, b = _validate_optional_interval(start, end)
        res_row = self.db.execute(
            "SELECT"
            " COUNT(*) AS total,"
            " COALESCE(SUM(CASE WHEN status='confirmed' THEN 1 ELSE 0 END), 0) AS confirmed,"
            " COALESCE(SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END), 0) AS cancelled,"
            " COALESCE(SUM(CASE WHEN status='confirmed' THEN party_size ELSE 0 END), 0) AS confirmed_covers,"
            " COALESCE(SUM(CASE WHEN status='cancelled' THEN party_size ELSE 0 END), 0) AS cancelled_covers"
            " FROM reservations"
            " WHERE tenant_id=?"
            " AND (? IS NULL OR venue_id=?)"
            " AND (? IS NULL OR (starts_at < ? AND ends_at > ?))",
            (tenant, venue, venue, a, b, a),
        ).fetchone()
        wl_row = self.db.execute(
            "SELECT"
            " COALESCE(SUM(CASE WHEN status='waiting' THEN 1 ELSE 0 END), 0) AS waitlist_waiting,"
            " COALESCE(SUM(CASE WHEN status='promoted' THEN 1 ELSE 0 END), 0) AS waitlist_promoted,"
            " COALESCE(SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END), 0) AS waitlist_cancelled"
            " FROM waitlist_entries"
            " WHERE tenant_id=?"
            " AND (? IS NULL OR venue_id=?)"
            " AND (? IS NULL OR (requested_start < ? AND requested_end > ?))",
            (tenant, venue, venue, a, b, a),
        ).fetchone()
        return {
            "tenant_id": tenant,
            "venue_id": venue,
            "total": res_row["total"],
            "confirmed": res_row["confirmed"],
            "cancelled": res_row["cancelled"],
            "confirmed_covers": res_row["confirmed_covers"],
            "cancelled_covers": res_row["cancelled_covers"],
            "waitlist_waiting": wl_row["waitlist_waiting"],
            "waitlist_promoted": wl_row["waitlist_promoted"],
            "waitlist_cancelled": wl_row["waitlist_cancelled"],
        }
