"""Private delivery rights, independent of voice and memory grants."""

from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from cortexidentity import Authority, Principal
from cortexmemory import Store, Unavailable
from cortexmemory.pilot import Pilot, Profile
from cortexmemory.service import Device, Service, SimulatedPhone
from cortexmemory.service import Policy as MemoryPolicy
from cortexmemory.simulation import Deposit

from cortexpolicy import Grant, Policy
from cortexpolicy.host import delivery_rights, memory_rights, revoke_person

PHONE = {
    "receive": "message_receive",
    "receipt": "message_receipt",
    "schedule": "reminder_schedule",
    "claim": "reminder_claim",
}


@pytest.mark.parametrize("site", ["BE", "PL"])
@pytest.mark.parametrize("field", [None, *PHONE.values()])
def test_private_permissions_are_separate(site, field):
    policy = Policy()
    other = "BE" if site == "PL" else "PL"
    rights = {field: {site}} if field else {}
    policy.configure(
        Grant(
            person="alice",
            homes={site, other},
            common=True,
            common_write=True,
            **rights,
        )
    )
    for person in ("alice", "bob", None):
        p = Principal(device=site, site=site, person=person)
        for action in (*PHONE, "unknown"):
            for channel in ("phone", "deposit", "voice"):
                for destination in (site, other):
                    expected = (
                        person == "alice"
                        and destination == site
                        and channel == "phone"
                        and action in PHONE
                        and PHONE[action] == field
                    )
                    assert (
                        policy.allows_delivery(
                            p,
                            action,
                            recipient="alice",
                            destination=destination,
                            channel=channel,
                        )
                        is expected
                    )
        for scope in ("message", "reminder", "private"):
            assert not policy.allows(p, "read", scope)


@pytest.mark.parametrize("origin,destination", [("BE", "PL"), ("PL", "BE")])
def test_deposit_requires_both_sites_and_explicit_guest_permission(origin, destination):
    policy = Policy()
    sender = Principal(device="a", site=origin, person="alice")
    guest = Principal(device="a", site=origin)

    def send(p):
        return policy.allows_delivery(
            p, "send", recipient="bob", destination=destination, channel="deposit"
        )

    policy.configure(Grant(person="alice", homes={origin}, message_send={origin}))
    assert not send(sender)
    target = Grant(person="bob", homes={destination}, message_receive={destination})
    policy.configure(target)
    assert send(sender) and not send(guest)
    policy.configure(Grant(**{**target.model_dump(), "guest_deposit": {destination}}))
    assert send(guest)
    assert not send(Principal(device="a", site=destination, person="alice"))
    policy.revoke("alice")
    assert not send(sender)
    policy.revoke("bob")
    assert not send(guest)


def test_service_projection_and_revocation(tmp_path):
    auth, policy = Authority(), Policy()
    with Store(tmp_path / "delivery.db") as store:
        service = Service(store)
        pilot = Pilot(service, Profile(name="demo", voice="v1", tone="test"))
        grant = Grant(
            person="alice",
            homes={"PL"},
            message_receive={"PL"},
            guest_deposit={"PL"},
            reminder_schedule={"PL"},
            reminder_claim={"PL"},
        )
        policy.configure(grant)
        rights = MemoryPolicy(**memory_rights(grant), **delivery_rights(grant))
        assert not rights.inbox and not rights.recording
        service.configure(rights.model_copy(update={"inbox": True, "recording": True}))
        device = Device(name="pl", site="PL", room="lab")
        key = service.provision(device)
        public = service.start("pl", key, "PL")
        service.send(
            public,
            Deposit(
                operation=uuid4(),
                recipient="alice",
                destination="PL",
                text="test",
                confirmed=True,
            ),
        )
        phone = SimulatedPhone(service, "alice")
        phone.pair("pl", service.pairing_code(public))
        service.exchange(public)
        token = auth.verify("pl", auth.start("pl", "PL"), "alice")
        assert policy.allows_delivery(
            auth.resolve("pl", token),
            "receive",
            recipient="alice",
            destination="PL",
            channel="phone",
        )
        assert phone.receive("pl") is not None
        now = datetime(2026, 1, 1, 12, tzinfo=ZoneInfo(device.timezone))
        reminder = pilot.schedule(phone, "pl", now)
        revoke_person("alice", policy, auth, service)
        with pytest.raises(Unavailable):
            pilot.claim(phone, "pl", reminder, now)
        with pytest.raises(Unavailable):
            phone.receive("pl")
        with pytest.raises(PermissionError):
            auth.resolve("pl", token)
