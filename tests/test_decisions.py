"""CP-016 — internal reasons and unchanged host boundaries."""

from dataclasses import FrozenInstanceError, asdict

import pytest
from cortexidentity import Authority, Principal

from cortexpolicy import Decision, Grant, Policy, Reason
from cortexpolicy.host import checked_read


@pytest.fixture
def policy():
    rules = Policy()
    rules.configure(
        Grant(
            person="resident",
            homes={"PL"},
            share={"PL"},
            message_receive={"PL"},
            message_send={"PL"},
        )
    )
    return rules


@pytest.mark.parametrize("reason", list(Reason))
def test_reason_is_the_only_state(reason):
    decision = Decision(reason)
    assert asdict(decision) == {"reason": reason}
    assert bool(decision) is decision.allowed is (reason is Reason.ALLOWED)
    with pytest.raises(FrozenInstanceError):
        decision.reason = Reason.ALLOWED


@pytest.mark.parametrize(
    "person,site,action,scope,origin,expected",
    [
        (None, "BE", "chat", "public", None, Reason.ALLOWED),
        (None, "PL", "read", "home", "PL", Reason.NO_GRANT),
        ("unknown", "PL", "read", "home", "PL", Reason.NO_GRANT),
        ("resident", "BE", "read", "home", "BE", Reason.SITE_DENIED),
        ("resident", "PL", "read", "home", "BE", Reason.ORIGIN_MISMATCH),
        ("resident", "PL", "read", "family_calendar", None, Reason.ORIGIN_MISMATCH),
        ("resident", "PL", "read", "home", "PL", Reason.ALLOWED),
        ("resident", "PL", "create", "home", "PL", Reason.ACTION_DENIED),
        ("resident", "PL", "read", "shared", None, Reason.SCOPE_DENIED),
        ("resident", "PL", "read", "agenda", None, Reason.SCOPE_DENIED),
        ("resident", "PL", "read", "private", None, Reason.SCOPE_DENIED),
        ("resident", "PL", "read", "unknown", None, Reason.SCOPE_DENIED),
        ("resident", "PL", "unknown", "home", "PL", Reason.ACTION_DENIED),
    ],
)
def test_decision(policy, person, site, action, scope, origin, expected):
    p = Principal(device="robot", person=person, site=site)
    result = policy.decide(p, action, scope, origin=origin)
    assert result.reason is expected
    assert policy.allows(p, action, scope, origin=origin) is result.allowed


def test_share_and_revocation(policy):
    p = Principal(device="robot", person="resident", site="PL")

    def share():
        return policy.decide(
            p, "share", "home", owner=p.person, origin=p.site, destination="shared"
        )

    assert share().reason is Reason.SCOPE_DENIED
    policy.configure(
        Grant(
            person="resident",
            homes={"PL"},
            share={"PL"},
            common=True,
            common_write=True,
        )
    )
    assert share().reason is Reason.ALLOWED
    policy.revoke("resident")
    assert share().reason is Reason.NO_GRANT


@pytest.mark.parametrize(
    "action,channel,reason",
    [
        ("receive", "phone", Reason.ALLOWED),
        ("receive", "voice", Reason.CHANNEL_DENIED),
        ("send", "deposit", Reason.ALLOWED),
        ("send", "phone", Reason.CHANNEL_DENIED),
        ("receipt", "phone", Reason.ACTION_DENIED),
        ("unknown", "phone", Reason.ACTION_DENIED),
    ],
)
def test_delivery_reason(policy, action, channel, reason):
    p = Principal(device="robot", person="resident", site="PL")
    args = {"recipient": "resident", "destination": "PL", "channel": channel}
    result = policy.decide_delivery(p, action, **args)
    assert result.reason is reason
    assert policy.allows_delivery(p, action, **args) is result.allowed


def test_no_recipient_disclosure_or_logging(policy, caplog, capsys):
    p = Principal(device="synthetic_device", person="resident", site="PL")
    policy.configure(Grant(person="closed", homes={"BE"}))
    caplog.set_level("DEBUG")
    for recipient in ("missing", "closed", "resident"):
        result = policy.decide_delivery(
            p, "send", recipient=recipient, destination="BE", channel="deposit"
        )
        assert result == Decision(Reason.ACTION_DENIED)
    assert not caplog.records
    assert capsys.readouterr() == ("", "")


def test_host_does_not_forward_reason(policy):
    auth = Authority()
    token = auth.verify("robot", auth.start("robot", "PL"), "resident")
    for scope in ("home", "shared", "private"):
        with (
            pytest.raises(PermissionError) as error,
            checked_read(policy, auth, "robot", token, scope, origin="BE"),
        ):
            pytest.fail("unexpected disclosure")
        assert error.value.args == ()
