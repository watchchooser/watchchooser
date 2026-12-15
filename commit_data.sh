#!/usr/bin/env bash
# Commit scraped data and push it to main. If main moved while the job ran (someone pushed code),
# rebase onto it and retry instead of failing; on a clash in a data file the freshly scraped copy wins.
set -euo pipefail
msg="$1"
git config user.name "scraper-bot"
git config user.email "actions@users.noreply.github.com"
git add -A -- watches.json 'watches-*.json' images/ skipped.txt stock_events.json
git commit -m "$msg" || { echo "nothing changed"; exit 0; }
for attempt in 1 2 3 4 5; do
  if git push origin HEAD:main; then exit 0; fi
  echo "push rejected (attempt $attempt): main moved, rebasing onto it"
  git fetch origin main
  git rebase -X theirs origin/main          # during a rebase, "theirs" = this job's commit
  sleep $((attempt * 5))
done
echo "::error::could not push after 5 attempts; the shard artifacts are kept for 1 day, use 'Publish scrape results' with this run's id"
exit 1
