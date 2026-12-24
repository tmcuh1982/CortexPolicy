"""Separate offline sources for household lists and calendars."""

from itertools import product

import pytest
from cortexidentity import Authority, Principal
from pydantic import ValidationError

from cortexpolicy import Grant, Policy
from cortexpolicy.host import checked_read, require_list_add

SITES = frozenset({"BE", "PL"})
RESOURCES = ("home_list", "shared_list", "family_calendar")
RIGHTS = {
    "list_read": ("read", "home_list"),
    "list_write": ("create", "home_list"),
    "common_list_read": ("read", "shared_list"),
    "common_list_write": ("create", "shared_list"),
    "family_calendar_read": ("read", "family_calendar"),
}


@pytest.mark.parametrize("site", SITES)
@pytest.mark.parametrize("field", [None, *RIGHTS])
def test_isolated_family_grants(site, field):
    policy = Policy()
    options = {field: True if field.startswith("common") else {site}} if field else {}
    policy.configure(
        Grant(
            person="alice",
            homes=SITES,
            common=True,
            read=set(),
            common_read=False,
            **options,
        )
    )
    for person in (None, "alice", "bob"):
        p = Principal(device=site, site=site, person=person)
        for action, scope in product(
            ("read", "create", "correct", "delete", "share", "unknown"),
            (*RESOURCES, "agenda", "private", "home", "shared"),
        ):
            expected = person == "alice" and RIGHTS.get(field) == (action, scope)
            assert (
                policy.allows(p, action, scope, origin=site, owner=person) is expected
            )


def test_memory_rights_never_open_family_sources():
    policy = Policy()
    p = Principal(device="a", site="PL", person="alice")
    policy.configure(
        Grant(
            person="alice",
            homes=SITES,
            write=SITES,
            common=True,
            common_write=True,
            correct=SITES,
            delete=SITES,
            share=SITES,
            common_correct=True,
            common_delete=True,
        )
    )
    for action, scope in product(
        ("read", "create", "delete", "correct", "share"), RESOURCES
    ):
        assert not policy.allows(p, action, scope, origin="PL", owner="alice")


@pytest.mark.parametrize("site", SITES)
def test_site_and_common_membership(site):
    other = "BE" if site == "PL" else "PL"
    policy = Policy()
    p = Principal(device=site, site=site, person="alice")
    for homes in ({other}, SITES):
        policy.configure(
            Grant(
                person="alice",
                homes=homes,
                list_read=SITES,
                list_write=SITES,
                family_calendar_read=SITES,
                common_list_read=True,
                common_list_write=True,
            )
        )
        for scope in ("home_list", "family_calendar"):
            assert policy.allows(p, "read", scope, origin=site) is (site in homes)
            for origin in (None, other):
                assert not policy.allows(p, "read", scope, origin=origin)
                assert not policy.allows(p, "create", scope, origin=origin)
        for action in ("read", "create"):
            assert not policy.allows(p, action, "shared_list")


def session():
    auth, policy = Authority(), Policy()
    policy.configure(
        Grant(
            person="alice",
            homes=SITES,
            common=True,
            list_write={"PL"},
            list_read=SITES,
            common_list_write=True,
            common_list_read=True,
            family_calendar_read={"PL"},
        )
    )
    token = auth.verify("a", auth.start("a", "PL"), "alice")
    return policy, auth, token


def test_confirmed_add_and_separate_sources():
    policy, auth, token = session()
    sources = {"home_list": [], "shared_list": [], "family_calendar": ["fictif"]}
    for scope in ("home_list", "shared_list"):
        for confirmed, recording in ((False, True), (True, False), (1, True)):
            with pytest.raises(PermissionError):
                require_list_add(
                    policy,
                    auth,
                    "a",
                    token,
                    scope,
                    origin="PL",
                    confirmed=confirmed,
                    recording=recording,
                )
        with pytest.raises(PermissionError):
            require_list_add(
                policy,
                auth,
                "a",
                token,
                scope,
                origin="BE",
                confirmed=True,
                recording=True,
            )
    require_list_add(
        policy,
        auth,
        "a",
        token,
        "home_list",
        origin="PL",
        confirmed=True,
        recording=True,
    )
    sources["home_list"].append("lait")
    for scope in ("family_calendar", "agenda", "home", "shared"):
        with pytest.raises(PermissionError):
            require_list_add(
                policy,
                auth,
                "a",
                token,
                scope,
                origin="PL",
                confirmed=True,
                recording=True,
            )
    assert sources == {
        "home_list": ["lait"],
        "shared_list": [],
        "family_calendar": ["fictif"],
    }


@pytest.mark.parametrize("scope", RESOURCES)
def test_recheck_before_output(scope):
    policy, auth, token = session()
    with checked_read(policy, auth, "a", token, scope, origin="PL"):
        pass
    with (
        pytest.raises(PermissionError),
        checked_read(policy, auth, "a", token, scope, origin="PL"),
    ):
        policy.revoke("alice")
    with (
        pytest.raises(PermissionError),
        checked_read(policy, auth, "a", token, scope, origin="PL"),
    ):
        pytest.fail("source consulted after revocation")


def test_invalid_fields():
    for options in (
        {"list_read": {"XX"}},
        {"common_list_read": 1},
        {"family_calendar_write": True},
    ):
        with pytest.raises(ValidationError):
            Grant(person="alice", **options)


def test_shared_list_is_explicit_and_session_bound():
    policy, auth, token = session()
    be = auth.verify("b", auth.start("b", "BE"), "alice")
    options = {"confirmed": True, "recording": True}
    require_list_add(policy, auth, "a", token, "shared_list", origin="PL", **options)
    with checked_read(policy, auth, "b", be, "shared_list", origin="PL"):
        pass
    for scope in ("home_list", "family_calendar"):
        with (
            pytest.raises(PermissionError),
            checked_read(policy, auth, "b", be, scope, origin="PL"),
        ):
            pytest.fail("cross-site source consulted")
    with (
        pytest.raises(PermissionError),
        checked_read(policy, auth, "b", be, "shared_list", origin="PL"),
    ):
        auth.start("b", "BE")
    with pytest.raises(PermissionError):
        require_list_add(policy, auth, "b", be, "shared_list", origin="BE", **options)


def test_family_calendar_has_no_private_fallback():
    policy, auth, token = session()
    with checked_read(policy, auth, "a", token, "family_calendar", origin="PL"):
        assert not policy.allows(
            auth.resolve("a", token), "read", "agenda", origin="PL"
        )
    with (
        pytest.raises(PermissionError),
        checked_read(policy, auth, "a", token, "agenda", origin="PL"),
    ):
        pytest.fail("private calendar consulted")
