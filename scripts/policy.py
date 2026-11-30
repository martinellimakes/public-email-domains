"""Classify a proposed Git change using this trusted copy of the policy."""
import argparse
import json
import re
import subprocess

DATA = {f"data/{category}.json" for category in ("freemail", "isp", "disposable", "forwarding")}
DIST = {f"dist/{name}" for name in (
    "domains.txt", "domains.json", "domains.csv", "personal.txt", "freemail.txt",
    "isp.txt", "disposable.txt", "forwarding.txt", "metadata.json",
)}
ELIGIBLE_PATHS = DATA | DIST | {"research/coverage.json"}
MAINTENANCE_FIELDS = {"sources", "last_verified"}


def compare(before, after, changed):
    review = [f"Review path {path!r}" for path in sorted(changed - ELIGIBLE_PATHS)]
    violations = []
    for domain in sorted(before):
        old = before[domain]
        new = after.get(domain)
        if new is None:
            review.append(f"Removed {domain!r}")
            continue
        if old["first_added"] != new["first_added"]:
            violations.append(f"Changed first_added for {domain!r}")
        if old["status"] == "retired" and new["status"] != "retired":
            violations.append(f"Retired domain cannot transition to {new['status']!r}: {domain!r}")
        if new["last_verified"] < old["last_verified"]:
            violations.append(f"Verification date moved backwards for {domain!r}")
        changed_fields = {key for key in old.keys() | new.keys() if old.get(key) != new.get(key)}
        if changed_fields - MAINTENANCE_FIELDS:
            review.append(f"{domain!r} changed {', '.join(sorted(changed_fields - MAINTENANCE_FIELDS))}")
        if any(source not in new["sources"] for source in old["sources"]):
            review.append(f"Evidence removed or replaced for {domain!r}")
    for domain in sorted(after.keys() - before.keys()):
        if after[domain]["status"] != "active":
            review.append(f"New non-active record {domain!r}")
    return review, violations


def git(*args):
    return subprocess.check_output(["git", *args])


def records_at(revision):
    records = {}
    for path in sorted(DATA):
        entry = git("ls-tree", revision, "--", path)
        if not entry.startswith(b"100644 blob "):
            raise ValueError(f"Expected a regular canonical data file at {path}")
        object_id = entry.split()[2].decode("ascii")
        if int(git("cat-file", "-s", object_id)) > 16 * 1024 * 1024:
            raise ValueError(f"Canonical file too large at {path}")
        for record in json.loads(git("cat-file", "blob", object_id)):
            domain = record["domain"]
            if domain in records:
                raise ValueError(f"Duplicate record {domain!r}")
            records[domain] = record
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("head")
    args = parser.parse_args()
    if not all(re.fullmatch(r"[0-9a-f]{40}", rev) for rev in (args.base, args.head)):
        parser.error("Expected full Git commit SHAs")
    try:
        changed = set(git("diff", "--no-renames", "--name-only", "-z", args.base, args.head, "--")
                      .decode("utf-8", errors="surrogateescape").split("\0")) - {""}
        review, violations = compare(records_at(args.base), records_at(args.head), changed)
    except (ValueError, KeyError, TypeError, RecursionError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Could not evaluate change: {ascii(str(exc))}\n")
    if violations:
        print("Policy rejected the change")
        for reason in violations:
            print(ascii(reason))
        return 1
    if review:
        print("Human review required")
        for reason in review:
            print(ascii(reason))
    else:
        print("Potentially eligible for automated merge after independent validation and repository rules")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
