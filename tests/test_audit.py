import json
from unittest.mock import Mock

import dns.exception
import dns.rdata
import dns.resolver
import pytest

import audit


def rr(kind, value):
    return dns.rdata.from_text("IN", kind, value)


@pytest.mark.parametrize(("responses", "expected"), [
    ([[rr("MX", "10 mail.example.com.")]], "mx"),
    ([[rr("MX", "0 .")]], "null_mx"),
    ([[rr("MX", "30 .")]], "invalid_mx"),
    ([[rr("MX", "0 ."), rr("MX", "10 mail.example.com.")]], "invalid_mx"),
    ([dns.resolver.NXDOMAIN], "nxdomain"),
    ([dns.resolver.NoNameservers], "transient"),
    ([dns.exception.Timeout], "timeout"),
    ([dns.resolver.NoAnswer, [rr("A", "192.0.2.1")], dns.resolver.NoAnswer], "missing_mx_address_fallback"),
    ([dns.resolver.NoAnswer, dns.resolver.NoAnswer, [rr("AAAA", "2001:db8::1")]], "missing_mx_address_fallback"),
    ([dns.resolver.NoAnswer, dns.resolver.NoAnswer, dns.resolver.NoAnswer], "missing_mx_no_address"),
    ([dns.resolver.NoAnswer, dns.exception.Timeout, dns.resolver.NoAnswer], "fallback_timeout"),
    ([dns.resolver.NoAnswer, dns.resolver.NoNameservers, dns.resolver.NoAnswer], "fallback_transient"),
    ([dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.resolver.NoAnswer], "fallback_inconsistent"),
])
def test_check_domain(responses, expected):
    resolver = Mock()
    resolver.resolve.side_effect = responses
    assert audit.check_domain(resolver, "example.com") == expected
    assert resolver.resolve.call_count == len(responses)
    assert all(call.kwargs == {"search": False} for call in resolver.resolve.call_args_list)


def test_issue_persistence(monkeypatch):
    calls = []
    issue = {"number": 42, "title": audit.TITLE, "user": {"login": "github-actions[bot]"}}
    state = {}
    domain = "example.com"

    def fake_gh(*args, body=None):
        calls.append(args)
        if args[0] == "api":
            impostor = dict(issue, number=99, body="", user={"login": "person"})
            return json.dumps([[impostor, issue] if "body" in issue else [impostor]])
        issue["body"] = body
        state.update(json.loads(audit.MARKER.search(body)[1]))
        return ""

    monkeypatch.setattr(audit, "gh", fake_gh)
    audit.publish_issue("owner/repo", {domain: "nxdomain"}, "1")
    assert calls[-1][:2] == ("issue", "create")
    assert "No persistent failures" in issue["body"]
    audit.publish_issue("owner/repo", {domain: "nxdomain"}, "1")
    assert calls[-1][0] == "api"
    audit.publish_issue("owner/repo", {domain: "timeout"}, "2")
    assert state["failures"][domain]["count"] == 1
    audit.publish_issue("owner/repo", {domain: "nxdomain"}, "3")
    assert calls[-1][:3] == ("issue", "edit", "42")
    assert "- `example.com`" in issue["body"]
    audit.publish_issue("owner/repo", {domain: "mx"}, "4")
    assert not state["failures"]
