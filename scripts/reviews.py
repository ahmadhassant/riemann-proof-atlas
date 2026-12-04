"""Review register: record a review from a GitHub issue form, validate the register, compute
coverage, and publish both as dist/reviews.json for the site.

  python scripts/reviews.py sync               # GitHub Action: make reviews/issue-<n>.json match issue n
  python scripts/reviews.py collect [--verify] # validate reviews/*.json, write dist/reviews.json

Every review comes from a GitHub issue and is stored as reviews/issue-<n>.json, so concurrent
reviews never touch the same file. `--verify` asks the GitHub API (through `gh`) that issue n
exists, carries the `review` label, is not `rejected`, and that its author and form content are
exactly what the record says;
the published register is always built with it. Coverage is computed here, not in the browser,
so the rules below are the only place where "verified" is decided:

* a review unit (file) or proof step is verified after REQUIRED_APPROVALS approvals by
  different reviewers and no open gap on it;
* a gap is open until a resolution names it and has the same target;
* a proof step is verified when it is, every file its Lean declaration reaches in the compiled
  dependency graph is, and every sub-step joined to it by a Lean dependency path is.
  Reading-map links without such a path are exposition links and do not count;
* the final audit is accepted only on `rh`, and only once `rh` is verified without it.
"""
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
REVISION = '72fead102f663d5c7a407964a13dc0cf9d977207'
REQUIRED_APPROVALS = 2
LICENSE = 'CC-BY-4.0'
KINDS = {
    'Approve: I checked the claims listed in my notes and found no error': 'approve',
    'Report a gap or error': 'gap',
    'Resolve a reported gap': 'resolution',
    'Approve the map entry (round 1, proof steps only)': 'map',
    'Final coverage audit (round 3, root only)': 'audit',
}
TEST_KIND = 'Test only (nothing is recorded)'   # trying the form: never enters the register
FIELDS = {'target': 'What you reviewed', 'kind': 'Review type', 'resolves': 'Gap being resolved',
          'notes': 'Notes and evidence', 'signature': 'Name and affiliation', 'license': 'License'}
STATEMENT = 'statement'   # pilot unit: does Mathlib's RiemannHypothesis say classical RH? (signed note)


def load_atlas(root=ROOT):
    proof = json.loads((root / 'dist' / 'proof.js').read_text(encoding='utf-8').split(' = ', 1)[1].strip().removesuffix(';'))
    units = json.loads((root / 'dist' / 'units.json').read_text(encoding='utf-8'))
    return proof, units


class Register:
    def __init__(self, proof, units):
        self.proof = {n['id']: n for n in proof}
        self.steps = units['steps']
        self.units = [u['id'] for u in units['units']]
        self.shared = [u['id'] for u in units['units'] if u['primaryStep'] == 'shared']
        self.targets = set(self.proof) | set(self.units) | {STATEMENT}

    # -- single-record checks ------------------------------------------------------------
    def check(self, r):
        errors = []
        if not re.fullmatch(r'issue-\d+', str(r.get('id'))) or r.get('issue') != int(str(r['id'])[6:] or 0):
            errors.append('every review must come from a GitHub issue: id must be issue-<n> and match `issue`')
        if r.get('revision') != REVISION:
            errors.append('review is for another proof revision')
        if r.get('target') not in self.targets:
            errors.append(f"unknown target {r.get('target')!r}: use a step id such as `rh` or a file such as `New.Main`")
        kind = r.get('kind')
        if kind not in set(KINDS.values()):
            errors.append('unknown review type')
        if kind == 'map' and self.proof.get(r.get('target'), {}).get('round') != 1:
            errors.append('map approvals are for round-1 proof steps only')
        if kind == 'audit' and r.get('target') != 'rh':
            errors.append('the final audit is recorded on `rh` only')
        if kind == 'resolution' and not re.fullmatch(r'issue-\d+', str(r.get('resolves') or '')):
            errors.append('a resolution must name the gap it resolves, as an issue number')
        if kind != 'resolution' and r.get('resolves'):
            errors.append('only a resolution may name a gap')
        if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})', str(r.get('reviewer') or '')):
            errors.append('reviewer must be a GitHub login')
        if not str(r.get('notes') or '').strip() or len(r['notes']) > 20000:
            errors.append('notes are required (at most 20,000 characters)')
        if r.get('license') != LICENSE:
            errors.append('the reviewer must agree to publication under CC BY 4.0')
        if r.get('target') == STATEMENT and kind in ('approve', 'gap', 'resolution') and not str(r.get('signature') or '').strip():
            errors.append('a review of the statement is a signed note: give your name and affiliation')
        return errors

    # -- coverage ------------------------------------------------------------------------
    def coverage(self, records):
        by_id = {r['id']: r for r in records}
        resolved = {r['resolves'] for r in records if r['kind'] == 'resolution'
                    and by_id.get(r['resolves'], {}).get('kind') == 'gap'
                    and by_id[r['resolves']]['target'] == r['target']}
        open_gaps = [r['id'] for r in records if r['kind'] == 'gap' and r['id'] not in resolved]
        gap_targets = {by_id[g]['target'] for g in open_gaps}
        approvers = defaultdict(set)
        for r in records:
            if r['kind'] == 'approve':
                approvers[r['target']].add(r['reviewer'].lower())
        touched = {r['target'] for r in records}

        def own(t):
            if t in gap_targets:
                return 'gap'
            if len(approvers[t]) >= REQUIRED_APPROVALS:
                return 'covered'
            return 'partial' if t in touched else 'waiting'

        def combine(values):
            values = list(values)
            if 'gap' in values:
                return 'gap'
            if all(v == 'covered' for v in values):
                return 'covered'
            return 'partial' if any(v != 'waiting' for v in values) else 'waiting'

        unit_status = {u: own(u) for u in self.units}
        step_status = {}

        def visit(k):
            if k not in step_status:
                lean_children = [c for c, ok in self.steps[k]['deps'].items() if ok]
                # The root also needs the statement-correspondence unit: RH is only reached if
                # the formal statement says RH.
                extra = [own(STATEMENT)] if k == 'rh' else []
                step_status[k] = combine([own(k), *extra, *(unit_status[f] for f in self.steps[k]['files']),
                                          *(visit(c) for c in lean_children)])
            return step_status[k]

        for k in self.proof:
            visit(k)
        return dict(units=unit_status, steps=step_status, statement=own(STATEMENT),
                    library=combine(unit_status[u] for u in self.shared),
                    openGaps=open_gaps, approvals={t: len(a) for t, a in approvers.items()})

    # -- whole register ------------------------------------------------------------------
    def validate(self, records):
        """Return (accepted records, {id: errors}). Records are checked in creation order."""
        accepted, rejected = [], {}
        records = sorted(records, key=lambda r: (str(r.get('created')), str(r.get('id'))))
        for r in records:
            errors = self.check(r)
            if not errors and r['kind'] == 'resolution':
                gap = next((g for g in accepted if g['id'] == r['resolves']), None)
                if gap is None or gap['kind'] != 'gap':
                    errors.append(f"{r['resolves']} is not a recorded gap")
                elif gap['target'] != r['target']:
                    errors.append(f"{r['resolves']} is a gap on {gap['target']}, not on {r['target']}")
            if not errors and r['kind'] == 'audit' and self.coverage(accepted)['steps']['rh'] != 'covered':
                errors.append('the final audit is premature: the proof is not yet fully verified')
            if errors:
                rejected[r.get('id', '?')] = errors
            else:
                accepted.append(r)
        return accepted, rejected


SOURCE_FIELDS = ('reviewer', 'target', 'kind', 'resolves', 'notes', 'signature', 'license', 'created')


def accepted_issue(issue):
    return issue is not None and 'review' in issue['labels'] and 'rejected' not in issue['labels']


def verify_sources(records, fetch):
    """Check every record against its source issue, content included.

    fetch(n) -> {'user', 'labels', 'body', 'created'} for issue n, or None if there is no such
    issue. A record is kept only if the issue is an accepted review issue and re-reading the
    issue form gives exactly the recorded reviewer, target, verdict, gap, notes, consent and
    date. A record merged by pull request therefore cannot say anything its issue does not.
    """
    problems = {}
    for r in records:
        issue = fetch(r['issue'])
        if issue is None:
            problems[r['id']] = ['source issue not found']
            continue
        if not accepted_issue(issue):
            problems[r['id']] = [f"issue #{r['issue']} is not an accepted review issue"]
            continue
        expected = record_from_issue(r['issue'], issue['body'], issue['user'], issue['created'])
        same = lambda f: (str(expected[f]).lower() == str(r.get(f)).lower() if f == 'reviewer'  # logins ignore case
                          else expected[f] == r.get(f))
        differs = [f for f in SOURCE_FIELDS if not same(f)]
        if differs:
            problems[r['id']] = [f"does not match issue #{r['issue']}: " + ', '.join(differs)]
    return problems


verify_identities = verify_sources  # earlier name


def github_fetch(repo):
    def fetch(number):
        result = subprocess.run(['gh', 'api', f'repos/{repo}/issues/{number}'], capture_output=True, text=True,
                                encoding='utf-8')
        if result.returncode != 0:
            if 'Not Found' in result.stdout + result.stderr:
                return None
            raise RuntimeError(f'GitHub API failed for issue {number}: {result.stderr.strip()}')
        data = json.loads(result.stdout)
        if 'pull_request' in data:
            return None
        return dict(user=data['user']['login'], labels=[l['name'] for l in data['labels']],
                    body=data.get('body') or '', created=data['created_at'], state=data['state'])
    return fetch


def sync(number, fetch, root=ROOT):
    """Make reviews/issue-<number>.json match the issue as it is now.

    Every workflow run reads the issue afresh instead of trusting its triggering event, so
    overlapping runs for one issue (an edit and a rejection, say) all converge on the issue's
    current state, whichever finishes last. Returns (action, errors) where action is
    'recorded', 'removed', 'unchanged', 'invalid' or 'test'.
    """
    path = root / 'reviews' / f'issue-{number}.json'
    existed = path.exists()
    issue = fetch(number)
    if not accepted_issue(issue):
        path.unlink(missing_ok=True)
        return ('removed' if existed else 'unchanged'), []
    if parse_form(issue['body'])['kind'] == TEST_KIND:
        path.unlink(missing_ok=True)
        return 'test', []
    item = record_from_issue(number, issue['body'], issue['user'], issue['created'])
    register = Register(*load_atlas(root))
    errors = register.check(item)
    if not errors:
        others = [r for r in read_records(root / 'reviews') if r.get('id') != item['id']]
        errors = register.validate(others + [item])[1].get(item['id'], [])
    if errors:
        path.unlink(missing_ok=True)
        return 'invalid', errors
    text = json.dumps(item, ensure_ascii=False, indent=2) + '\n'
    if existed and path.read_text(encoding='utf-8') == text:
        return 'unchanged', []
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return 'recorded', []


def parse_form(body):
    """GitHub issue forms render as '### <label>\\n\\n<value>' sections."""
    sections = dict(re.findall(r'^### (.+?)\s*\n(.*?)(?=^### |\Z)', body or '', re.M | re.S))
    clean = lambda text: '' if text.strip() == '_No response_' else text.strip()
    return {key: clean(sections.get(label) or '') for key, label in FIELDS.items()}


def record_from_issue(number, body, user, created):
    form = parse_form(body)
    resolves = form['resolves'].lstrip('#').strip()
    return dict(id=f'issue-{number}', revision=REVISION, target=form['target'].strip('` '),
                kind=KINDS.get(form['kind'], form['kind']),
                resolves=f'issue-{resolves}' if resolves.isdigit() else (resolves or None),
                reviewer=user, notes=form['notes'], signature=form['signature'] or None, issue=number,
                license=LICENSE if re.search(r'^- \[[xX]\]', form['license'], re.M) else None,
                created=created or datetime.now(timezone.utc).isoformat())


def read_records(directory):
    return [json.loads(p.read_text(encoding='utf-8')) for p in sorted(Path(directory).glob('issue-*.json'))]


def collect(root=ROOT, fetch=None, out=None):
    register = Register(*load_atlas(root))
    problems, records = {}, []
    for path in sorted((root / 'reviews').glob('*.json')):
        r = json.loads(path.read_text(encoding='utf-8'))
        if not re.fullmatch(r'issue-\d+', path.stem) or r.get('id') != path.stem:
            problems[path.name] = ['review files must be named issue-<n>.json after their record id']
        else:
            records.append(r)
    if fetch:
        problems.update(verify_sources([r for r in records if re.fullmatch(r'issue-\d+', str(r.get('id')))
                                           and isinstance(r.get('issue'), int)], fetch))
    accepted, rejected = register.validate([r for r in records if r.get('id') not in problems])
    problems.update(rejected)
    report = dict(revision=REVISION, requiredApprovals=REQUIRED_APPROVALS, identitiesVerified=bool(fetch),
                  records=accepted, rejected=problems, coverage=register.coverage(accepted))
    (out or root / 'dist' / 'reviews.json').write_text(json.dumps(report, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    for key, errors in problems.items():
        print(f'{key}: ' + '; '.join(errors))
    print(f'{len(accepted)} reviews accepted, {len(problems)} rejected')
    return report


def main(argv):
    command = argv[1] if len(argv) > 1 else 'collect'
    if command == 'sync':
        repo = os.environ['GITHUB_REPOSITORY']
        action, errors = sync(int(os.environ['ISSUE_NUMBER']), github_fetch(repo))
        with Path(os.environ.get('GITHUB_OUTPUT', os.devnull)).open('a', encoding='utf-8') as f:
            f.write(f'action={action}\n')
            if errors:
                f.write('errors<<EOF\n' + '\n'.join('- ' + e for e in errors) + '\nEOF\n')
        print(action, *errors, sep='\n')
        return 0
    verify = '--verify' in argv
    repo = os.environ.get('GITHUB_REPOSITORY')
    if verify and not repo:
        print('--verify needs GITHUB_REPOSITORY')
        return 2
    report = collect(fetch=github_fetch(repo) if verify else None)
    return 1 if '--strict' in argv and report['rejected'] else 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
