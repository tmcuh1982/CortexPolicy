"""CP-004 — le serveur résout à nouveau la session avant restitution."""

import pytest
from cortexidentity import Authority

from cortexpolicy import Grant, Policy


@pytest.mark.parametrize("event", ["expiry", "replacement", "end", "revocation"])
def test_session_between_search_and_output(event):
    now = 0
    auth = Authority(clock=lambda: now)
    policy = Policy()
    grant = Grant(person="alice", homes={"BE", "PL"}, common=True)
    policy.configure(grant)
    public = auth.start("robot", "BE")
    assert not policy.allows(auth.resolve("robot", public), "read", "shared")
    token = auth.verify("robot", public, "alice")
    with pytest.raises(PermissionError):
        auth.resolve("robot", public)
    other = auth.verify("second", auth.start("second", "PL"), "alice")
    with pytest.raises(PermissionError):
        auth.resolve("second", token)
    now = 299
    previous = auth.resolve("robot", token)
    assert policy.allows(previous, "read", "shared")
    if event == "expiry":
        now = 300
    elif event == "replacement":
        fresh = auth.start("robot", "BE")
        assert not policy.allows(auth.resolve("robot", fresh), "read", "shared")
    elif event == "end":
        auth.end("robot")
    else:
        policy.revoke("alice")
        assert not policy.allows(previous, "read", "shared")
        auth.revoke("alice")
        policy.configure(grant)
    with pytest.raises(PermissionError):
        auth.resolve("robot", token)
    if event in ("expiry", "revocation"):
        with pytest.raises(PermissionError):
            auth.resolve("second", other)
    else:
        assert policy.allows(auth.resolve("second", other), "read", "shared")
    # Limite du contrat actuel : un Principal conservé ne porte aucune expiration.
    assert policy.allows(previous, "read", "shared")


@pytest.mark.parametrize(
    "event", ["expiry", "same_person", "other_person", "end", "rights", "ok"]
)
def test_checked_read_releases_only_after_revalidation(event):
    from cortexpolicy.host import checked_read

    now = 0
    auth = Authority(clock=lambda: now)
    policy = Policy()
    for person in ("alice", "bob"):
        policy.configure(Grant(person=person, homes={"PL"}, common=True))
    token = auth.verify("a", auth.start("a", "PL"), "alice")
    output = []

    def deliver():
        nonlocal now
        with checked_read(policy, auth, "a", token, "shared"):
            if event == "expiry":
                now = 300
            elif event in ("same_person", "other_person"):
                auth.verify(
                    "a",
                    auth.start("a", "PL"),
                    "alice" if event == "same_person" else "bob",
                )
            elif event == "end":
                auth.end("a")
            elif event == "rights":
                policy.configure(Grant(person="alice", homes={"PL"}))
        output.append(True)

    if event == "ok":
        deliver()
        assert output
    else:
        with pytest.raises(PermissionError):
            deliver()
        assert not output
    with (
        pytest.raises(PermissionError),
        checked_read(policy, auth, "a", token, "private"),
    ):
        pytest.fail("unexpected read")
