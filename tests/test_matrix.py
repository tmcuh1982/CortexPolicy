"""CP-002/003 — droits observés sur les deux robots simulés."""

from itertools import product

import pytest
from cortexidentity import Principal

from cortexpolicy import Grant, Policy

SITES = ("BE", "PL")
SETS = ((), ("BE",), ("PL",), SITES)
FULL = Grant(person="alice", homes=SITES, write=SITES, common=True, common_write=True)


@pytest.mark.parametrize("site", SITES)
@pytest.mark.parametrize(
    "homes,write,common,common_write",
    list(product(SETS, SETS, (False, True), (False, True))),
)
def test_matrix(site, homes, write, common, common_write):
    policy = Policy()
    policy.configure(
        Grant(
            person="alice",
            homes=homes,
            write=write,
            common=common,
            common_write=common_write,
        )
    )
    p = Principal(device=site, site=site, person="alice")
    assert policy.allows(p, "chat", "public")
    for origin in (*SITES, None):
        local = site in homes and origin == site
        shared = site in homes and common
        assert policy.allows(p, "read", "home", origin=origin) is local
        assert policy.allows(p, "create", "home", origin=origin) is (
            local and site in write
        )
        assert policy.allows(p, "read", "shared", origin=origin) is shared
        assert policy.allows(p, "create", "shared", origin=origin) is (
            shared and common_write
        )


@pytest.mark.parametrize("site", SITES)
@pytest.mark.parametrize("person", [None, "unknown", "alice"])
def test_default_deny(site, person):
    policy = Policy()
    policy.configure(FULL)
    p = Principal(device=site, site=site, person=person)
    scopes = ("public", "home", "shared", "private", "agenda", "unknown", "")
    for action, scope in product(
        ("chat", "read", "create", "delete", "admin", "", "READ"), scopes
    ):
        expected = (action, scope) == ("chat", "public") or (
            person == "alice"
            and action in ("read", "create")
            and scope in ("home", "shared")
        )
        assert policy.allows(p, action, scope, origin=site) is expected


def test_replacement_and_revocation_are_personal():
    policy = Policy()
    policy.configure(FULL)
    policy.configure(Grant(person="bob", homes={"PL"}))
    alice = Principal(device="a", site="PL", person="alice")
    bob = Principal(device="b", site="PL", person="bob")
    assert policy.allows(alice, "create", "shared")
    assert not policy.allows(bob, "create", "shared")
    policy.configure(Grant(person="alice", homes={"BE"}))
    assert not policy.allows(alice, "read", "home", origin="PL")
    assert not policy.allows(alice, "read", "shared")
    policy.revoke("alice")
    assert policy.allows(bob, "read", "home", origin="PL")


@pytest.mark.parametrize("site", SITES)
@pytest.mark.parametrize(
    "read,write,common_read,common_write",
    list(product(SETS, SETS, (False, True), (False, True))),
)
def test_explicit_matrix(site, read, write, common_read, common_write):
    p = Principal(device=site, site=site, person="alice")
    policy = Policy()
    for member, common in product((False, True), repeat=2):
        policy.configure(
            Grant(
                person="alice",
                homes={site} if member else set(),
                read=read,
                write=write,
                common=common,
                common_read=common_read,
                common_write=common_write,
            )
        )
        assert policy.allows(p, "read", "home", origin=site) is (
            member and site in read
        )
        assert policy.allows(p, "create", "home", origin=site) is (
            member and site in write
        )
        assert policy.allows(p, "read", "shared") is (member and common and common_read)
        assert policy.allows(p, "create", "shared") is (
            member and common and common_write
        )


def test_invalid_read_configuration():
    from pydantic import ValidationError

    for fields in (
        {"read": None},
        {"read": {"FR"}},
        {"common_read": 1},
        {"common_read": None},
    ):
        with pytest.raises(ValidationError):
            Grant(person="alice", **fields)
