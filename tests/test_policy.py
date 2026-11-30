from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from policy import compare
from test_dataset import record

ROOT = Path(__file__).resolve().parents[1]


def test_additive_changes():
    old = record()
    new = deepcopy(old)
    new["sources"].append({"type": "provider", "url": "https://provider.co.uk/signup"})
    new["last_verified"] = "2025-03-01"
    addition = record(domain="new.example.com")
    assert compare({old["domain"]: old}, {new["domain"]: new, addition["domain"]: addition},
                   {"data/freemail.json", "dist/domains.txt", "research/coverage.json"}) == ([], [])


@pytest.mark.parametrize("change", [
    {"category": "isp"},
    {"provider": "Other provider"},
    {"status": "retired"},
    {"sources": [{"type": "provider", "url": "https://provider.co.uk/new"}]},
])
def test_sensitive_changes(change):
    old = record()
    new = record(**change)
    review, rejected = compare({old["domain"]: old}, {new["domain"]: new}, {"data/freemail.json"})
    assert review and not rejected


def test_deleted_domain():
    old = record()
    assert compare({old["domain"]: old}, {}, {"data/freemail.json"})[0]


@pytest.mark.parametrize("before,after", [
    ({"status": "retired"}, {"status": "active"}),
    ({"status": "retired"}, {"status": "uncertain"}),
    ({}, {"first_added": "2024-12-31"}),
    ({}, {"last_verified": "2025-01-10"}),
])
def test_invalid_lifecycle(before, after):
    old, new = record(**before), record(**after)
    assert compare({old["domain"]: old}, {new["domain"]: new}, {"data/freemail.json"})[1]


def test_pr_policy_mutation(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "-q")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.com")
    shutil.copytree(ROOT / "data", tmp_path / "data")
    (tmp_path / "scripts").mkdir()
    policy = tmp_path / "scripts/policy.py"
    shutil.copyfile(ROOT / "scripts/policy.py", policy)
    git("add", ".")
    git("commit", "-qm", "Base")
    base = git("rev-parse", "HEAD")
    policy.write_text("raise RuntimeError('proposed policy must never be executed')")
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "validate.yml").write_text("permissions: write-all")
    git("add", ".")
    git("commit", "-qm", "Proposed policy change")
    head = git("rev-parse", "HEAD")
    trusted = tmp_path / "trusted-policy.py"
    trusted.write_text(git("show", f"{base}:scripts/policy.py"))
    result = subprocess.run([sys.executable, "-I", str(trusted), base, head],
                            cwd=tmp_path, capture_output=True, text=True, check=True)
    assert "Human review required" in result.stdout
    assert "scripts/policy.py" in result.stdout
    assert ".github/workflows/validate.yml" in result.stdout
