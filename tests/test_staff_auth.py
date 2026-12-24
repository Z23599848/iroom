from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest

from experiments.staff_auth import (
    Denied, Membership, Permission, Policy, ReservationFacade, Role, TrustedSubject,
)
from iroom.core import Conflict, Store


class DirectoryFixture:
    def __init__(self):
        self.members = {}
        self.venues = set()

    def membership(self, user_id, tenant_id):
        return self.members.get((user_id, tenant_id))

    def venue_belongs_to(self, tenant_id, venue_id):
        return (tenant_id, venue_id) in self.venues


class StaffAuthorizationTest(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.addCleanup(self.store.close)
        self.a = self.store.tenant("Synthetic group A")
        self.b = self.store.tenant("Synthetic group B")
        self.v1 = self.store.venue(self.a, "A1")
        self.v2 = self.store.venue(self.a, "A2")
        self.vb = self.store.venue(self.b, "B1")
        self.t1 = self.store.table(self.a, self.v1, "T1", 4)
        self.t2 = self.store.table(self.a, self.v2, "T2", 4)
        self.tb = self.store.table(self.b, self.vb, "TB", 4)
        self.ga = self.store.guest(self.a, "Synthetic A")
        self.gb = self.store.guest(self.b, "Synthetic B")
        self.start = datetime(2027, 1, 1, 18, tzinfo=timezone.utc)
        self.end = self.start + timedelta(hours=1)
        self.directory = DirectoryFixture()
        self.directory.venues = {(self.a, self.v1), (self.a, self.v2), (self.b, self.vb)}
        for role in Role:
            self.directory.members[(role.name, self.a)] = Membership(
                role.name, self.a, role, True, frozenset({self.v1}))
        self.policy = Policy(self.directory)
        self.facade = ReservationFacade(self.store, self.policy)

    def subject(self, role):
        return TrustedSubject(role.name)

    def create(self, role=Role.HOST):
        return self.facade.create(self.subject(role), self.a, self.v1, self.t1,
                                  self.ga, self.start, self.end, 2)

    def test_complete_permission_matrix(self):
        # Independent expected permission matrix (not generated from implementation).
        expected = {
            Role.OWNER: (True, True, True, True, True),
            Role.MANAGER: (True, True, True, False, True),
            Role.HOST: (True, True, True, False, False),
            Role.READ_ONLY: (True, False, False, False, False),
        }
        operations = (
            Permission.RESERVATION_READ, Permission.RESERVATION_CREATE,
            Permission.RESERVATION_CANCEL, Permission.STAFF_MANAGE,
            Permission.VENUE_MANAGE,
        )
        for role, flags in expected.items():
            for operation, allowed in zip(operations, flags):
                with self.subTest(role=role, operation=operation):
                    if allowed:
                        self.policy.require(self.subject(role), self.a, self.v1, operation)
                    else:
                        with self.assertRaises(Denied):
                            self.policy.require(self.subject(role), self.a, self.v1, operation)

    def test_missing_and_untrusted_subject(self):
        for subject in (None, "OWNER", {"user_id": "OWNER"}, TrustedSubject(""),
                        TrustedSubject("unknown")):
            with self.subTest(subject=subject), self.assertRaises(Denied):
                self.facade.list(subject, self.a, self.v1)

    def test_cross_tenant_and_wrong_venue(self):
        for role in Role:
            for tenant, venue in ((self.b, self.vb), (self.a, self.vb),
                                  (self.a, "nonexistent")):
                with self.subTest(role=role, tenant=tenant, venue=venue):
                    with self.assertRaises(Denied):
                        self.facade.list(self.subject(role), tenant, venue)

    def test_venue_scope_and_group_owner(self):
        for role in (Role.MANAGER, Role.HOST, Role.READ_ONLY):
            with self.subTest(role=role), self.assertRaises(Denied):
                self.facade.list(self.subject(role), self.a, self.v2)
        self.assertEqual(self.facade.list(self.subject(Role.OWNER), self.a, self.v2), [])

    def test_revocation_and_unknown_role_fail_closed(self):
        key = ("HOST", self.a)
        original = self.directory.members[key]
        self.facade.list(self.subject(Role.HOST), self.a, self.v1)
        for changed in (replace(original, active=False), replace(original, role="OWNER"),
                        replace(original, user_id="OWNER"), replace(original, tenant_id=self.b),
                        replace(original, venues=frozenset())):
            self.directory.members[key] = changed
            with self.assertRaises(Denied):
                self.facade.list(self.subject(Role.HOST), self.a, self.v1)

    def test_unknown_permission_denied(self):
        with self.assertRaises(Denied):
            self.policy.require(self.subject(Role.OWNER), self.a, self.v1, "admin")

    def test_read_only_cannot_write(self):
        booking = self.create()
        with self.assertRaises(Denied):
            self.create(Role.READ_ONLY)
        with self.assertRaises(Denied):
            self.facade.cancel(self.subject(Role.READ_ONLY), self.a, self.v1, booking)
        self.assertEqual(self.facade.list(self.subject(Role.READ_ONLY), self.a, self.v1)[0]["status"],
                         "confirmed")

    def test_host_workflow_and_conflict(self):
        booking = self.create()
        self.assertEqual(self.facade.list(self.subject(Role.HOST), self.a, self.v1)[0]["id"],
                         booking)
        with self.assertRaises(Conflict):
            self.create()
        self.assertTrue(self.facade.cancel(self.subject(Role.HOST), self.a, self.v1, booking))
        self.assertFalse(self.facade.cancel(self.subject(Role.HOST), self.a, self.v1, booking))
        self.assertNotEqual(self.create(), booking)

    def test_foreign_reservation_ids_cannot_be_cancelled(self):
        other_venue = self.store.reserve(self.a, self.v2, self.t2, self.ga,
                                         self.start, self.end, 2)
        other_tenant = self.store.reserve(self.b, self.vb, self.tb, self.gb,
                                          self.start, self.end, 2)
        for ident in (other_venue, other_tenant, "unknown"):
            self.assertFalse(self.facade.cancel(self.subject(Role.HOST), self.a, self.v1, ident))
        self.assertEqual(self.store.reservations(self.a, self.v2)[0]["status"], "confirmed")
        self.assertEqual(self.store.reservations(self.b, self.vb)[0]["status"], "confirmed")

    def test_foreign_inventory_and_guest_rejected(self):
        for table, guest in ((self.t2, self.ga), (self.tb, self.ga), (self.t1, self.gb)):
            with self.subTest(table=table, guest=guest), self.assertRaises(ValueError):
                self.facade.create(self.subject(Role.HOST), self.a, self.v1, table,
                                   guest, self.start, self.end, 2)
        self.assertEqual(self.store.reservations(self.a, self.v1), [])

    def test_directory_failure_does_not_mutate(self):
        def unavailable(*args):
            raise RuntimeError("directory unavailable")
        self.directory.membership = unavailable
        with self.assertRaises(RuntimeError):
            self.create()
        self.assertEqual(self.store.reservations(self.a, self.v1), [])

    def test_multi_tenant_membership_is_not_global_role(self):
        subject = self.subject(Role.OWNER)
        self.directory.members[("OWNER", self.b)] = Membership(
            "OWNER", self.b, Role.READ_ONLY, True, frozenset({self.vb}))
        self.facade.list(subject, self.b, self.vb)
        with self.assertRaises(Denied):
            self.facade.create(subject, self.b, self.vb, self.tb, self.gb,
                               self.start, self.end, 2)
