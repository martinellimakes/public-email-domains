# Contributing

Collect public evidence that connects the exact domain to the named provider and shows how it provisions mailboxes or aliases. An official signup page, product help article or provider announcement is preferred. For legacy domains, find current evidence that existing users retain access. Registry records can corroborate ownership. Search snippets, DNS, individual email addresses and third-party list membership alone are insufficient. Record the date you verified the evidence, and use `unknown` where signup eligibility is unclear.

1. Create a branch from the current `main`.
2. Check all four category files for the domain. Normalize new domains with `scripts/validate.py`'s `normalize_domain`, and use one record in the appropriate category file.
3. Sort records by domain, country codes alphabetically, and sources by type then URL. Preserve `first_added` when updating records.
4. Run the checks below and commit the regenerated `dist/` files with canonical changes.
5. Open a pull request with the domains, evidence links, what each source establishes, any registration uncertainty, and the checks run. Explain corrections, ownership changes, status changes and removals explicitly.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/validate.py
python -m pytest -q
python scripts/build.py
```

To review a proposal locally, run the trusted base version of `scripts/policy.py` with full base and proposed Git tree commit SHAs. Use a clean base checkout and pass the proposed merge commit when available. The evaluator classifies scope and rejects invalid lifecycle changes. Validation and evidence review are independent steps. A classification of potential eligibility grants no merge permission.

## GitHub setup

- Set `main` as the default branch and protect it with pull requests, at least one maintainer approval, dismissal of stale approvals, and an up-to-date branch requirement. Restrict bypasses and prevent force pushes and deletion. Require **Dataset and tests** after the first workflow run. Before approval, inspect **Trusted change policy** in Actions and match its printed head SHA to the PR. GitHub runs the trusted job in the base context, so verify it there. Give the first import a maintainer review, since there is no trusted base policy yet.
- Enable GitHub Actions and Issues. Keep the repository's default workflow token read-only. Allow the explicit job scopes for publication to the separate `dist` branch and for issue updates in the audit. Ensure branch rules allow the Publish workflow to create and advance `dist` with a normal push. Keep fork workflows read-only and their secrets unavailable. Approve fork workflow runs as required by your settings.
- Keep auto-merge disabled for launch. Require maintainer review on workflow, tooling, policy, permissions, status and ownership changes. If automation is added later, use a trusted, independently enforced workflow and require successful validation and a trusted eligibility decision for the exact merge tree. A successful policy job can also mean human review is required. Use a required workflow ruleset where available if enforcing eligibility; status names alone do not authenticate policy output.
- On first publication, run **Publish** from `main` if needed and check the raw download URLs. Run **Audit DNS** from `main` and observe the artifact. The consolidated issue is created when a definitive finding needs tracking. Keep the issue open to retain observation history. GitHub may disable schedules on inactive public repositories.
- To activate periodic research, use [agent-instructions.md](research/agent-instructions.md) in a scheduled ChatGPT agent with web research and GitHub access. Grant only the ability to read the repository and to propose branch changes and pull requests. The agent does not need merge or repository administration rights.

Publish produces a fast-forward update only when output changes. GitHub's built-in token and the main-only push filter avoid recursive workflows. Audit records transient DNS outcomes in its run artifact and retains definitive findings across inconclusive runs. Two distinct runs with the same finding are needed for a persistent report. For very large failure sets, the audit fails with an artifact available for inspection if accumulated state exceeds GitHub's issue body budget.
