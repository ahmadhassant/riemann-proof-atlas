# Riemann Proof Atlas

An open project to audit and explain the Lean 4 proof of the Riemann hypothesis
(Levent Alpöge with Claude; readable edition by Luke Sernau and collaborators,
[lsernau/grh-lean](https://github.com/lsernau/grh-lean) at commit `72fead1`).

The proof compiles, and its five headline theorems use only Lean's three standard axioms
(`propext`, `Classical.choice`, `Quot.sound`). At about 300,000 lines it is too long for one
person to review alone. The atlas indexes **802 review units, one per source file**, each under
1,500 lines. The review aims to produce a continuous mathematical exposition with an evidence trail
from each argument to the pinned Lean source. The public register tracks review progress.

## What was checked by machine

See [`data/build-report.json`](data/build-report.json).

- Build of the pinned readable edition: Lean 4.35.0, Mathlib `56a0058`, 9,852 jobs, no errors.
- `#print axioms` for all five theorems: `propext`, `Classical.choice`, `Quot.sound`.
- Each of the 16 proof steps in the reading map: declaration found and axioms checked.
- Dependency graph from the five theorems, extracted from the compiled environment by
  [`scripts/DepGraph.lean`](scripts/DepGraph.lean). It walks the types and proof terms of
  every declaration and reaches 28,266 named declarations in 802 of the 803 source files.
  The one unused file is `New.Spanning.RemainingTerms.Denominators`.

## How the review is organised

- **Proof steps.** There are 16 steps, from `riemannHypothesis` down to Theorems A, B and C. Each has a
  sketch, a Lean statement and a review task. They come from Rubinstein's outline.
- **Review units.** Each file has a primary location for browsing. Several steps may depend on it.
  Reviewers check the mathematical argument and document how it uses its prerequisites.
- **Coverage.** A file meets the register's review threshold after approvals from two GitHub
  accounts and no recorded open gap. A step must also meet the threshold for its files and Lean
  prerequisites. The completion criteria in [CONTRIBUTING.md](CONTRIBUTING.md) govern the written audit.

The first planned paper will describe the pinned source, Atlas, pilot reviews, and audit method
and invite specialists to participate. The second is conditional on completion of the written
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

## Repository layout

| Path | Contents |
| --- | --- |
| `dist/` | The static site: `index.html`, `app.js`, `proof.js` (reading map), `units.json` (review units), `reviews.json` (register), `lean-evidence.json` |
| `reviews/` | One JSON file per review |
| `data/` | Build report, dependency graph (`depgraph.jsonl.gz` raw, `declarations.json.gz` per declaration) |
| `scripts/` | `build.py` (reading map), `run_lean_checks.py` (Lean evidence), `DepGraph.lean` + `graph.py` (dependency graph and units), `reviews.py` (register) |
| `.github/` | Issue form and the workflows that record reviews and publish the site |

## Reproduce

Clone `grh-lean` next to this repository and check out `72fead1`. Then, with Lean 4.35.0 on PATH:

```sh
python scripts/build.py
python scripts/run_lean_checks.py --build
(cd ../grh-lean/grh && DEPGRAPH_OUT=../../rh-review/data/depgraph.jsonl lake env lean ../../rh-review/scripts/DepGraph.lean)
python scripts/graph.py
```

## Credits and licences

The proof is by Levent Alpöge with Claude. The readable edition is © Anthropic, PBC, under
Apache 2.0. This repository links to that edition and does not copy it. The atlas code is under
the MIT licence (see `LICENSE`). Reviews are published under CC BY 4.0, with the reviewer's name.
