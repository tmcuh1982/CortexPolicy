"""Trusted sequential host only. Never expose administrative calls to a model."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Protocol, TypedDict

from cortexidentity import Authority, Principal, Site

from . import DomesticScope, FamilyScope, Grant, ListScope, Policy


class MemoryRights(TypedDict):
    """Only the domestic fields shared with CortexMemory."""

    person: str
    homes: frozenset[Site]
    readable_homes: frozenset[Site]
    writable_homes: frozenset[Site]
    common: bool
    common_read: bool
    common_write: bool
    correctable_homes: frozenset[Site]
    deletable_homes: frozenset[Site]
    shareable_homes: frozenset[Site]
    common_correct: bool
    common_delete: bool


def memory_rights(grant: Grant) -> MemoryRights:
    """Project a trusted grant without issuing a session or consent."""
    return MemoryRights(
        person=grant.person,
        homes=grant.homes,
        readable_homes=grant.read,
        writable_homes=grant.write,
        common=grant.common,
        common_read=grant.common_read,
        common_write=grant.common_write,
        correctable_homes=grant.correct,
        deletable_homes=grant.delete,
        shareable_homes=grant.share,
        common_correct=grant.common_correct,
        common_delete=grant.common_delete,
    )


class DeliveryRights(TypedDict):
    message_send: frozenset[Site]
    message_receive: frozenset[Site]
    message_receipt: frozenset[Site]
    guest_deposit: frozenset[Site]
    reminder_schedule: frozenset[Site]
    reminder_claim: frozenset[Site]


def delivery_rights(grant: Grant) -> DeliveryRights:
    """Service-only rights. Do not project these into the memory store."""
    return DeliveryRights(
        message_send=grant.message_send,
        message_receive=grant.message_receive,
        message_receipt=grant.message_receipt,
        guest_deposit=grant.guest_deposit,
        reminder_schedule=grant.reminder_schedule,
        reminder_claim=grant.reminder_claim,
    )


class MemoryAuthority(Protocol):
    def revoke_person(self, person: str) -> None: ...


def revoke_person(
    person: str, policy: Policy, identity: Authority, memory: MemoryAuthority
) -> None:
    """Attempt all invalidations. Any failure requires a retry before resuming."""
    try:
        policy.revoke(person)
    finally:
        try:
            identity.revoke(person)
        finally:
            memory.revoke_person(person)


@contextmanager
def checked_read(
    policy: Policy,
    identity: Authority,
    device: str,
    token: str,
    scope: DomesticScope | FamilyScope,
    *,
    origin: Site | None = None,
) -> Iterator[Principal]:
    """Prepare only inside the block. Release only after successful exit."""

    def resolve() -> Principal:
        principal = identity.resolve(device, token)
        if not policy.allows(principal, "read", scope, origin=origin):
            raise PermissionError
        return principal

    initial = resolve()
    yield initial
    if resolve() != initial:
        raise PermissionError


def require_list_add(
    policy: Policy,
    identity: Authority,
    device: str,
    token: str,
    scope: ListScope,
    *,
    origin: Site,
    confirmed: bool = False,
    recording: bool = False,
) -> Principal:
    """Trusted host only, immediately before appending the confirmed item."""
    if (
        scope not in ("home_list", "shared_list")
        or confirmed is not True
        or recording is not True
    ):
        raise PermissionError
    principal = identity.resolve(device, token)
    if origin != principal.site or not policy.allows(
        principal, "create", scope, origin=origin
    ):
        raise PermissionError
    return principal
