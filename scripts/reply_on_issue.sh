#!/usr/bin/env bash
# Reply on a Review issue according to what the sync run actually did.
# Inputs (environment): N, SYNCED (sync step outcome), ACTION (recorded|removed|unchanged|invalid),
# ERRORS, SAVED (commit-and-push step outcome). Uses `gh`. Exits non-zero if the record did not
# reach the repository, so the failed run is visible to maintainers.
set -u
comment() { gh issue comment "$N" --body "$1"; }

if [ "${SYNCED:-}" != "success" ]; then
  comment "The review could not be checked because of an internal error. A maintainer will re-run the job. Nothing was recorded."
  exit 1
fi
if [ "${SAVED:-}" != "success" ]; then
  comment "The review was checked, but the repository could not be updated. Nothing was changed. A maintainer will re-run the job."
  exit 1
fi
case "${ACTION:-}" in
  recorded)
    comment "Recorded in \`reviews/issue-$N.json\`. Thank you. It can take up to 10 minutes to appear on the atlas. If it is not shown after that, hard-refresh the page (Ctrl+Shift+R, or Cmd+Shift+R on a Mac)."
    gh issue close "$N" --reason completed ;;
  removed)
    comment "This issue is no longer an accepted review (it was labelled \`rejected\` or lost the \`review\` label), so its record was removed from the register." ;;
  invalid)
    comment "The review could not be recorded:
${ERRORS}

Edit the issue to fix this, and it will be checked again. Any earlier record from this issue has been removed." ;;
  test)
    comment "Test received: the form works. Because you chose **Test only**, nothing was recorded and the atlas is unchanged. Thank you for trying it."
    gh issue close "$N" --reason "not planned" ;;
  unchanged) ;;
  *)
    comment "Unexpected result '${ACTION:-}'. A maintainer will look at the run."
    exit 1 ;;
esac
