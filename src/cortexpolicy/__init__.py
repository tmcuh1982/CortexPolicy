"""Household voice policy. The host supplies authenticated principals."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from cortexidentity import Name, Principal, Site
from pydantic import BaseModel, ConfigDict, Field, StrictBool

DeliveryAction = Literal["send", "receive", "receipt", "schedule", "claim"]
Change = Literal["correct", "delete", "share"]
Action = Literal["chat", "read", "create"] | Change
DomesticScope = Literal["home", "shared"]
ListScope = Literal["home_list", "shared_list"]
FamilyScope = ListScope | Literal["family_calendar"]
Scope = Literal["public", "private", "agenda"] | DomesticScope | FamilyScope


class Reason(StrEnum):
    """Fixed internal codes. Never forward them to the model or the speaker."""

    ALLOWED = "ALLOWED"
    NO_GRANT = "NO_GRANT"
    SITE_DENIED = "SITE_DENIED"
    ACTION_DENIED = "ACTION_DENIED"
    SCOPE_DENIED = "SCOPE_DENIED"
    ORIGIN_MISMATCH = "ORIGIN_MISMATCH"
    CHANNEL_DENIED = "CHANNEL_DENIED"


@dataclass(frozen=True, slots=True)
class Decision:
    """A policy result only, without request data or reusable authority."""

    reason: Reason

    @property
    def allowed(self) -> bool:
        return self.reason is Reason.ALLOWED

    def __bool__(self) -> bool:
        return self.allowed


def _permission(granted: bool) -> Decision:
    return Decision(Reason.ALLOWED if granted else Reason.ACTION_DENIED)


class Grant(BaseModel):
    """Explicit site and operation grants for a single resident."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    person: Name
    homes: frozenset[Site] = frozenset()
    # Preserve the read permissions of pre-CP-010 grants when omitted.
    read: frozenset[Site] = Field(
        default_factory=lambda data: data.get("homes", frozenset())
    )
    write: frozenset[Site] = frozenset()
    common: StrictBool = False
    common_read: StrictBool = Field(
        default_factory=lambda data: data.get("common", False)
    )
    common_write: StrictBool = False
    correct: frozenset[Site] = frozenset()
    delete: frozenset[Site] = frozenset()
    share: frozenset[Site] = frozenset()
    common_correct: StrictBool = False
    common_delete: StrictBool = False
    list_read: frozenset[Site] = frozenset()
    list_write: frozenset[Site] = frozenset()
    common_list_read: StrictBool = False
    common_list_write: StrictBool = False
    family_calendar_read: frozenset[Site] = frozenset()
    message_send: frozenset[Site] = frozenset()
    message_receive: frozenset[Site] = frozenset()
    message_receipt: frozenset[Site] = frozenset()
    guest_deposit: frozenset[Site] = frozenset()
    reminder_schedule: frozenset[Site] = frozenset()
    reminder_claim: frozenset[Site] = frozenset()


class Policy:
    """Default-deny checks for voice output and confirmed deposits."""

    def __init__(self) -> None:
        self._rules: dict[str, Grant] = {}

    def configure(self, grant: Grant) -> None:
        """Replace the resident's permissions."""
        self._rules[grant.person] = grant

    def revoke(self, person: str) -> None:
        """Remove all resident privileges."""
        self._rules.pop(person, None)

    def allows_delivery(
        self,
        p: Principal,
        action: DeliveryAction,
        *,
        recipient: Name,
        destination: Site,
        channel: Literal["deposit", "phone"],
    ) -> bool:
        """Check rights only. The host verifies the channel and consent separately."""
        return self.decide_delivery(
            p, action, recipient=recipient, destination=destination, channel=channel
        ).allowed

    def decide_delivery(
        self,
        p: Principal,
        action: DeliveryAction,
        *,
        recipient: Name,
        destination: Site,
        channel: Literal["deposit", "phone"],
    ) -> Decision:
        """Check rights only. The host verifies the channel and consent separately."""
        if action not in ("send", "receive", "receipt", "schedule", "claim"):
            return Decision(Reason.ACTION_DENIED)
        if channel != ("deposit" if action == "send" else "phone"):
            return Decision(Reason.CHANNEL_DENIED)
        if action != "send" and (p.person != recipient or p.site != destination):
            return Decision(Reason.ACTION_DENIED)
        # Do not distinguish an absent recipient from a closed destination.
        target = self._rules.get(recipient)
        if not target or destination not in target.homes:
            return Decision(Reason.ACTION_DENIED)
        if action == "send":
            if destination not in target.message_receive:
                return Decision(Reason.ACTION_DENIED)
            if p.person is None:
                return _permission(destination in target.guest_deposit)
            sender = self._rules.get(p.person)
            return _permission(
                bool(
                    sender and p.site in sender.homes and p.site in sender.message_send
                )
            )
        if action == "receive":
            return _permission(destination in target.message_receive)
        if action == "receipt":
            return _permission(destination in target.message_receipt)
        if action == "schedule":
            return _permission(destination in target.reminder_schedule)
        if action == "claim":
            return _permission(destination in target.reminder_claim)
        return Decision(Reason.ACTION_DENIED)

    def allows(
        self,
        p: Principal,
        action: Action,
        scope: Scope,
        *,
        origin: Site | None = None,
        owner: Name | None = None,
        destination: Scope | None = None,
    ) -> bool:
        """Check action and site. Private data never uses the speaker."""
        return self.decide(
            p, action, scope, origin=origin, owner=owner, destination=destination
        ).allowed

    def decide(
        self,
        p: Principal,
        action: Action,
        scope: Scope,
        *,
        origin: Site | None = None,
        owner: Name | None = None,
        destination: Scope | None = None,
    ) -> Decision:
        """Check action and site. Private data never uses the speaker."""
        if destination is not None and action != "share":
            return Decision(Reason.SCOPE_DENIED)
        if action == "chat" and scope == "public":
            return Decision(Reason.ALLOWED)
        if scope not in (
            "home",
            "shared",
            "home_list",
            "shared_list",
            "family_calendar",
        ):
            return Decision(Reason.SCOPE_DENIED)
        if action not in ("read", "create", "correct", "delete", "share"):
            return Decision(Reason.ACTION_DENIED)
        g = self._rules.get(p.person or "")
        if g is None:
            return Decision(Reason.NO_GRANT)
        if p.site not in g.homes:
            return Decision(Reason.SITE_DENIED)
        local = scope in ("home", "home_list", "family_calendar")
        if (
            local or (scope == "shared_list" and action == "create")
        ) and origin != p.site:
            return Decision(Reason.ORIGIN_MISMATCH)
        if scope in ("shared", "shared_list") and not g.common:
            return Decision(Reason.SCOPE_DENIED)
        if scope == "family_calendar":
            return _permission(action == "read" and p.site in g.family_calendar_read)
        if scope == "home_list":
            return _permission(
                (action == "read" and p.site in g.list_read)
                or (action == "create" and p.site in g.list_write)
            )
        if scope == "shared_list":
            return _permission(
                (action == "read" and g.common_list_read)
                or (action == "create" and g.common_list_write)
            )
        if action in ("correct", "delete", "share"):
            if owner != p.person:
                return Decision(Reason.ACTION_DENIED)
            read = self.decide(p, "read", scope, origin=origin)
            if not read.allowed:
                return read
            if action == "share":
                if scope != "home" or destination != "shared":
                    return Decision(Reason.SCOPE_DENIED)
                if p.site not in g.share:
                    return Decision(Reason.ACTION_DENIED)
                return self.decide(p, "create", "shared")
            write = self.decide(p, "create", scope, origin=origin)
            if not write.allowed:
                return write
            if scope == "home":
                return _permission(
                    p.site in (g.correct if action == "correct" else g.delete)
                )
            return _permission(
                g.common_correct if action == "correct" else g.common_delete
            )
        if scope == "home":
            return _permission(p.site in (g.read if action == "read" else g.write))
        return _permission(g.common_read if action == "read" else g.common_write)
