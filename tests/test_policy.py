from cortexidentity import Principal

from cortexpolicy import Grant, Policy


def test_rights():
    policy = Policy()
    p = Principal(device="a", site="BE", person="test")
    policy.configure(Grant(person="test", homes=frozenset({"BE"})))
    assert policy.allows(p, "read", "home", origin="BE")
    assert not policy.allows(p, "read", "home", origin="PL")
    assert not policy.allows(p, "create", "home", origin="BE")
    for scope in ("shared", "private", "agenda", "unknown"):
        assert not policy.allows(p, "read", scope)
    policy.revoke("test")
    assert not policy.allows(p, "read", "home", origin="BE")
