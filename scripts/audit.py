"""Observe DNS and maintain one bot-owned GitHub issue."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess

import dns.exception
import dns.name
import dns.resolver

from validate import load_records

TITLE = "Public email domain DNS audit"
MARKER = re.compile(r"<!-- dns-audit-state\n(.*?)\n-->", re.S)
HARD_FAILURES = {"nxdomain", "null_mx", "invalid_mx", "missing_mx_no_address"}


def query(resolver, name, record_type):
    try:
        return "ok", list(resolver.resolve(name, record_type, search=False))
    except dns.resolver.NXDOMAIN:
        return "nxdomain", []
    except dns.resolver.NoAnswer:
        return "missing", []
    except dns.exception.Timeout:
        return "timeout", []
    except dns.exception.DNSException:
        return "transient", []


def check_domain(resolver, domain):
    name = dns.name.from_text(domain + ".")
    result, mx = query(resolver, name, "MX")
    if result == "ok" and mx:
        root_entries = [entry for entry in mx if entry.exchange == dns.name.root]
        if not root_entries:
            return "mx"
        if len(mx) == 1 and mx[0].preference == 0:
            return "null_mx"
        return "invalid_mx"
    if result not in {"missing", "ok"}:
        return result
    ipv4, _ = query(resolver, name, "A")
    ipv6, _ = query(resolver, name, "AAAA")
    statuses = {ipv4, ipv6}
    for status in ("ok", "timeout", "transient", "nxdomain"):
        if status in statuses:
            return {
                "ok": "missing_mx_address_fallback",
                "timeout": "fallback_timeout",
                "transient": "fallback_transient",
                "nxdomain": "fallback_inconsistent",
            }[status]
    return "missing_mx_no_address"


def update_state(observations, previous, run_id):
    if previous.get("run_id") == run_id:
        return previous
    failures = {}
    for domain, outcome in sorted(observations.items()):
        old = previous.get("failures", {}).get(domain, {})
        if outcome in HARD_FAILURES:
            count = old.get("count", 0) if old.get("outcome") == outcome else 0
            failures[domain] = {"outcome": outcome, "count": min(count + 1, 2)}
        elif old and (outcome in {"timeout", "transient"} or outcome.startswith("fallback_")):
            failures[domain] = old
    return {"run_id": run_id, "failures": failures}


def issue_body(state):
    lines = [
        "DNS observations are for investigation. Dataset status requires independent evidence.",
        "",
        "A failure is listed after two runs observe the same definitive outcome. "
        "Inconclusive queries preserve prior observations.",
        "",
    ]
    persistent = [(key, value["outcome"]) for key, value in state["failures"].items()
                  if value["count"] >= 2]
    for domain, outcome in persistent[:300]:
        lines.append(f"- `{domain}` — `{outcome}`")
    if len(persistent) > 300:
        lines.append(f"- {len(persistent) - 300} additional domains are in the audit output.")
    if not persistent:
        lines.append("No persistent failures at the latest audit.")
    payload = json.dumps(state, sort_keys=True, separators=(",", ":"))
    return "\n".join([*lines, "", "<!-- dns-audit-state", payload, "-->", ""])


def gh(*args, body=None):
    result = subprocess.run(["gh", *args], input=body, text=True, check=True, stdout=subprocess.PIPE)
    return result.stdout


def publish_issue(repo, observations, run_id):
    pages = json.loads(gh("api", "--paginate", "--slurp",
                          f"repos/{repo}/issues?state=open&creator=github-actions%5Bbot%5D&per_page=100"))
    issue = next((item for page in pages for item in page
                  if item["title"] == TITLE and "pull_request" not in item
                  and item["user"]["login"] == "github-actions[bot]"), None)
    match = MARKER.search(issue["body"]) if issue else None
    previous = json.loads(match[1]) if match else {}
    state = update_state(observations, previous, run_id)
    body = issue_body(state)
    if len(body.encode("utf-8")) > 60_000:
        raise ValueError("Audit state exceeds issue size budget; inspect audit output")
    if issue and body.rstrip() != issue["body"].rstrip():
        gh("issue", "edit", str(issue["number"]), "--repo", repo, "--body-file", "-", body=body)
    elif issue is None and state["failures"]:
        gh("issue", "create", "--repo", repo, "--title", TITLE, "--body-file", "-", body=body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--repo")
    parser.add_argument("--run-id")
    args = parser.parse_args()
    if bool(args.repo) != bool(args.run_id):
        parser.error("--repo and --run-id must be supplied together")
    resolver = dns.resolver.Resolver()
    resolver.timeout = 1
    resolver.lifetime = 3
    domains = [domain for domain, record in load_records().items() if record["status"] != "retired"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = pool.map(lambda domain: check_domain(resolver, domain), domains)
        observations = dict(zip(domains, outcomes, strict=True))
    print(json.dumps(Counter(observations.values()), sort_keys=True))
    if args.output:
        args.output.write_text(json.dumps(observations, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.repo:
        publish_issue(args.repo, observations, args.run_id)


if __name__ == "__main__":
    main()
