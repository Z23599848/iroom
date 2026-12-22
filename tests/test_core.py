from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from iroom.core import Store, Conflict


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.s = Store()
        self.addCleanup(self.s.close)
        self.t = self.s.tenant("Group")
        self.v = self.s.venue(self.t, "Venue")
        self.table = self.s.table(self.t, self.v, "A1", 4)
        self.g = self.s.guest(self.t, "Synthetic guest")
        self.start = datetime(2027, 1, 1, 18, tzinfo=timezone.utc)
        self.end = self.start + timedelta(hours=2)

    def reserve(self, start=None, end=None, party=2):
        return self.s.reserve(self.t, self.v, self.table, self.g,
                              start or self.start, end or self.end, party)

    def test_overlap_and_adjacent(self):
        self.reserve()
        with self.assertRaises(Conflict):
            self.reserve(self.start + timedelta(minutes=30), self.end)
        self.reserve(self.end, self.end + timedelta(hours=2))
        self.assertEqual(len(self.s.reservations(self.t, self.v)), 2)

    def test_capacity_and_invalid_time(self):
        with self.assertRaises(Conflict):
            self.reserve(party=5)
        with self.assertRaises(ValueError):
            self.reserve(self.end, self.start)
        with self.assertRaises(ValueError):
            self.reserve(self.start.replace(tzinfo=None))

    def test_cancellation_releases_table(self):
        booking = self.reserve()
        self.assertTrue(self.s.cancel(self.t, booking))
        self.assertFalse(self.s.cancel(self.t, booking))
        self.reserve()

    def test_tenant_scope(self):
        booking = self.reserve()
        other = self.s.tenant("Other")
        other_guest = self.s.guest(other, "Other")
        self.assertFalse(self.s.cancel(other, booking))
        self.assertEqual(self.s.reservations(other, self.v), [])
        with self.assertRaises(ValueError):
            self.s.reserve(self.t, self.v, self.table, other_guest,
                           self.end, self.end + timedelta(hours=1), 2)
        with self.assertRaises(ValueError):
            self.s.reserve(other, self.v, self.table, other_guest,
                           self.start, self.end, 2)

    def test_timezone_equivalent_overlap(self):
        self.reserve()
        offset = timezone(timedelta(hours=3))
        with self.assertRaises(Conflict):
            self.reserve(self.start.astimezone(offset), self.end.astimezone(offset))

    def test_concurrent_writers(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.sqlite"
            s = Store(path)
            t = s.tenant("Group")
            v = s.venue(t, "Venue")
            table = s.table(t, v, "A1", 4)
            g = s.guest(t, "Guest")
            s.close()

            def try_book(_):
                worker = Store(path)
                try:
                    worker.reserve(t, v, table, g, self.start, self.end, 2)
                    return True
                except Conflict:
                    return False
                finally:
                    worker.close()

            with ThreadPoolExecutor(max_workers=2) as executor:
                self.assertEqual(sorted(executor.map(try_book, range(2))),
                                 [False, True])

if __name__ == "__main__":
    unittest.main()
