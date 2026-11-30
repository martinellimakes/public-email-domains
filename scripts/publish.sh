#!/usr/bin/env bash
set -euo pipefail

generated="$(realpath "$1")"
source_commit="$(git rev-parse HEAD)"
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'

if git ls-remote --exit-code --heads origin refs/heads/dist >/dev/null; then
    git fetch --no-tags --depth=1 origin refs/heads/dist
    git switch --detach FETCH_HEAD
    git rm -r --ignore-unmatch -- .
else
    result=$?
    if [[ "$result" != 2 ]]; then
        exit "$result"
    fi
    git switch --orphan dist
fi
cp -- "$generated"/* .
git add --all
if git diff --cached --quiet; then
    exit 0
fi
git commit -m "Publish distributions from ${source_commit}"
git push origin HEAD:refs/heads/dist
