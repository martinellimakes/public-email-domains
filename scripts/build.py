"""Build deterministic release files from validated data."""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path

from validate import CATEGORIES, ROOT, load_records

FIELDS = ("domain", "provider", "category", "status", "registration",
          "countries", "sources", "first_added", "last_verified")
PERSONAL = {"freemail", "isp", "forwarding"}


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def text_list(records):
    return "".join(f"{record['domain']}\n" for record in records).encode("ascii")


def render(records):
    active = [record for record in records.values() if record["status"] == "active"]
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    for record in active:
        row = dict(record)
        for field in ("countries", "sources"):
            row[field] = json.dumps(row[field], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        writer.writerow(row)
    files = {
        "domains.txt": text_list(active),
        "domains.json": json_bytes(active),
        "domains.csv": stream.getvalue().encode("utf-8"),
        "personal.txt": text_list(record for record in active if record["category"] in PERSONAL),
        "metadata.json": json_bytes({
            "schema_version": 1,
            "active_by_category": {
                category: sum(record["category"] == category for record in active)
                for category in CATEGORIES
            },
            "canonical_by_status": dict(Counter(record["status"] for record in records.values())),
            "latest_verification": max((record["last_verified"] for record in records.values()), default=None),
        }),
    }
    for category in CATEGORIES:
        files[f"{category}.txt"] = text_list(record for record in active if record["category"] == category)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    files = render(load_records())
    args.output.mkdir(parents=True, exist_ok=True)
    for name, contents in files.items():
        target = args.output / name
        if not target.exists() or target.read_bytes() != contents:
            target.write_bytes(contents)


if __name__ == "__main__":
    main()
