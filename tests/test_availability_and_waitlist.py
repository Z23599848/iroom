from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from iroom.core import Conflict, Store


class AvailabilityAndWaitlistTest(unittest.TestCase):
    def setUp(self):
        self.s = Store()
        self.addCleanup(self.s.close)
        self.t1 = self.s.tenant("Tenant One")
        self.v1 = self.s.venue(self.t1, "Main Venue")
        self.v2 = self.s.venue(self.t1, "Patio Venue")
        self.t1_g1 = self.s.guest(self.t1, "Synthetic Guest 1")
        self.t1_g2 = self.s.guest(self.t1, "Synthetic Guest 2")

        self.tbl_2 = self.s.table(self.t1, self.v1, "B2", 2)
        self.tbl_4a = self.s.table(self.t1, self.v1, "A4", 4)
        self.tbl_4b = self.s.table(self.t1, self.v1, "C4", 4)
        self.tbl_8 = self.s.table(self.t1, self.v1, "D8", 8)
        self.tbl_v2 = self.s.table(self.t1, self.v2, "P4", 4)

        self.t2 = self.s.tenant("Tenant Two")
        self.t2_v = self.s.venue(self.t2, "Other Venue")
        self.t2_g = self.s.guest(self.t2, "Other Synthetic Guest")
        self.t2_tbl = self.s.table(self.t2, self.t2_v, "O4", 4)

        self.start = datetime(2027, 2, 1, 18, 0, tzinfo=timezone.utc)
        self.end = self.start + timedelta(hours=2)

    def test_find_available_tables_ordering_and_capacity_bounds(self):
        all_for_4 = self.s.find_available_tables(
            self.t1, self.v1, self.start, self.end, 4
        )
        self.assertEqual([r["label"] for r in all_for_4], ["A4", "C4", "D8"])

        bounded = self.s.find_available_tables(
            self.t1, self.v1, self.start, self.end, 2, max_capacity=4
        )
        self.assertEqual([r["label"] for r in bounded], ["B2", "A4", "C4"])

    def test_find_available_tables_boundary_and_timezone_overlaps(self):
        # Book A4 from 18:00 to 20:00 UTC.
        self.s.reserve(self.t1, self.v1, self.tbl_4a, self.t1_g1,
                       self.start, self.end, 3)

        # Adjacent before [16:00, 18:00) and after [20:00, 22:00) are free.
        before = self.s.find_available_tables(
            self.t1, self.v1, self.start - timedelta(hours=2), self.start, 4
        )
        after = self.s.find_available_tables(
            self.t1, self.v1, self.end, self.end + timedelta(hours=2), 4
        )
        self.assertIn(self.tbl_4a, [r["id"] for r in before])
        self.assertIn(self.tbl_4a, [r["id"] for r in after])

        # Overlapping by 1 microsecond or expressed in a non-UTC offset blocks A4.
        tz_plus3 = timezone(timedelta(hours=3))
        overlap_1us = self.s.find_available_tables(
            self.t1, self.v1,
            (self.end - timedelta(microseconds=1)).astimezone(tz_plus3),
            (self.end + timedelta(hours=1)).astimezone(tz_plus3),
            4,
        )
        self.assertEqual([r["id"] for r in overlap_1us], [self.tbl_4b, self.tbl_8])

        overlap_start = self.s.find_available_tables(
            self.t1, self.v1,
            self.start - timedelta(hours=1),
            self.start + timedelta(microseconds=1),
            4,
        )
        self.assertNotIn(self.tbl_4a, [r["id"] for r in overlap_start])

    def test_find_available_tables_reuses_cancelled_slot(self):
        booking = self.s.reserve(
            self.t1, self.v1, self.tbl_4a, self.t1_g1, self.start, self.end, 4
        )
        busy = self.s.find_available_tables(
            self.t1, self.v1, self.start, self.end, 4
        )
        self.assertNotIn(self.tbl_4a, [r["id"] for r in busy])

        self.assertTrue(self.s.cancel(self.t1, booking))
        freed = self.s.find_available_tables(
            self.t1, self.v1, self.start, self.end, 4
        )
        self.assertEqual([r["label"] for r in freed], ["A4", "C4", "D8"])

    def test_find_available_tables_cross_tenant_and_venue_isolation(self):
        # Other tenant querying tenant 1's venue gets nothing.
        self.assertEqual(
            self.s.find_available_tables(self.t2, self.v1, self.start, self.end, 2),
            [],
        )
        # Tenant 1 querying venue 2 only sees venue 2 tables.
        v2_tables = self.s.find_available_tables(
            self.t1, self.v2, self.start, self.end, 2
        )
        self.assertEqual([r["id"] for r in v2_tables], [self.tbl_v2])

    def test_find_available_tables_rejects_invalid_capacity_and_times(self):
        for bad_party in (0, -1, True, 2.5, "2"):
            with self.subTest(party=bad_party):
                with self.assertRaises(ValueError):
                    self.s.find_available_tables(
                        self.t1, self.v1, self.start, self.end, bad_party
                    )
        for bad_max in (0, -4, True, 1, "4"):
            with self.subTest(max_capacity=bad_max):
                with self.assertRaises(ValueError):
                    self.s.find_available_tables(
                        self.t1, self.v1, self.start, self.end, 2,
                        max_capacity=bad_max,
                    )
        with self.assertRaises(ValueError):
            self.s.find_available_tables(self.t1, self.v1, self.end, self.start, 2)
        with self.assertRaises(ValueError):
            self.s.find_available_tables(
                self.t1, self.v1, self.start.replace(tzinfo=None), self.end, 2
            )

    def test_waitlist_fifo_ordering_and_matching(self):
        # Entry 1: exact window, party 2
        e1 = self.s.add_to_waitlist(
            self.t1, self.v1, self.t1_g1, self.start, self.end, 2
        )
        # Entry 2: sub-window, party 4
        e2 = self.s.add_to_waitlist(
            self.t1, self.v1, self.t1_g2,
            self.start + timedelta(minutes=30),
            self.end - timedelta(minutes=15),
            4,
        )
        # Entry 3: party 6 (too large for max_party_size=4)
        e3 = self.s.add_to_waitlist(
            self.t1, self.v1, self.t1_g1, self.start, self.end, 6
        )
        # Entry 4: spills past window end
        e4 = self.s.add_to_waitlist(
            self.t1, self.v1, self.t1_g1,
            self.start + timedelta(hours=1),
            self.end + timedelta(hours=1),
            2,
        )
        # Entry 5: adjacent after window
        e5 = self.s.add_to_waitlist(
            self.t1, self.v1, self.t1_g1,
            self.end,
            self.end + timedelta(hours=2),
            2,
        )

        listed = self.s.list_waitlist(self.t1, self.v1)
        self.assertEqual([r["id"] for r in listed], [e1, e2, e3, e4, e5])

        matched = self.s.match_waitlist(
            self.t1, self.v1, self.start, self.end, max_party_size=4
        )
        self.assertEqual([r["id"] for r in matched], [e1, e2])

        matched_min = self.s.match_waitlist(
            self.t1, self.v1, self.start, self.end, max_party_size=4,
            min_party_size=3,
        )
        self.assertEqual([r["id"] for r in matched_min], [e2])

        # Timezone-equivalent window matches the same entries.
        tz_minus5 = timezone(timedelta(hours=-5))
        matched_tz = self.s.match_waitlist(
            self.t1, self.v1,
            self.start.astimezone(tz_minus5),
            self.end.astimezone(tz_minus5),
            max_party_size=4,
        )
        self.assertEqual([r["id"] for r in matched_tz], [e1, e2])

    def test_waitlist_validation_and_cross_tenant_isolation(self):
        with self.assertRaises(ValueError):
            self.s.add_to_waitlist(
                self.t1, self.v1, self.t2_g, self.start, self.end, 2
            )
        with self.assertRaises(ValueError):
            self.s.add_to_waitlist(
                self.t2, self.v1, self.t2_g, self.start, self.end, 2
            )
        for bad_party in (0, -2, True, "3"):
            with self.assertRaises(ValueError):
                self.s.add_to_waitlist(
                    self.t1, self.v1, self.t1_g1, self.start, self.end, bad_party
                )
        with self.assertRaises(ValueError):
            self.s.list_waitlist(self.t1, self.v1, status="invalid")
        with self.assertRaises(ValueError):
            self.s.match_waitlist(
                self.t1, self.v1, self.start, self.end, max_party_size=2,
                min_party_size=3,
            )

        e1 = self.s.add_to_waitlist(
            self.t1, self.v1, self.t1_g1, self.start, self.end, 2
        )
        self.assertEqual(self.s.list_waitlist(self.t2, self.v1), [])
        self.assertEqual(self.s.list_waitlist(self.t1, self.v2), [])
        self.assertEqual(
            self.s.match_waitlist(self.t2, self.v1, self.start, self.end, 8), []
        )

        # Cross-tenant and cross-venue promotion must fail without mutating state.
        with self.assertRaises(ValueError):
            self.s.promote_waitlist_entry(self.t2, self.v1, e1, self.tbl_4a)
        with self.assertRaises(ValueError):
            self.s.promote_waitlist_entry(self.t1, self.v2, e1, self.tbl_v2)
        with self.assertRaises(ValueError):
            self.s.promote_waitlist_entry(self.t1, self.v1, e1, self.t2_tbl)
        with self.assertRaises(ValueError):
            self.s.promote_waitlist_entry(self.t1, self.v1, e1, self.tbl_v2)

        still_waiting = self.s.list_waitlist(self.t1, self.v1, status="waiting")
        self.assertEqual([r["id"] for r in still_waiting], [e1])

    def test_promote_waitlist_entry_conflict_and_double_promotion(self):
        e1 = self.s.add_to_waitlist(
            self.t1, self.v1, self.t1_g1, self.start, self.end, 4
        )
        # Capacity conflict keeps entry waiting.
        with self.assertRaises(Conflict):
            self.s.promote_waitlist_entry(self.t1, self.v1, e1, self.tbl_2)
        self.assertEqual(
            len(self.s.list_waitlist(self.t1, self.v1, status="waiting")), 1
        )

        # Overlap conflict keeps entry waiting.
        existing = self.s.reserve(
            self.t1, self.v1, self.tbl_4a, self.t1_g2, self.start, self.end, 2
        )
        with self.assertRaises(Conflict):
            self.s.promote_waitlist_entry(self.t1, self.v1, e1, self.tbl_4a)
        self.assertEqual(
            len(self.s.list_waitlist(self.t1, self.v1, status="waiting")), 1
        )

        # Cancel blocking reservation, then promote cleanly.
        self.assertTrue(self.s.cancel(self.t1, existing))
        res_id = self.s.promote_waitlist_entry(self.t1, self.v1, e1, self.tbl_4a)
        self.assertTrue(res_id)

        # Double promotion rejected.
        with self.assertRaises(Conflict):
            self.s.promote_waitlist_entry(self.t1, self.v1, e1, self.tbl_4b)

        promoted = self.s.list_waitlist(self.t1, self.v1, status="promoted")
        self.assertEqual(len(promoted), 1)
        self.assertEqual(promoted[0]["reservation_id"], res_id)
        self.assertEqual(self.s.list_waitlist(self.t1, self.v1, status="waiting"), [])

    def test_concurrent_waitlist_promotion_atomic(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "waitlist.sqlite"
            s = Store(path)
            t = s.tenant("Group")
            v = s.venue(t, "Venue")
            tbl = s.table(t, v, "T4", 4)
            g1 = s.guest(t, "Guest 1")
            g2 = s.guest(t, "Guest 2")
            e1 = s.add_to_waitlist(t, v, g1, self.start, self.end, 2)
            e2 = s.add_to_waitlist(t, v, g2, self.start, self.end, 2)
            s.close()

            def promote(entry_id):
                worker = Store(path)
                try:
                    worker.promote_waitlist_entry(t, v, entry_id, tbl)
                    return True
                except Conflict:
                    return False
                finally:
                    worker.close()

            with ThreadPoolExecutor(max_workers=2) as executor:
                results = sorted(executor.map(promote, [e1, e2]))
            self.assertEqual(results, [False, True])

            verify = Store(path)
            try:
                self.assertEqual(len(verify.reservations(t, v)), 1)
                self.assertEqual(
                    len(verify.list_waitlist(t, v, status="promoted")), 1
                )
                self.assertEqual(
                    len(verify.list_waitlist(t, v, status="waiting")), 1
                )
            finally:
                verify.close()

    def test_summarize_reservations_scoping_and_counts(self):
        # Venue 1: 1 confirmed (party 2), 1 cancelled (party 4),
        #          1 promoted waitlist (party 3 -> confirmed), 1 waiting (party 5).
        self.s.reserve(self.t1, self.v1, self.tbl_2, self.t1_g1, self.start, self.end, 2)
        cancelled = self.s.reserve(
            self.t1, self.v1, self.tbl_4a, self.t1_g1, self.start, self.end, 4
        )
        self.assertTrue(self.s.cancel(self.t1, cancelled))
        wl_promo = self.s.add_to_waitlist(
            self.t1, self.v1, self.t1_g2, self.start, self.end, 3
        )
        self.s.promote_waitlist_entry(self.t1, self.v1, wl_promo, self.tbl_4b)
        self.s.add_to_waitlist(
            self.t1, self.v1, self.t1_g1, self.start, self.end, 5
        )

        # Venue 2: 1 confirmed (party 4) in a later window.
        later_start = self.end + timedelta(hours=1)
        later_end = later_start + timedelta(hours=2)
        self.s.reserve(
            self.t1, self.v2, self.tbl_v2, self.t1_g1, later_start, later_end, 4
        )

        # Tenant 2: 1 confirmed (party 4) that must never leak into tenant 1.
        self.s.reserve(
            self.t2, self.t2_v, self.t2_tbl, self.t2_g, self.start, self.end, 4
        )

        v1_summary = self.s.summarize_reservations(self.t1, self.v1)
        self.assertEqual(v1_summary, {
            "tenant_id": self.t1,
            "venue_id": self.v1,
            "total": 3,
            "confirmed": 2,
            "cancelled": 1,
            "confirmed_covers": 5,
            "cancelled_covers": 4,
            "waitlist_waiting": 1,
            "waitlist_promoted": 1,
            "waitlist_cancelled": 0,
        })

        tenant_summary = self.s.summarize_reservations(self.t1)
        self.assertEqual(tenant_summary["total"], 4)
        self.assertEqual(tenant_summary["confirmed"], 3)
        self.assertEqual(tenant_summary["cancelled"], 1)
        self.assertEqual(tenant_summary["confirmed_covers"], 9)
        self.assertEqual(tenant_summary["cancelled_covers"], 4)

        window_summary = self.s.summarize_reservations(
            self.t1, start=self.start, end=self.end
        )
        self.assertEqual(window_summary["total"], 3)
        self.assertEqual(window_summary["confirmed_covers"], 5)

        # Cross-tenant venue lookup yields zeros.
        cross = self.s.summarize_reservations(self.t2, self.v1)
        self.assertEqual(cross["total"], 0)
        self.assertEqual(cross["waitlist_waiting"], 0)
        self.assertEqual(cross["waitlist_promoted"], 0)

        # Partial window parameters rejected.
        with self.assertRaises(ValueError):
            self.s.summarize_reservations(self.t1, start=self.start)
        with self.assertRaises(ValueError):
            self.s.summarize_reservations(self.t1, end=self.end)
        with self.assertRaises(ValueError):
            self.s.summarize_reservations(
                self.t1, start=self.end, end=self.start
            )


if __name__ == "__main__":
    unittest.main()
