#!/usr/bin/env bash
# Push the current branch, rebasing onto concurrent pushes. Exits non-zero if every attempt
# fails, so the workflow never reports a review as saved when it did not reach GitHub.
# Usage: push_with_retry.sh [attempts]
set -u
attempts=${1:-5}
for i in $(seq 1 "$attempts"); do
  if git pull --rebase --quiet && git push --quiet; then
    echo "pushed on attempt $i"
    exit 0
  fi
  git rebase --abort >/dev/null 2>&1 || true
  [ "$i" -lt "$attempts" ] && sleep "${PUSH_BACKOFF:-5}"
done
echo "push failed after $attempts attempts" >&2
exit 1
