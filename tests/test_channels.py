"""T03, T05, T06, T17 — offline qualification of the two output paths."""

import json
from datetime import UTC, datetime, timedelta
from io import BytesIO
from uuid import uuid4

import pytest
from cortexidentity import Operation, PhoneAuthority
from cortexidentity import SimulatedPhone as IdentityPhone
from cortexmemory import Fact, Store, Unavailable
from cortexmemory.api import LocalAPI
from cortexmemory.service import DISCREET, Device, Service, SimulatedPhone
from cortexmemory.service import Policy as MemoryPolicy
from cortexmemory.simulation import Event, FakeCalendar
from pydantic import ValidationError

from cortexpolicy import Grant, Policy
from cortexpolicy.host import checked_read, memory_rights

SITES = ("PL", "BE")
GRANT = Grant(
    person="demo",
    homes=SITES,
    write=SITES,
    common=True,
    common_write=True,
    family_calendar_read=SITES,
    list_read=SITES,
)
PRIVATE = "synthetic-private-628"
EVENT = "synthetic-event-947"


@pytest.fixture
def lab(tmp_path):
    calendar = FakeCalendar(
        "demo", (Event(starts=datetime.now(UTC) + timedelta(days=1), title=EVENT),)
    )
    with Store(tmp_path / "channels.db") as store:
        service = Service(store, calendar=calendar)
        service.configure(MemoryPolicy(**memory_rights(GRANT), recording=True))
        service.configure(MemoryPolicy(person="resident", homes=SITES))
        phone = SimulatedPhone(service, "demo")
        sessions = {}
        for site in SITES:
            key = service.provision(Device(name=site, site=site, room="test"))
            public = service.start(site, key, site)
            phone.pair(site, service.pairing_code(public))
            sessions[site] = service.exchange(public)
        item = phone.create(
            "PL", Fact(text=PRIVATE, source="simulation"), uuid4(), confirmed=True
        )
        yield service, phone, sessions, item.id, calendar


def post(service, request, path, body=None, status=200):
    """Call the robot's actual WSGI surface without a socket."""
    raw = json.dumps(body or {}).encode()
    env = {
        "REQUEST_METHOD": "POST",
        "PATH_INFO": path,
        "CONTENT_LENGTH": str(len(raw)),
        "CONTENT_TYPE": "application/json",
        "HTTP_X_DEVICE": request.device,
        "HTTP_AUTHORIZATION": "Bearer " + request.key,
        "HTTP_X_SESSION": request.token,
        "wsgi.input": BytesIO(raw),
    }

    def respond(line, headers):
        assert int(line.split()[0]) == status
        assert dict(headers)["Cache-Control"] == "no-store"

    payload = b"".join(LocalAPI(service)(env, respond))
    if PRIVATE.encode() in payload or EVENT.encode() in payload:
        pytest.fail("private output on the robot channel")
    return json.loads(payload)


@pytest.mark.parametrize("role", ["guest", "resident", "demo"])
@pytest.mark.parametrize("populated", [True, False])
def test_discreet_voice_without_calendar_call(lab, role, populated):
    service, _, sessions, key, calendar = lab
    if not populated:
        calendar.events = ()
    request = sessions["BE"]
    if role != "demo":
        request = service.start("BE", request.key, "BE")
        if role == "resident":
            request = service.elevate(request, role)
    assert post(service, request, "/calendar/query") == {"reply": DISCREET}
    assert calendar.calls == 0
    known = post(service, request, "/voice/queue", {"id": str(key)}, 404)
    assert known == post(service, request, "/voice/queue", {"id": str(uuid4())}, 404)
    assert post(service, request, "/voice/next") == {"fragment": None}


def test_phone_approval_never_elevates_robot(lab):
    service, phone, sessions, key, calendar = lab
    request = sessions["BE"]
    code = phone.approve_read("BE", key)
    event_code = phone.approve_calendar("BE")
    for robot in sessions.values():
        post(service, robot, "/voice/queue", {"id": str(key)}, 404)
        post(service, robot, "/voice/queue", {"id": str(key), "channel": "phone"}, 400)
        assert not post(service, robot, "/memories/search", {"scope": "private"})
    with pytest.raises(Unavailable):
        phone.read("BE", event_code, key)
    with pytest.raises(Unavailable):
        phone.next_event("BE", code)
    assert phone.read("BE", code, key).fact.text == PRIVATE
    assert phone.next_event("BE", event_code).title == EVENT
    for site in SITES:
        with pytest.raises(Unavailable):
            phone.read(site, code, key)
        with pytest.raises(Unavailable):
            phone.next_event(site, event_code)
    assert calendar.calls == 1
    assert post(service, request, "/voice/next") == {"fragment": None}


@pytest.mark.parametrize(
    "event",
    ["expired", "replaced", "revoked", "other_device", "unpaired", "wrong_target"],
)
def test_failed_phone_never_falls_back_to_speaker(lab, event, monkeypatch):
    service, phone, sessions, key, calendar = lab
    instant = datetime.now(UTC)

    class Clock:
        @staticmethod
        def now(tz):
            return instant

    monkeypatch.setattr("cortexmemory.service.datetime", Clock)
    code = phone.approve_read("PL", key)
    approval = phone.approve_calendar("PL")
    site = "PL"
    if event == "expired":
        instant += timedelta(seconds=60)
    elif event == "replaced":
        service.start(site, sessions[site].key, site)
    elif event == "revoked":
        service.revoke_person("demo")
    elif event == "other_device":
        site = "BE"
    elif event == "unpaired":
        phone = SimulatedPhone(service, "demo")
    else:
        with pytest.raises(Unavailable):
            phone.read(site, code, uuid4())
        phone.approve_calendar(site)
    with pytest.raises(Unavailable):
        phone.read(site, code, key)
    with pytest.raises(Unavailable):
        phone.next_event(site, approval)
    assert calendar.calls == 0
    for robot in sessions.values():
        try:
            fragment = service.speak(robot)
        except Unavailable:
            continue
        assert fragment is None


@pytest.mark.parametrize("event", ["speaker", "revoked", "end"])
def test_interrupt_between_voice_fragments(lab, event):
    service, phone, sessions, key, _ = lab
    robot = sessions["PL"]
    code = phone.approve_read("PL", key)
    note = service.create(
        robot,
        Fact(text="a" * 40 + "b" * 40, source="test"),
        uuid4(),
        scope="home",
        confirmed=True,
    )
    post(service, robot, "/voice/queue", {"id": str(note.id)})
    assert post(service, robot, "/voice/next") == {"fragment": "a" * 40}
    if event == "speaker":
        service.start("PL", robot.key, "PL")
    elif event == "revoked":
        service.revoke_person("demo")
    else:
        service.end(robot)
    post(service, robot, "/voice/next", status=404)
    with pytest.raises(Unavailable):
        phone.read("PL", code, key)
    fresh = service.elevate(service.start("PL", robot.key, "PL"), "resident")
    assert post(service, fresh, "/voice/next") == {"fragment": None}


def test_identity_confirmation_is_not_voice_permission():
    provider = IdentityPhone("demo")
    auth = PhoneAuthority(provider=provider, simulated_keys={"lab": "synthetic"})
    auth.provision_device("a", "PL", "test", "lab")
    auth.register_person("demo")
    policy = Policy()
    policy.configure(GRANT)
    public = auth.start("a", key="synthetic")
    pairing = auth.begin_pairing("a", public, "demo")
    proof = auth.exchange("a", public, pairing.code, provider.approve(pairing))
    token = auth.finish_pairing("a", public, proof)
    args = {"action": "read", "resource": "item_1", "recipient": "demo"}
    with pytest.raises(ValidationError):
        Operation(**args, channel="voice")
    operation = Operation(**args, channel="phone")
    challenge = auth.begin_confirmation("a", token, operation)
    proof = auth.exchange("a", token, challenge.code, provider.approve(challenge))
    auth.consume_confirmation("a", token, proof, operation)
    with pytest.raises(PermissionError):
        auth.consume_confirmation("a", token, proof, operation)
    for scope in ("private", "agenda", "message", "reminder"):
        with (
            pytest.raises(PermissionError),
            checked_read(policy, auth, "a", token, scope, origin="PL"),
        ):
            pytest.fail("private source opened for speech")
    with checked_read(policy, auth, "a", token, "family_calendar", origin="PL"):
        pass


@pytest.mark.parametrize("source", ["memory", "calendar"])
def test_phone_disconnected_during_private_load(lab, monkeypatch, source):
    service, phone, sessions, key, calendar = lab
    request = sessions["PL"]

    def interrupt(load):
        def wrapped(*args, **kwargs):
            result = load(*args, **kwargs)
            service.end(request)
            return result

        return wrapped

    if source == "memory":
        monkeypatch.setattr(Store, "current", interrupt(Store.current))
        code = phone.approve_read("PL", key)
        with pytest.raises(Unavailable):
            phone.read("PL", code, key)
    else:
        monkeypatch.setattr(calendar, "upcoming", interrupt(calendar.upcoming))
        code = phone.approve_calendar("PL")
        with pytest.raises(Unavailable):
            phone.next_event("PL", code)
    post(service, request, "/voice/next", status=404)
    fresh = service.start("PL", request.key, "PL")
    assert post(service, fresh, "/voice/next") == {"fragment": None}
    assert post(service, sessions["BE"], "/voice/next") == {"fragment": None}


def test_phone_unavailable_then_new_private_approval(lab):
    service, phone, sessions, key, _ = lab
    service.end(sessions["PL"])
    with pytest.raises(Unavailable):
        phone.approve_read("PL", key)
    fresh = service.start("PL", sessions["PL"].key, "PL")
    assert post(service, fresh, "/voice/next") == {"fragment": None}
    phone.pair("PL", service.pairing_code(fresh))
    robot = service.exchange(fresh)
    assert post(service, robot, "/voice/next") == {"fragment": None}
    assert phone.read("PL", phone.approve_read("PL", key), key).id == key
    assert post(service, robot, "/voice/next") == {"fragment": None}
