"""CP-005 — comparaison avec le stockage et le service réels, hors ligne."""

from datetime import UTC, datetime, timedelta
from itertools import product
from uuid import uuid4

import pytest
from cortexidentity import Principal
from cortexmemory import Access, Fact, Store, Unavailable
from cortexmemory.service import Device, Service, SimulatedPhone
from cortexmemory.service import Policy as MemoryPolicy

from cortexpolicy import Grant, Policy
from cortexpolicy.host import memory_rights

SITES = ("BE", "PL")
SETS = ((), ("BE",), ("PL",), SITES)
FACT = Fact(text="objet fictif", source="simulation")


def access(site, grant, **options):
    return Access(
        device=site,
        site=site,
        **memory_rights(grant),
        expires=datetime.now(UTC) + timedelta(minutes=5),
        **options,
    )


@pytest.mark.parametrize("site", SITES)
def test_store_matches_policy(tmp_path, site):
    policy = Policy()
    p = Principal(device=site, site=site, person="alice")
    with Store(tmp_path / "test.sqlite") as store:
        samples = []
        for origin in SITES:
            full = Grant(
                person="alice", homes=SITES, write=SITES, common=True, common_write=True
            )
            seed = access(origin, full, recording=True, private_channel=True)
            for scope in ("home", "shared", "private"):
                samples.append(
                    store.create(seed, FACT, uuid4(), scope=scope, confirmed=True)
                )

        for homes, write, common, common_write in product(
            SETS, SETS, (False, True), (False, True)
        ):
            grant = Grant(
                person="alice",
                homes=homes,
                write=write,
                common=common,
                common_write=common_write,
            )
            policy.configure(grant)
            ctx = access(site, grant, recording=True)
            for item in samples:
                if policy.allows(p, "read", item.scope, origin=item.site):
                    assert store.current(ctx, item.id).id == item.id
                else:
                    with pytest.raises(Unavailable):
                        store.current(ctx, item.id)
            for scope in ("home", "shared", "private"):
                if policy.allows(p, "create", scope, origin=site):
                    assert (
                        store.create(
                            ctx, FACT, uuid4(), scope=scope, confirmed=True
                        ).site
                        == site
                    )
                else:
                    with pytest.raises(Unavailable):
                        store.create(ctx, FACT, uuid4(), scope=scope, confirmed=True)


@pytest.mark.parametrize("recording,confirmed", [(True, False), (False, True)])
def test_permission_alone_does_not_commit(tmp_path, recording, confirmed):
    grant = Grant(person="alice", homes={"PL"}, write={"PL"})
    policy = Policy()
    policy.configure(grant)
    p = Principal(device="PL", site="PL", person="alice")
    assert policy.allows(p, "create", "home", origin="PL")
    ctx = access("PL", grant, recording=recording)
    with Store(tmp_path / "test.sqlite") as store:
        with pytest.raises(Unavailable):
            store.create(ctx, FACT, uuid4(), scope="home", confirmed=confirmed)
        assert not store.search(ctx)


def test_service_search_limit_and_independent_revocation(tmp_path):
    policy = Policy()
    policy.configure(
        Grant(
            person="alice", homes={"BE"}, write={"BE"}, common=True, common_write=True
        )
    )
    p = Principal(device="robot", site="BE", person="alice")
    with Store(tmp_path / "test.sqlite") as store:
        service = Service(store)
        key = service.provision(Device(name="robot", site="BE", room="lab"))
        service.configure(
            MemoryPolicy(
                person="alice",
                homes={"BE"},
                writable_homes={"BE"},
                common=True,
                common_write=True,
                recording=True,
            )
        )
        public = service.start("robot", key, "BE")
        SimulatedPhone(service, "alice").pair("robot", service.pairing_code(public))
        request = service.exchange(public)
        local = service.create(request, FACT, uuid4(), scope="home", confirmed=True)
        for _ in range(100):
            service.create(request, FACT, uuid4(), scope="shared", confirmed=True)
        assert policy.allows(p, "read", "home", origin="BE")
        results = service.search(request, limit=100)
        assert service.search(request, scope="home", limit=1) == [local]
        assert service.search(request, scope="home", origin="PL") == []
        assert len(results) == 100
        assert all(item.scope == "shared" for item in results)
        assert service.current(request, local.id).id == local.id

        # Les autorités sont indépendantes dans le prototype.
        policy.revoke("alice")
        assert not policy.allows(p, "read", "home", origin="BE")
        assert service.current(request, local.id).id == local.id
        service.revoke_person("alice")
        with pytest.raises(Unavailable):
            service.current(request, local.id)


def test_coordinated_revocation(tmp_path):
    from cortexidentity import Authority

    from cortexpolicy.host import revoke_person

    auth = Authority()
    policy = Policy()
    with Store(tmp_path / "sessions.sqlite") as db:
        service = Service(db)
        for person in ("alice", "bob"):
            policy.configure(Grant(person=person, homes=SITES, common=True))
            service.configure(MemoryPolicy(person=person, homes=SITES, common=True))

        def login(device, site, person):
            key = service.provision(Device(name=device, site=site, room="lab"))
            request = service.elevate(service.start(device, key, site), person)
            token = auth.verify(device, auth.start(device, site), person)
            assert policy.allows(auth.resolve(device, token), "read", "shared")
            assert service.search(request) == []
            return token, request

        sessions = [login(site, site, "alice") for site in SITES]
        other, request = login("other", "PL", "bob")
        previous = auth.resolve("BE", sessions[0][0])
        for _ in range(2):
            revoke_person("alice", policy, auth, service)
        assert not policy.allows(previous, "read", "shared")
        assert policy.allows(auth.resolve("other", other), "read", "shared")
        assert service.search(request) == []
        for site, (token, old) in zip(SITES, sessions, strict=True):
            with pytest.raises(PermissionError):
                auth.resolve(site, token)
            with pytest.raises(Unavailable):
                service.search(old)


def test_identity_failure_still_revokes_memory(monkeypatch, tmp_path):
    from cortexidentity import Authority

    from cortexpolicy.host import revoke_person

    auth = Authority()
    policy = Policy()
    policy.configure(Grant(person="alice", homes={"PL"}))
    p = Principal(device="robot", site="PL", person="alice")

    def unavailable(person):
        raise RuntimeError

    with Store(tmp_path / "failure.sqlite") as db:
        service = Service(db)
        service.configure(MemoryPolicy(person="alice", homes={"PL"}))
        key = service.provision(Device(name="robot", site="PL", room="lab"))
        request = service.elevate(service.start("robot", key, "PL"), "alice")
        monkeypatch.setattr(auth, "revoke", unavailable)
        with pytest.raises(RuntimeError):
            revoke_person("alice", policy, auth, service)
        assert not policy.allows(p, "read", "home", origin="PL")
        with pytest.raises(Unavailable):
            service.search(request)


def test_projection_has_no_implicit_consent():
    grant = Grant(person="alice", homes=SITES, write={"PL"}, common=True)
    rights = MemoryPolicy(**memory_rights(grant))
    assert rights.person == grant.person
    assert rights.homes == grant.homes
    assert rights.writable_homes == grant.write
    assert rights.common and not rights.common_write
    assert not rights.recording and not rights.inbox


@pytest.mark.parametrize("site", SITES)
def test_projection_of_explicit_read_rights(tmp_path, site):
    p = Principal(device=site, site=site, person="alice")
    policy = Policy()
    with Store(tmp_path / "explicit.sqlite") as store:
        seed = access(
            site,
            Grant(
                person="alice", homes=SITES, write=SITES, common=True, common_write=True
            ),
            recording=True,
        )
        for scope in ("home", "shared"):
            store.create(seed, FACT, uuid4(), scope=scope, confirmed=True)
        for read, common_read in product(SETS, (True, False)):
            grant = Grant(
                person="alice",
                homes=SITES,
                read=read,
                write=SITES,
                common=True,
                common_read=common_read,
                common_write=True,
            )
            policy.configure(grant)
            ctx = access(site, grant, recording=True)
            expected = {
                scope
                for scope in ("home", "shared")
                if policy.allows(p, "read", scope, origin=site)
            }
            assert {item.scope for item in store.search(ctx)} == expected
