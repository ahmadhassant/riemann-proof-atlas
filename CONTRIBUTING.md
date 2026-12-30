# Reviewing for the atlas

Thank you for helping. Anyone with a GitHub account can review. Reviewers without one can send
their review by email; a maintainer files it on their behalf, and it counts as their own approval.

## What a review of a file means

For an approval, identify the declarations you covered and explain how the relevant results
follow from their prerequisites. Cite the matching exposition section or provide a draft.
Record any part you could only check provisionally. The review inputs include:

- results from other files of the proof, which are reviewed separately;
- Mathlib, which is trusted for the formal build. For the exposition, identify the mathematical
  result being used and check that its hypotheses hold in this application;
- results from the literature that the file cites, when the file only applies them. Say so in your notes.

The Lean kernel has already checked every step. Your review asks a different question: is this a
correct and understandable piece of mathematics, and does the formal statement say what the
reading map claims? Point out definitions that do not mean what their names suggest. Point out
hypotheses that are never satisfiable, and statements that are weaker than the step needs.

## Use of AI tools

The Atlas is a human audit. You may use an AI tool for small help, such as recalling a term, but check the mathematics yourself and let the conclusions be your own. We do not encourage using AI for the review itself.

The review form asks you to confirm: "I checked the mathematics myself, and this review is in my own words. If I used an AI tool, I say what for." In a review filed on behalf of someone, "I" is the
reviewer, and the maintainer ticks the box only if it is true of the reviewer.

## Review types

- **Approve.** You checked every proof-relevant result in scope and supplied evidence for your conclusion.
- **Report a gap.** Something is wrong, unclear or unjustified. This marks the file and every step above it as having an open gap.
- **Resolve a gap.** Explain why a reported gap is not a problem, or point to the fix. Give the issue number of the gap.
- **Map approval** (round 1, proof steps only). The step's sketch matches its Lean statement and the steps under it.
- **Final coverage audit** (round 3, `rh` only). Records an assessment after the register's coverage threshold is met. Include a reference to the frozen audit material and any objections still outstanding.

## How the mathematical audit will finish

1. **Pilot the statement.** The first unit is `statement` on the atlas. It quotes, verbatim from the pinned Mathlib commit, the definition of `RiemannHypothesis`, the definition of `riemannZeta`, and the facts tying it to the classical zeta function. An analytic number theorist assesses whether the formal statement corresponds to classical RH and records the assessment as a signed review note, giving their name and affiliation in the form. The root `rh` cannot meet the review threshold without this unit.
2. **Pilot complete arguments.** Have subject specialists and Lean readers independently review a small set of units spanning the theorem statement, the analytic reduction, and a determinant estimate. Ask an outside reader to follow at least one complete handoff from prose alone. Use the feedback to refine the review format and estimate workload.
3. **Check the target and the interfaces.** Review the definitions behind `RiemannHypothesis` and its correspondence to the classical statement. Track every mathematical handoff with its source, result, destination, exact hypotheses, and evidence that the destination satisfies them. For literature inputs, record the precise citation and check the version, normalization, and range used. If a prerequisite is only available in Lean, supply its mathematical argument in the exposition or a referenced appendix.
4. **Develop a continuous manuscript.** Give each major argument an editor. Use consistent definitions and notation across sections. Link manuscript claims and handoffs to the pinned Lean declarations. Document intentional differences between the manuscript and Lean. Ask reviewers to record their findings independently before reconciling disagreements.
5. **Reconcile and freeze.** For each substantive gap, require a documented answer and a second review by a relevant specialist. If two specialists disagree, the unit goes to a third specialist, who breaks the tie. Record the decision and any remaining dissent. If the person who reported a gap does not answer within 14 days of our reply, another independent specialist may decide whether the gap is resolved. The original report and our reply stay public. The register closes a gap as soon as one resolution is recorded and does not check these steps, so a maintainer applies them. Reopen affected reviews when an argument or a prerequisite changes. Freeze the manuscript, source revision, cross-reference, review evidence, and gap log together.
6. **Read the proof end to end.** Commission mathematical readers independent of the writing team to follow the frozen manuscript, starting from its stated target and prerequisites and checking how the arguments compose. Publish their audit scope and the disposition of substantive objections. Submit the manuscript for external mathematical review once the authors can defend the complete argument. GitHub status tracks review activity. Wider acceptance is decided by the mathematical community.

## Submitting

Use the **Write a review** button on the atlas. It opens an issue form.

Maintainers filing an emailed review put the reviewer's name and affiliation in **Filed on behalf
of**, leave **Name and affiliation** empty, and paste the review verbatim into the notes. The
register then counts it for that reviewer, not for the maintainer's account. Keep the email as
the source record. Only the repository owner and collaborators can file on behalf of someone.
The issue is the review: edit it to change your review. A file added by pull request is published only if it matches its issue exactly.

Reviews are published under CC BY 4.0 with your GitHub name. Credit contributors for their
recorded work. Invite substantive mathematical, editorial, and audit contributors to discuss
coauthorship early. Coauthors should agree to the final manuscript and their responsibilities.
