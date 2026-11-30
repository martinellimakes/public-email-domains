"""Validate canonical data without network access."""
import argparse
from datetime import date, datetime, timezone
import ipaddress
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit

import idna
from jsonschema import Draft202012Validator, FormatChecker
import pycountry

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = ("freemail", "isp", "disposable", "forwarding")
COUNTRIES = {country.alpha_2 for country in pycountry.countries}
MAX_FILE_BYTES = 16 * 1024 * 1024


def normalize_domain(value):
    domain = idna.encode(value, uts46=True, std3_rules=True).decode("ascii").lower()
    labels = domain.split(".")
    if len(labels) < 2 or not labels[-1] or labels[-1].isdigit():
        raise ValueError("Expected a multi-label DNS domain")
    return domain


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key {key!r}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"Invalid JSON constant {value}")


def read_json(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError(f"{path.name} exceeds the size limit")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def usable_text(value):
    return (
        value == value.strip()
        and not any(unicodedata.category(char).startswith("C") for char in value)
    )


def validate_url(value):
    if not usable_text(value) or any(char.isspace() or char == "\\" for char in value):
        raise ValueError("Invalid evidence URL characters")
    url = urlsplit(value)
    if (url.scheme != "https" or not url.hostname or url.username is not None
            or url.password is not None or url.port not in (None, 443)):
        raise ValueError("Evidence must use a public HTTPS hostname without credentials")
    host = normalize_domain(url.hostname)
    if host.endswith((".localhost", ".local", ".internal", ".test", ".invalid", ".example")):
        raise ValueError("Evidence hostname is reserved for local or example use")
    try:
        ipaddress.ip_address(url.hostname)
    except ValueError:
        return
    raise ValueError("Evidence hostname must not be an IP address")


def validate_record(record, category, today):
    if record["domain"] != normalize_domain(record["domain"]):
        raise ValueError("Domain must be lowercase canonical IDNA ASCII")
    if record["category"] != category:
        raise ValueError("Category does not match filename")
    provider = record["provider"]
    spreadsheet_text = unicodedata.normalize("NFKC", provider).lstrip()
    if not usable_text(provider) or spreadsheet_text.startswith(("=", "+", "-", "@")):
        raise ValueError("Unsafe provider name")
    countries = record["countries"]
    if countries != sorted(countries) or not set(countries) <= COUNTRIES:
        raise ValueError("Countries must be sorted ISO 3166-1 alpha-2 codes")
    urls = [source["url"] for source in record["sources"]]
    if len(set(urls)) != len(urls):
        raise ValueError("Duplicate evidence URL")
    if record["sources"] != sorted(record["sources"], key=lambda item: (item["type"], item["url"])):
        raise ValueError("Sources must be sorted by type and URL")
    for url in urls:
        validate_url(url)
    dates = [record["first_added"], record["last_verified"]]
    if not all(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) for value in dates):
        raise ValueError("Dates must use YYYY-MM-DD")
    added, verified = map(date.fromisoformat, dates)
    if not added <= verified <= today:
        raise ValueError("Expected first_added <= last_verified <= current UTC date")


def load_records(root=ROOT, today=None):
    today = today or datetime.now(timezone.utc).date()
    schema = read_json(root / "schema/domain.schema.json")
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    records = {}
    for category in CATEGORIES:
        path = root / "data" / f"{category}.json"
        items = read_json(path)
        if not isinstance(items, list):
            raise ValueError(f"{path.name} must contain an array")
        domains = []
        for index, record in enumerate(items):
            try:
                error = next(validator.iter_errors(record), None)
                if error:
                    raise ValueError(f"Schema violation at {list(error.path)!r}: {error.validator}")
                validate_record(record, category, today)
                domain = record["domain"]
                if domain in records:
                    raise ValueError(f"Duplicate domain {domain!r}")
                records[domain] = record
                domains.append(domain)
            except ValueError as exc:
                raise ValueError(f"{path.name}[{index}]: {exc}") from exc
        if domains != sorted(domains):
            raise ValueError(f"{path.name} must be sorted by domain")
    return dict(sorted(records.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        records = load_records(args.root)
    except (OSError, ValueError, RecursionError) as exc:
        parser.exit(1, f"Validation failed: {str(exc)!r}\n")
    print(f"Validated {len(records)} domains")


if __name__ == "__main__":
    main()
