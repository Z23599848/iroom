"""P0 authorization feasibility experiment; not an authentication mechanism."""
from dataclasses import dataclass
from enum import Enum, auto
from typing import Protocol

from iroom.core import Store


class Role(Enum):
    OWNER = auto()
    MANAGER = auto()
    HOST = auto()
    READ_ONLY = auto()


class Permission(Enum):
    RESERVATION_READ = auto()
    RESERVATION_CREATE = auto()
    RESERVATION_CANCEL = auto()
    STAFF_MANAGE = auto()
    VENUE_MANAGE = auto()


PERMISSIONS = {
    Role.OWNER: frozenset(Permission),
    Role.MANAGER: frozenset({
        Permission.RESERVATION_READ, Permission.RESERVATION_CREATE,
        Permission.RESERVATION_CANCEL, Permission.VENUE_MANAGE,
    }),
    Role.HOST: frozenset({
        Permission.RESERVATION_READ, Permission.RESERVATION_CREATE,
        Permission.RESERVATION_CANCEL,
    }),
    Role.READ_ONLY: frozenset({Permission.RESERVATION_READ}),
}


class Denied(PermissionError):
    """Generic rejection; avoid exposing membership or venue existence."""


@dataclass(frozen=True)
class TrustedSubject:
    """Construct only inside a trusted authentication adapter; not proof of identity."""
    user_id: str


@dataclass(frozen=True)
class Membership:
    user_id: str
    tenant_id: str
    role: Role
    active: bool
    venues: frozenset[str]


class Directory(Protocol):
    def membership(self, user_id: str, tenant_id: str) -> Membership | None: ...
    def venue_belongs_to(self, tenant_id: str, venue_id: str) -> bool: ...


class Policy:
    def __init__(self, directory: Directory):
        self.directory = directory

    def require(self, subject: TrustedSubject | None, tenant: str, venue: str,
                permission: Permission) -> None:
        if (not isinstance(subject, TrustedSubject)
                or not isinstance(subject.user_id, str) or not subject.user_id
                or not isinstance(tenant, str) or not tenant
                or not isinstance(venue, str) or not venue
                or not isinstance(permission, Permission)):
            raise Denied("Access denied")
        membership = self.directory.membership(subject.user_id, tenant)
        if (not isinstance(membership, Membership)
                or membership.user_id != subject.user_id
                or membership.tenant_id != tenant
                or membership.active is not True
                or not isinstance(membership.role, Role)
                or not isinstance(membership.venues, frozenset)
                or permission not in PERMISSIONS[membership.role]):
            raise Denied("Access denied")
        if self.directory.venue_belongs_to(tenant, venue) is not True:
            raise Denied("Access denied")
        if membership.role is not Role.OWNER and venue not in membership.venues:
            raise Denied("Access denied")


class ReservationFacade:
    """Local experiment only. Trusted code owns Store and Directory instances."""
    def __init__(self, store: Store, policy: Policy):
        self._store = store
        self._policy = policy

    def list(self, subject, tenant, venue):
        self._policy.require(subject, tenant, venue, Permission.RESERVATION_READ)
        return self._store.reservations(tenant, venue)

    def create(self, subject, tenant, venue, table, guest, start, end, party_size):
        self._policy.require(subject, tenant, venue, Permission.RESERVATION_CREATE)
        return self._store.reserve(tenant, venue, table, guest, start, end, party_size)

    def cancel(self, subject, tenant, venue, reservation):
        self._policy.require(subject, tenant, venue, Permission.RESERVATION_CANCEL)
        # The prototype has no venue-moving operation. The list guard is therefore
        # valid only for this experiment. Production must use a single scoped
        # UPDATE within an authenticated transaction, not a list-and-check.
        if not any(row["id"] == reservation
                   for row in self._store.reservations(tenant, venue)):
            return False
        return self._store.cancel(tenant, reservation)
