# Riemann Proof Atlas: a distributed human audit

An open project to audit and explain a Lean 4 proof of Mathlib's formal statement of the Riemann
hypothesis. Lean kernel-checked. The Atlas's structured human audit is pending.
It is Levent Alpöge's proof, with Claude. The atlas uses the readable edition by Luke Sernau and
colleagues at Anthropic, with Claude, [lsernau/grh-lean](https://github.com/lsernau/grh-lean) at
commit `72fead1` (attribution as given on
[Michael Rubinstein's project page](https://www.math.uwaterloo.ca/~mrubinst/alpoge_claude_grh/)).
That edition is a shorter rewriting of Alpöge's original Lean proof, and Claude wrote its Lean text. We are auditing the argument as presented in Anthropic's readable rewrite of
Alpöge's proof.

The proof compiles, and its five headline theorems use only Lean's three standard axioms
(`propext`, `Classical.choice`, `Quot.sound`). The readable edition has about 300,000 lines of
code, or 477,000 lines including comments and blank lines; the line counts on the site are of
the second kind. That is too long for one person to review alone. The atlas indexes **802 review
units, one per source file**, each under 1,500 lines, plus the pilot unit `statement` (803 in
all, the count used by the audit certificate). The root file imports 803 files; one of them,
`New.Spanning.RemainingTerms.Denominators`, is not used by the proof and is not a unit.

## Review a unit

No Lean or Mathlib knowledge is needed. For a unit you review we provide a plain-mathematics
note, written like a short paper, with the questions a reviewer answers; the published notes are
in [`docs/notes/`](docs/notes/). Submit with the **Write a review** button on the unit's page of
the [atlas](https://ahmadhassant.github.io/riemann-proof-atlas/), or email a signed review to
hasanat@mutah.edu.jo and a maintainer files it on your behalf. Every review is credited by name in
the Atlas's public register, and reviewers who complete two units are invited to co-author the
results paper. To volunteer, write to the same address.

## What this does and does not establish

- **The formal target is classical RH.** Mathlib defines `RiemannHypothesis`
  (`Mathlib/NumberTheory/LSeries/RiemannZeta.lean`, line 185, at the pinned Mathlib commit) as
  `∀ s, riemannZeta s = 0 → (¬∃ n : ℕ, s = -2 * (n + 1)) → s ≠ 1 → s.re = 1 / 2`.
  Mathlib proves that `riemannZeta s = ∑ n⁻ˢ` for `Re s > 1` and that it vanishes at −2, −4, ….
  The condition `s ≠ 1` only excludes the pole, where Mathlib stores a placeholder value.
  The first pilot unit, `statement`, asks an analytic number theorist to assess this
  correspondence in a signed review note. Until then it is our reading, not a reviewed claim.
- **What the machine checks rely on.** We trust three things: the Lean 4.35.0 kernel, the
  definitions in Mathlib at commit `56a0058` that the theorem statements use, and the three axioms
  above. Mathlib's own proofs are kernel-checked along with everything else. Our build ran the
  kernel on every declaration. Kernel replay with `leanchecker` and the independent checkers
  (nanoda, con-leche, con-ron) were run by the upstream project and its published verifications,
  not by us.
- **What it is not.** It is not an independent second proof: the readable edition follows
  Alpöge's method, and parts of it were carried over from the original (about 17.4 million lines
  of Lean). We are auditing the argument as presented in Anthropic's readable rewrite of
  Alpöge's proof. A green status on the site means only that the register's review threshold has
  been met. It does not mean the mathematical community has accepted the proof.

The review aims to produce a continuous mathematical exposition with an evidence trail from each
argument to the pinned Lean source. The public register tracks review progress.

## What was checked by machine

See [`data/build-report.json`](data/build-report.json).

- Build of the pinned readable edition: Lean 4.35.0, Mathlib `56a0058`, 9,852 jobs, no errors.
- `#print axioms` for all five theorems: `propext`, `Classical.choice`, `Quot.sound`.
- Each of the 16 proof steps in the reading map: declaration found and axioms checked.
- Dependency graph from the five theorems, extracted from the compiled environment by
  [`scripts/DepGraph.lean`](scripts/DepGraph.lean). It walks the types and proof terms of
  every declaration and reaches 28,266 named declarations in 802 of the 803 source files.
  The one unused file is `New.Spanning.RemainingTerms.Denominators`.

## Units out for review

`data/out-for-review.json` feeds the second progress bar: a date, how many people have
joined as reviewers and, for each unit, how many have reviewed it or agreed to. It holds no names. A maintainer refreshes it from private records with
`scripts/out_for_review.py`. A unit that is out for review has not been checked yet.

## Reviewers

The [reviewers page](https://ahmadhassant.github.io/riemann-proof-atlas/#reviewers) groups
the current issue register by the same identity as the coverage calculation. When recording
a new reviewer, run `scripts/out_for_review.py` as above: it adds their signed name, affiliation
and, where supported, country to `reviewed` in `data/reviewers.json`. It also links a reviewer's
ORCID iD if they sent it to the maintainer, and removes the link if they ask.
Omit country if unclear. An unlisted reviewer appears automatically from the public
signature with no country and a build warning. Unsigned records show the GitHub login.
The directory build uses the register’s reviewer_key without changing reviews.json.
An unmatched directory entry still fails validation. Remove the reviewer’s entry
from `agreed` when the first review is recorded. Only list volunteers there with explicit
permission to publish name, affiliation, country and area, recording consentDate as YYYY-MM-DD.
Keep correspondence and working files outside the repository. Refresh community.asOf and
the two aggregate counts alongside the joined count. Use only self-reported affiliations,
institutional email domains or the institution’s own profile pages. Report lower bounds,
merging aliases and excluding independent researchers from institution counts.

## How the review is organised

- **Proof steps.** There are 16 steps, from `riemannHypothesis` down to Theorems A, B and C. Each has a
  sketch, a Lean statement and a review task. They follow Rubinstein's outline; the summaries
  were written for the atlas and are not his.
- **Unit notes.** The unit notes were made in two ways. The earlier ones were drafted by Claude
  (Anthropic) directly from the Lean source, and many of them, but not all, were also compared with
  the source by a second AI tool, Codex (OpenAI). In the newer ones, a program with fixed rules and no
  AI writes the definitions and statements from the Lean source, Claude drafts the rest, and Codex
  compares the note with the source. The project lead, a computer scientist, looks through all the
  notes for anything unusual, in some cases only after they were sent, but does not check the
  mathematics. None of this replaces a human check: the mathematics of the notes is for the reviewers
  to check.
- **Review units.** Each file has a primary location for browsing. Several steps may depend on it.
  Reviewers check the mathematical argument and document how it uses its prerequisites.
- **Coverage.** A file meets the register's review threshold after approvals from two different
  reviewers and no recorded open gap. A reviewer is a GitHub account, or the signed name of an
  email reviewer whose review a maintainer filed on their behalf. A step must also meet the threshold for its files and Lean
  prerequisites. The completion criteria in [CONTRIBUTING.md](CONTRIBUTING.md) govern the written audit.

The first paper describes the pinned source, Atlas, pilot reviews, and audit method
and invites specialists to participate: [arXiv:2612.08225](https://arxiv.org/abs/2612.08225) (see *How to cite* below). The second is conditional on completion of the written
audit and will present the exposition and documented findings for external review. The initial
audit targets the classical Riemann hypothesis. Any claim of a completed audit for Dirichlet GRH
requires explicit coverage of its theorem statements and the additional argument to reach them.

## How to review

1. Open the atlas and pick a step or a file. Unreviewed files are grey.
2. Read it next to the pinned source.
3. Press **Review this file**. A GitHub issue form opens with the target filled in.
4. Choose *Approve*, *Report a gap* or *Resolve a gap*, and describe what you checked.

A GitHub Action reads the issue and saves it as `reviews/issue-<n>.json`. It then republishes the site and closes the issue. The Action re-reads the issue on every edit or label change, so the record always matches the issue as it is now. Maintainers remove a review by labelling its issue `rejected`. A record can also arrive by pull request, but it is only published if its reviewer, target, verdict, notes, consent and date match its source issue exactly. Every push to the default branch republishes the site.
See [CONTRIBUTING.md](CONTRIBUTING.md).

## Audit certificate

`python scripts/certificate.py` aggregates the reviews into one deterministic manifest and a SHA-256
fingerprint, so anyone can reproduce the audit's status from the same inputs. It checks three things:

1. **Pinned code.** Every unit's file is hashed from the commit object of the readable edition at
   `72fead1`, and every review is for that revision.
2. **Full coverage.** The 803 units (802 files and the statement pilot unit) are exactly the files
   whose declarations the headline theorems use, and every file imported by `Main` is accounted for.
   (One imported file, `New.Spanning.RemainingTerms.Denominators`, contributes no declaration to the
   proof and is not a unit.) A unit meets the review threshold after approvals from two distinct
   reviewers and no open gap, by the same rule as the site.
3. **Composition.** It rebuilds the proof with Lake and confirms that the headline theorems use only
   `propext`, `Classical.choice` and `Quot.sound`. `--skip-build` uses the recorded build report
   instead and says so.

Its measure is unit coverage, and the status line reads "Unit coverage: N of 803 units meet the
review threshold". Full unit coverage is not a completed audit: the handoff checks, the frozen
manuscript and its independent end-to-end reading ([CONTRIBUTING.md](CONTRIBUTING.md)) remain, and
the certificate reports them as pending until the final coverage audit is recorded on `rh`. The
certificate covers coverage and composition, not the mathematics: whether each unit is correct
rests on the reviewers' reports. The Tests
workflow and every site deploy run it without the rebuild, and the site shows its status line.

## Repository layout

| Path | Contents |
| --- | --- |
| `dist/` | The static site: `index.html`, `app.js`, `proof.js` (reading map), `units.json` (review units), `reviews.json` (register), `lean-evidence.json` |
| `dist/catch.js`, `dist/map.js` | The “Can you catch it?” game (its Lean lines are proved in `docs/games/Catch.lean`) and the map of the proof |
| `dist/rh-game.html` | “Play the Riemann Hypothesis”, the student game: one page that loads no other file, so it cannot meet an old stylesheet |
| `reviews/` | One JSON file per review |
| `data/` | Build report, dependency graph (`depgraph.jsonl.gz` raw, `declarations.json.gz` per declaration) |
| `scripts/` | `build.py` (reading map), `run_lean_checks.py` (Lean evidence), `DepGraph.lean` + `graph.py` (dependency graph and units), `reviews.py` (register), `statement.py` (the statement pilot unit, quoted from pinned Mathlib), `certificate.py` (audit certificate) |
| `.github/` | Issue form and the workflows that record reviews and publish the site |

## Reproduce

Clone `grh-lean` next to this repository and check out `72fead1`. Then, with Lean 4.35.0 on PATH:

```sh
python scripts/build.py
python scripts/run_lean_checks.py --build
(cd ../grh-lean/grh && DEPGRAPH_OUT=../../rh-review/data/depgraph.jsonl lake env lean ../../rh-review/scripts/DepGraph.lean)
python scripts/graph.py
python scripts/certificate.py
```

## How to cite

If you use the atlas or its register, please cite the paper:

> Ahmad Hassanat. *The Riemann Proof Atlas: organising a distributed human audit of a Lean 4
> development that targets Mathlib's Riemann hypothesis.* arXiv:2612.08225, 2026.
> <https://arxiv.org/abs/2612.08225>

```bibtex
@misc{hassanat2026atlas,
  author        = {Hassanat, Ahmad},
  title         = {The {Riemann} Proof Atlas: organising a distributed human audit of a {Lean} 4 development that targets {Mathlib}'s {Riemann} hypothesis},
  year          = {2026},
  eprint        = {2612.08225},
  archivePrefix = {arXiv},
  primaryClass  = {cs.AI},
  url           = {https://arxiv.org/abs/2612.08225}
}
```

The paper describes the method and the pilot. Lean kernel-checked. The Atlas's structured human audit is pending.

## Credits and licences

The proof is Levent Alpöge's, with Claude. The readable edition is by Luke Sernau and colleagues
at Anthropic, with Claude, who wrote its Lean text; it is © Anthropic, PBC, under Apache 2.0. This repository links to that edition and does not copy it. The atlas code is under
the MIT licence (see `LICENSE`). Reviews are published under CC BY 4.0, with the reviewer's name.
