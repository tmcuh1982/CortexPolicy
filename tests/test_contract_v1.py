"""CP-017 — compatibility of the public Python contract and local packages."""

import inspect
import tomllib
from dataclasses import fields
from importlib.metadata import version
from pathlib import Path
from typing import Literal, get_args, get_origin, get_type_hints

import pytest
from cortexidentity import Authority, Principal, Site
from cortexmemory import Access
from cortexmemory.service import Policy as MemoryPolicy
from pydantic import ValidationError

from cortexpolicy import Action, Decision, DeliveryAction, Grant, Policy, Reason, Scope
from cortexpolicy.host import (
    DeliveryRights,
    MemoryRights,
    delivery_rights,
    memory_rights,
)

ROOT = Path(__file__).resolve().parents[1]
V1 = tomllib.loads((ROOT / "docs/contrat-v1.toml").read_text())


def test_local_versions_match_lock():
    packages = tomllib.loads((ROOT / "uv.lock").read_text())["package"]
    locked = {p["name"]: p["version"] for p in packages}
    for path in (ROOT, ROOT.parent / "CortexIdentity"):
        project = tomllib.loads((path / "pyproject.toml").read_text())["project"]
        assert project["version"] == locked[project["name"]] == version(project["name"])
    assert version("pydantic") == locked["pydantic"]


def literals(annotation):
    if get_origin(annotation) is Literal:
        return set(get_args(annotation))
    return {value for branch in get_args(annotation) for value in literals(branch)}


def test_vocabulary():
    assert V1["revision"] == 1
    assert literals(Site) == set(V1["sites"])
    assert literals(Action) == set(V1["actions"])
    assert literals(Scope) == set(V1["scopes"])
    assert literals(DeliveryAction) == set(V1["delivery_actions"])
    assert literals(get_type_hints(Policy.decide_delivery)["channel"]) == set(
        V1["channels"]
    )
    assert {reason.value for reason in Reason} == set(V1["reasons"])
    assert [field.name for field in fields(Decision)] == ["reason"]


@pytest.mark.parametrize(
    "legacy,current,positional,keywords",
    [
        (
            Policy.allows,
            Policy.decide,
            ("self", "p", "action", "scope"),
            ("origin", "owner", "destination"),
        ),
        (
            Policy.allows_delivery,
            Policy.decide_delivery,
            ("self", "p", "action"),
            ("recipient", "destination", "channel"),
        ),
    ],
)
def test_call_contract(legacy, current, positional, keywords):
    params = inspect.signature(legacy).parameters
    assert params == inspect.signature(current).parameters
    assert tuple(params) == positional + keywords
    for name in positional:
        assert params[name].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    for name in keywords:
        assert params[name].kind is inspect.Parameter.KEYWORD_ONLY
        assert params[name].default is (
            None if legacy is Policy.allows else inspect.Parameter.empty
        )
    assert get_type_hints(legacy)["return"] is bool
    assert get_type_hints(current)["return"] is Decision


def test_legacy_and_explicit_grants():
    legacy = Grant.model_validate_json('{"person":"demo","homes":["PL"],"common":true}')
    assert legacy.read == legacy.homes and legacy.common_read
    explicit = Grant(
        person="demo", homes={"PL"}, common=True, read=set(), common_read=False
    )
    recovered = Grant.model_validate_json(explicit.model_dump_json())
    assert recovered == explicit
    assert all(
        not value
        for key, value in recovered.model_dump().items()
        if key not in {"person", "homes", "common"}
    )
    auth = Authority()
    token = auth.verify("a", auth.start("a", "PL"), "demo")
    p = auth.resolve("a", token)
    assert isinstance(p, Principal)
    rules = Policy()
    for grant, expected in ((legacy, True), (recovered, False)):
        rules.configure(grant)
        assert rules.allows(p, "read", "home", origin="PL") is expected
        assert rules.allows(p, "read", "shared") is expected
    auth.revoke("demo")
    with pytest.raises(PermissionError):
        auth.resolve("a", token)


@pytest.mark.parametrize(
    "extra",
    [
        {"future_right": True},
        {"private_channel": True},
        {"recording": True},
        {"inbox": True},
    ],
)
def test_unknown_or_host_only_fields_are_rejected(extra):
    with pytest.raises(ValidationError):
        Grant(person="demo", **extra)


def test_projection_contract():
    mapping = V1["memory"]
    delivery = set(V1["delivery"])
    assert set(Grant.model_fields) == set(mapping) | delivery | set(V1["policy_only"])
    assert MemoryRights.__required_keys__ == set(mapping.values())
    assert DeliveryRights.__required_keys__ == delivery
    assert set(mapping.values()) <= Access.model_fields.keys()
    for name, field in Grant.model_fields.items():
        if name == "person":
            continue
        value = True if field.annotation is bool else frozenset({"PL"})
        grant = Grant(person="demo", **{name: value})
        memory = memory_rights(grant)
        service = delivery_rights(grant)
        assert memory == {
            target: getattr(grant, source) for source, target in mapping.items()
        }
        assert service == {key: getattr(grant, key) for key in delivery}
        projected = MemoryPolicy(**memory, **service)
        for key, expected in (memory | service).items():
            assert getattr(projected, key) == expected
        assert not projected.inbox and not projected.recording
