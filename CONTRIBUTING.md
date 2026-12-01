# Reviewing for the atlas

Thank you for helping. Anyone with a GitHub account can review.

## What a review of a file means

You confirm that every result in the file that the proof uses is correctly stated and
correctly proved from:

- results from other files of the proof, which are reviewed separately;
- Mathlib, which is trusted;
- results from the literature that the file cites, when the file only applies them. Say so in your notes.

The Lean kernel has already checked every step. Your review asks a different question: is this a
correct and understandable piece of mathematics, and does the formal statement say what the
reading map claims? Point out definitions that do not mean what their names suggest. Point out
hypotheses that are never satisfiable, and statements that are weaker than the step needs.

## Review types

- **Approve.** You checked the whole file and found no problem.
- **Report a gap.** Something is wrong, unclear or unjustified. This marks the file and every step above it as having an open gap.
- **Resolve a gap.** Explain why a reported gap is not a problem, or point to the fix. Give the issue number of the gap.
- **Map approval** (round 1, proof steps only). The step's sketch matches its Lean statement and the steps under it.
- **Final audit** (round 3, `rh` only). Recorded once everything is verified.

## Submitting

Use the **Review this file** or **Review this step** button on the atlas. It opens an issue form.
The issue is the review: edit it to change your review. A file added by pull request is published only if it matches its issue exactly.

Reviews are published under CC BY 4.0 with your GitHub name. Contributors whose reviews are
accepted will be invited as co-authors of the paper that reports the completed review.
