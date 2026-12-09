"""Audit certificate: a reproducible confirmation of what the Atlas's human audit covers.

  python scripts/certificate.py                 # full run: hash, coverage, rebuild with Lake, axioms
  python scripts/certificate.py --skip-build    # use the recorded build report instead of rebuilding
  python scripts/certificate.py --verify        # also check every review against its GitHub issue (needs gh)

It aggregates the human reviews in reviews/*.json into one deterministic manifest and a SHA-256
fingerprint of that manifest. Anyone with the same inputs gets the same fingerprint. It checks:

1. Pinned code. Every unit's file is read from the commit object of the pinned readable edition
   (lsernau/grh-lean @ REVISION), each blob's Git id is recomputed from its bytes, and its SHA-256
   is recorded. Every review is for that revision. Line endings of a Windows checkout do not matter.
2. Full coverage. The review units are exactly the files whose declarations the five headline
   theorems use (compiled dependency graph), plus the statement pilot unit. Every file in the import
   closure of Main is either a unit or listed as imported with no declaration used. A unit meets
   the review threshold after approvals from REQUIRED_APPROVALS distinct reviewers (reviews.reviewer_key: the
   signed name for a review filed on someone's behalf, else the GitHub login) and no open gap.
   The rule is reviews.Register.coverage, the same code that drives the site.
3. Composition. `lake build` of the pinned checkout, then `#print axioms` on the headline theorems:
   only propext, Classical.choice and Quot.sound are allowed. --skip-build uses the axioms recorded
   in data/build-report.json and says so.

Its measure is unit coverage: how many units meet the review threshold. Full unit coverage is not
a completed audit. CONTRIBUTING.md ("How the mathematical audit will finish") also requires the
mathematical handoffs to be checked and the frozen manuscript to be read end to end. The
certificate reports that final review as pending until a final coverage audit (kind `audit`, on
`rh`, round 3) is recorded, and only then says the audit is complete.

It certifies coverage and composition, not the mathematics: whether each unit is correct rests on
the reviewers' reports. Exit code 0 when every integrity check passes (whatever the coverage), 1 if
one fails, and with --require-full-coverage also 1 while some unit is below the threshold.
"""
from hashlib import sha1, sha256
from pathlib import Path
import argparse
import gzip
import json
import os
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import reviews  # noqa: E402

REVISION = reviews.REVISION
EDITION = 'https://github.com/lsernau/grh-lean'
SRC = 'grh/src'
ROOTS = ['riemannHypothesis', 'riemannZeta_eq_zero_re', 'LFunction_ne_zero_of_half_lt_re',
         'LFunction_eq_zero_re', 'LFunction_eq_zero_re_of_isPrimitive']
ALLOWED_AXIOMS = ['Classical.choice', 'Quot.sound', 'propext']
FORMAT = 'riemann-proof-atlas/audit-certificate/2'
PENDING = "Lean kernel-checked. The Atlas's structured human audit is pending."
FULL_COVERAGE = ("Lean kernel-checked. Every unit has approvals from two distinct reviewers and no open gap. "
                 "The Atlas's structured human audit is pending: the handoff checks and the end-to-end "
                 "reading of the frozen manuscript are still to be recorded.")
COMPLETE = ("Lean kernel-checked. The Atlas's structured human audit is complete: every unit has approvals "
            "from two distinct reviewers and no open gap, and the final coverage audit is recorded (issue #{issue}).")
FINAL_REVIEW = ['every mathematical handoff checked (CONTRIBUTING.md, step 3)',
                'gaps reconciled and the manuscript frozen with the review evidence (step 5)',
                'independent end-to-end reading of the frozen manuscript (step 6)',
                'final coverage audit recorded on rh (round 3)']
SCOPE = ('This certificate confirms coverage and composition: which pinned code was reviewed, by whom, '
         'and that the reviewed units together make up the whole proof. It does not check the '
         "mathematics itself; that rests on the reviewers' reports.")


class Failure(Exception):
    pass


def default_lake():
    bundled = ROOT.parent / 'lean-tools' / 'lean-4.35.0-windows' / 'bin' / 'lake.exe'
    return str(bundled) if bundled.exists() else 'lake'


def git(repo, *args, data=None):
    result = subprocess.run(['git', '-c', f'safe.directory={Path(repo).as_posix()}', *args], cwd=repo,
                            input=data, capture_output=True)
    if result.returncode != 0:
        raise Failure(f"git {' '.join(args)} failed: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def lf_digest(path):
    return sha256(Path(path).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


# -- 1. Pinned code ----------------------------------------------------------------------------
def pinned_files(source):
    """{module: (path, git blob id, sha256, bytes)} for every .lean file under grh/src at REVISION,
    read from the commit object, with each blob id recomputed from the bytes."""
    if git(source, 'cat-file', '-t', REVISION).strip() != b'commit':
        raise Failure(f'{source} does not contain the pinned commit {REVISION}')
    listing = git(source, 'ls-tree', '-r', '-z', REVISION, '--', SRC).split(b'\0')
    entries = []
    for line in filter(None, listing):
        meta, path = line.split(b'\t', 1)
        _, kind, blob = meta.split()
        path = path.decode('utf-8')
        if kind == b'blob' and path.endswith('.lean'):
            entries.append((path, blob.decode()))
    batch = git(source, 'cat-file', '--batch', data=''.join(f'{b}\n' for _, b in entries).encode())
    files, pos = {}, 0
    for path, blob in entries:
        end = batch.index(b'\n', pos)
        header = batch[pos:end].split()
        size = int(header[2])
        content = batch[end + 1:end + 1 + size]
        pos = end + 2 + size
        if header[0].decode() != blob or sha1(b'blob %d\0' % size + content).hexdigest() != blob:
            raise Failure(f'{path}: content does not match its Git object id')
        module = '.'.join(Path(path[len(SRC) + 1:]).with_suffix('').parts)
        files[module] = (path, blob, sha256(content).hexdigest(), content)
    return files


def pinned_text(source, path):
    return git(source, 'show', f'{REVISION}:{path}').decode('utf-8')


# -- 2. Coverage -------------------------------------------------------------------------------
def import_closure(files, start='Main'):
    imports = {m: re.findall(rb'^\s*(?:public\s+)?import\s+([\w.]+)', f[3], re.M) for m, f in files.items()}
    seen, stack = set(), [start]
    while stack:
        m = stack.pop()
        if m in seen:
            continue
        seen.add(m)
        stack.extend(i.decode() for i in imports[m] if i.decode() in files)
    return seen


def declaration_closure(graph_path):
    """Project modules holding a declaration that a headline theorem uses, from the compiled graph."""
    opener = gzip.open if str(graph_path).endswith('.gz') else open
    with opener(graph_path, 'rt', encoding='utf-8') as f:
        nodes = {n['n']: n for n in map(json.loads, f)}
    seen, stack = set(), list(ROOTS)
    while stack:
        x = stack.pop()
        if x in seen or x not in nodes:
            continue
        seen.add(x)
        stack.extend(nodes[x].get('refs', ()))
    missing = [r for r in ROOTS if r not in nodes]
    if missing:
        raise Failure('dependency graph lacks the headline theorems ' + ', '.join(missing))
    return {nodes[x]['m'] for x in seen if not nodes[x].get('ext')}


def display(r):
    if r.get('onBehalfOf'):
        return str(r['onBehalfOf']).split(',', 1)[0].strip()
    return '@' + str(r['reviewer'])


# -- 3. Composition ----------------------------------------------------------------------------
def rebuild_axioms(source, lake):
    project = Path(source) / 'grh'
    if git(source, 'rev-parse', 'HEAD').decode().strip() != REVISION:
        raise Failure('to rebuild, the proof checkout must be at the pinned commit')
    if git(source, 'status', '--porcelain', '--untracked-files=no').strip():
        raise Failure('to rebuild, the proof checkout must have no modified tracked files')
    print('Rebuilding with Lake (already-built files are only re-checked) ...', flush=True)
    subprocess.run([lake, 'build'], cwd=project, check=True)
    # The probe goes to Lean on stdin, so no temporary file is needed (a locked-down Windows %TEMP%
    # made the earlier temporary-file probe fail). Importing Main takes several minutes.
    probe_source = 'import Main\n\n' + ''.join(f'#print axioms {r}\n' for r in ROOTS)
    print('Probing axioms (loading Main takes a few minutes) ...', flush=True)
    result = subprocess.run([lake, 'env', 'lean', '--stdin'], cwd=project, input=probe_source,
                            capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode != 0:
        raise Failure('axiom probe failed:\n' + result.stdout + result.stderr)
    axioms = {}
    for r in ROOTS:
        m = re.search(re.escape(r) + r"' depends on axioms: \[([^\]]*)\]", result.stdout, re.S)
        if m is None and f"'{r}' does not depend on any axioms" not in result.stdout:
            raise Failure(f'no axiom report for {r}')
        axioms[r] = sorted(a.strip() for a in m[1].split(',') if a.strip()) if m else []
    return axioms


def recorded_axioms():
    report = json.loads((ROOT / 'data' / 'build-report.json').read_text(encoding='utf-8'))
    if report.get('revision') != REVISION:
        raise Failure('data/build-report.json is for another revision')
    names = {'riemannHypothesis': 'riemannHypothesis'} | {r: r for r in ROOTS}
    return {r: sorted(report['axioms'][names[r]]) for r in ROOTS}


# -- Certificate -------------------------------------------------------------------------------
def build(source, graph, skip_build=True, lake='lake', fetch=None):
    files = pinned_files(source)
    proof, units_doc = reviews.load_atlas()
    register = reviews.Register(proof, units_doc)
    unit_ids = list(register.units)

    # 1. Pinned code
    for u in units_doc['units']:
        if u['id'] not in files:
            raise Failure(f"unit {u['id']} is not a file of the pinned edition")
        if REVISION not in u.get('source', REVISION):
            raise Failure(f"unit {u['id']} links to another revision")
    toolchain = pinned_text(source, 'grh/lean-toolchain').strip()
    manifest = json.loads(pinned_text(source, 'grh/lake-manifest.json'))
    mathlib = next(p['rev'] for p in manifest['packages'] if p['name'] == 'mathlib')

    # 2. Coverage: the units are the whole proof
    closure = import_closure(files)
    used = declaration_closure(graph)
    if used != set(unit_ids):
        raise Failure('units differ from the files the proof uses: missing '
                      f'{sorted(used - set(unit_ids))}, extra {sorted(set(unit_ids) - used)}')
    if not used <= closure:
        raise Failure(f'files used but not imported by Main: {sorted(used - closure)}')
    if closure != set(files):
        raise Failure(f'files of the edition outside the import closure of Main: {sorted(set(files) - closure)}')
    unused = sorted(closure - used)
    if unused != sorted(units_doc['summary'].get('unusedFiles', [])):
        raise Failure('units.json lists different unused files from the ones found here')

    # Reviews
    records = reviews.read_records(ROOT / 'reviews')
    problems = {}
    if fetch:
        problems.update(reviews.verify_sources(records, fetch))
    accepted, rejected = register.validate([r for r in records if r['id'] not in problems])
    problems.update(rejected)
    cov = register.coverage(accepted)
    status = dict(cov['units'], **{reviews.STATEMENT: cov['statement']})
    by_target = {}
    for r in accepted:
        by_target.setdefault(r['target'], []).append(r)
    open_gaps = set(cov['openGaps'])

    def entry(unit, file=None):
        rs = by_target.get(unit, [])
        approvals = [r for r in rs if r['kind'] == 'approve']
        reviewers = {}
        for r in approvals:
            reviewers.setdefault(reviews.reviewer_key(r), display(r))
        e = dict(unit=unit, atThreshold=status[unit] == 'covered',
                 reviewers=sorted(reviewers.values(), key=str.casefold),
                 approvalIssues=sorted(r['issue'] for r in approvals),
                 openGapIssues=sorted(r['issue'] for r in rs if r['id'] in open_gaps))
        if file:
            e.update(file=file[0], gitBlob=file[1], sha256=file[2])
        return e

    entries = [entry(u, files[u]) for u in sorted(unit_ids)]
    statement = entry(reviews.STATEMENT)
    statement.update(file='dist/statement.json', sha256=lf_digest(ROOT / 'dist' / 'statement.json'))
    entries.append(statement)

    # 3. Composition
    if skip_build:
        axioms, method = recorded_axioms(), 'recorded build report (data/build-report.json), not re-run'
    else:
        axioms, method = rebuild_axioms(source, lake), f'rebuilt with Lake and probed with #print axioms'
    bad = {r: a for r, a in axioms.items() if not set(a) <= set(ALLOWED_AXIOMS)}
    if bad:
        raise Failure(f'non-standard axioms: {bad}')

    certified = dict(
        format=FORMAT,
        edition=dict(repository=EDITION, revision=REVISION, directory=SRC, lean=toolchain, mathlib=mathlib),
        rule=dict(requiredApprovals=reviews.REQUIRED_APPROVALS,
                  reviewer='signed name for a review filed on behalf of an email reviewer, else the GitHub login',
                  openGaps='a unit with an open gap is below the threshold'),
        composition=dict(theorems=ROOTS, axioms=axioms, allowedAxioms=ALLOWED_AXIOMS,
                         importClosureOfMain=len(closure), filesUsedByTheorems=len(used),
                         importedButUnused=unused,
                         dependencyGraphSha256=lf_digest_gz(graph)),
        units=entries)
    fingerprint = sha256(canonical(certified)).hexdigest()
    covered = sum(e['atThreshold'] for e in entries)
    total = len(entries)
    full = covered == total
    final = [r for r in accepted if r['kind'] == 'audit']   # validate() admits one only once rh is covered
    complete = full and bool(final)
    if complete:
        statement = COMPLETE.format(issue=final[-1]['issue'])
    else:
        statement = FULL_COVERAGE if full else PENDING
    return dict(
        status=f'Unit coverage: {covered} of {total} units meet the review threshold',
        unitsAtThreshold=covered, unitsTotal=total, fullUnitCoverage=full,
        finalReview=dict(status='recorded' if complete else 'pending',
                         auditIssues=sorted(r['issue'] for r in final),
                         requires=FINAL_REVIEW),
        auditComplete=complete,
        statement=statement,
        scope=SCOPE,
        fingerprint=fingerprint,
        checks=dict(pinnedCode='passed', coverage='passed', composition='passed',
                    compositionMethod=method, reviewerIdentitiesCheckedOnGitHub=bool(fetch),
                    rejectedReviews={k: problems[k] for k in sorted(problems)}),
        certified=certified)


def lf_digest_gz(path):
    """Digest of the dependency graph's text, the same for the .gz and the unpacked file."""
    opener = gzip.open if str(path).endswith('.gz') else open
    with opener(path, 'rb') as f:
        return sha256(f.read().replace(b'\r\n', b'\n')).hexdigest()


def summary(cert):
    c = cert['certified']
    lines = [
        'Riemann Proof Atlas: audit certificate',
        f"  Edition      {c['edition']['repository']} @ {c['edition']['revision'][:7]} ({c['edition']['lean']}, Mathlib {c['edition']['mathlib'][:7]})",
        f"  Pinned code  {cert['checks']['pinnedCode']}: {len(c['units']) - 1} files hashed from the commit object",
        f"  Coverage     {cert['checks']['coverage']}: units = files the headline theorems use "
        f"({c['composition']['filesUsedByTheorems']}) + statement unit; import closure of Main = {c['composition']['importClosureOfMain']} files"
        + (f"; imported but unused: {', '.join(c['composition']['importedButUnused'])}" if c['composition']['importedButUnused'] else ''),
        f"  Composition  {cert['checks']['composition']}: axioms {', '.join(c['composition']['allowedAxioms'])} only ({cert['checks']['compositionMethod']})",
        f"  Identities   {'checked against GitHub issues' if cert['checks']['reviewerIdentitiesCheckedOnGitHub'] else 'not checked against GitHub (run with --verify)'}",
    ]
    if cert['checks']['rejectedReviews']:
        lines.append(f"  Not counted  {', '.join(cert['checks']['rejectedReviews'])}")
    lines += ['', '  Units with approvals:']
    for e in c['units']:
        if e['approvalIssues'] or e['openGapIssues']:
            gaps = f", open gaps {e['openGapIssues']}" if e['openGapIssues'] else ''
            lines.append(f"    {e['unit']}: {len(e['reviewers'])} of {c['rule']['requiredApprovals']} "
                         f"({', '.join(e['reviewers'])}; issues {', '.join('#%d' % i for i in e['approvalIssues'])}{gaps})")
    lines += ['', f"  {cert['status']}",
              f"  Final review {cert['finalReview']['status']}: " + '; '.join(cert['finalReview']['requires']),
              f"  {cert['statement']}", f"  {cert['scope']}",
              f"  Fingerprint  sha256:{cert['fingerprint']}"]
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--source', default=os.environ.get('ATLAS_PROOF_SOURCE', str(ROOT.parent / 'grh-lean')),
                        help='Git clone of lsernau/grh-lean containing the pinned commit')
    parser.add_argument('--graph', default=None, help='compiled dependency graph (default data/depgraph.jsonl.gz)')
    parser.add_argument('--skip-build', action='store_true', help='do not rebuild; use the recorded axioms')
    parser.add_argument('--lake', default=default_lake())
    parser.add_argument('--verify', action='store_true', help='check each review against its GitHub issue (gh, GITHUB_REPOSITORY)')
    parser.add_argument('--out', default=str(ROOT / 'dist' / 'certificate.json'))
    parser.add_argument('--require-full-coverage', action='store_true', help='exit 1 while some unit is below the threshold')
    args = parser.parse_args(argv)
    graph = Path(args.graph) if args.graph else ROOT / 'data' / 'depgraph.jsonl.gz'
    fetch = None
    if args.verify:
        if not os.environ.get('GITHUB_REPOSITORY'):
            parser.error('--verify needs GITHUB_REPOSITORY')
        fetch = reviews.github_fetch(os.environ['GITHUB_REPOSITORY'])
    try:
        cert = build(args.source, graph, skip_build=args.skip_build, lake=args.lake, fetch=fetch)
    except (Failure, subprocess.CalledProcessError) as e:
        print(f'CERTIFICATE NOT ISSUED: {e}', file=sys.stderr)
        return 1
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(cert, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(summary(cert))
    print(f'  Written to   {out}')
    return 1 if args.require_full_coverage and not cert['fullUnitCoverage'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
