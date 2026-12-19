#!/usr/bin/env bash
# Commit data/ and push. If main moved meanwhile (the other crawl pushed first),
# start again from the latest main and redo the merge, instead of fighting a
# rebase conflict in jobs.json. The redo runs without alerts: they were sent already.
#
# usage: commit-data.sh <careers|portals> "<commit message>" [extra crawler args...]
set -u
scope="$1"
message="$2"
shift 2
extra=("$@")

git config user.name "job-tracker-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

for attempt in 1 2 3; do
  git add data/
  if git diff --cached --quiet; then
    echo "No changes to commit"
    exit 0
  fi
  git commit -q -m "$message"
  if git push -q origin HEAD:main; then
    echo "Pushed on attempt $attempt"
    exit 0
  fi
  echo "Push rejected (main moved). Redoing the merge on the latest main..."
  git fetch -q origin main
  git reset -q --hard origin/main
  python -m crawler run --only "$scope" --no-notify "${extra[@]}" || true
done

echo "Could not push after 3 attempts"
exit 1
