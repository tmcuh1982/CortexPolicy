"""Domestic memory rights. The service remains authoritative for stored metadata."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from cortexidentity import Principal
from cortexmemory import Access, Fact, Store, Unavailable

from cortexpolicy import Grant, Policy
from cortexpolicy.host import memory_rights

SITES = {"BE", "PL"}
BASE = {
    "person": "alice",
    "homes": SITES,
    "write": SITES,
    "common": True,
    "common_write": True,
}
ALL = {
    "correct": SITES,
    "delete": SITES,
    "share": SITES,
    "common_correct": True,
    "common_delete": True,
}


@pytest.mark.parametrize("site", SITES)
@pytest.mark.parametrize("action", ["correct", "delete", "share"])
def test_changes_require_explicit_grant_and_ownership(site, action):
    p = Principal(device=site, site=site, person="alice")
    policy = Policy()
    dest = "shared" if action == "share" else None

    def allowed(scope="home", origin=site, owner="alice", destination=dest):
        return policy.allows(
            p, action, scope, origin=origin, owner=owner, destination=destination
        )

    for rights in ({}, ALL):
        policy.configure(Grant(**BASE, **rights))
        assert allowed() is bool(rights)
        assert allowed("shared") is (bool(rights) and action != "share")
        for scope in ("public", "private", "agenda", "unknown"):
            assert not allowed(scope)
        assert not allowed(origin=None)
        assert not allowed(origin="PL" if site == "BE" else "BE")
        assert not allowed(owner="bob")
        assert not allowed(owner=None)
        assert not allowed(destination="home")
        if action == "share":
            assert not allowed(destination=None)
    for restriction in (
        {"homes": set()},
        {"read": set()},
        {"common_write": False} if action == "share" else {"write": set()},
    ):
        policy.configure(Grant(**(BASE | ALL | restriction)))
        assert not allowed()
    policy.revoke("alice")
    assert not allowed()


@pytest.mark.parametrize(
    "scope,action,field",
    [
        ("home", "correct", "correct"),
        ("home", "delete", "delete"),
        ("home", "share", "share"),
        ("shared", "correct", "common_correct"),
        ("shared", "delete", "common_delete"),
    ],
)
def test_one_right_never_grants_another(tmp_path, scope, action, field):
    p = Principal(device="robot", site="BE", person="alice")
    grant = Grant(**BASE, **{field: True if scope == "shared" else {"BE"}})
    policy = Policy()
    policy.configure(grant)
    ctx = Access(
        **memory_rights(grant),
        device=p.device,
        site=p.site,
        recording=True,
        expires=datetime.now(UTC) + timedelta(minutes=5),
    )
    fact = Fact(text="test", source="simulation")
    with Store(tmp_path / "rights.db") as db:

        def perform(operation, key):
            if operation == "share":
                db.check_share(ctx, key, 1, confirmed=True)
            elif operation == "delete":
                db.forget(ctx, key, 1, confirmed=True)
            else:
                db.correct(ctx, key, 1, fact, confirmed=True)

        for target in ("home", "shared"):
            for op in ("correct", "delete", "share"):
                expected = (target, op) == (scope, action)
                assert (
                    policy.allows(
                        p,
                        op,
                        target,
                        origin="BE",
                        owner="alice",
                        destination="shared" if op == "share" else None,
                    )
                    is expected
                )
                item = db.create(ctx, fact, uuid4(), scope=target, confirmed=True)

                if expected:
                    perform(op, item.id)
                else:
                    with pytest.raises(Unavailable):
                        perform(op, item.id)
