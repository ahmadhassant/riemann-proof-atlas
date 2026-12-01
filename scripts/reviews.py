"""Review register: record a review from a GitHub issue form, validate all records, and
publish them as one file for the site.

  python scripts/reviews.py record   # from the GitHub Action: reads ISSUE_* environment variables
  python scripts/reviews.py collect  # validates reviews/*.json and writes dist/reviews.json
  python scripts/reviews.py remove N # drops the record made from issue N (a rejected review)

Each review is one file, reviews/issue-<number>.json, so contributions never conflict.
Reviews may also be added by pull request; `collect` then validates them in CI.
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
REVIEWS = ROOT / 'reviews'
REVISION = '72fead102f663d5c7a407964a13dc0cf9d977207'
REQUIRED_APPROVALS = 2          # independent reviewers needed before a unit counts as verified
KINDS = {
    'Approve: I checked it and it is correct': 'approve',
    'Report a gap or error': 'gap',
    'Resolve a reported gap': 'resolution',
    'Approve the map entry (round 1, proof steps only)': 'map',
    'Final coverage audit (round 3, root only)': 'audit',
}
FIELDS = {'target': 'What you reviewed', 'kind': 'Review type', 'resolves': 'Gap being resolved',
          'notes': 'Notes and evidence', 'license': 'License'}


def targets():
    proof = json.loads((ROOT / 'dist' / 'proof.js').read_text(encoding='utf-8').split(' = ', 1)[1].strip().removesuffix(';'))
    units = json.loads((ROOT / 'dist' / 'units.json').read_text(encoding='utf-8'))['units']
    return {n['id'] for n in proof} | {u['id'] for u in units} | {'library'}


def validate(record, known):
    errors = []
    if record.get('target') not in known:
        errors.append(f"unknown target {record.get('target')!r}: use a step id such as `rh` or a file such as `New.Main`")
    if record.get('kind') not in set(KINDS.values()):
        errors.append('unknown review type')
    if record.get('kind') == 'resolution' and not re.fullmatch(r'issue-\d+', record.get('resolves') or ''):
        errors.append('a resolution must name the gap it resolves, as issue-<number>')
    if record.get('kind') == 'audit' and record.get('target') != 'rh':
        errors.append('the final audit is recorded on `rh` only')
    if not (record.get('reviewer') or '').strip():
        errors.append('missing reviewer')
    if not (record.get('notes') or '').strip() or len(record['notes']) > 20000:
        errors.append('notes are required (at most 20,000 characters)')
    return errors


def parse_form(body):
    """GitHub issue forms render as '### <label>\\n\\n<value>' sections."""
    sections = dict(re.findall(r'^### (.+?)\s*\n(.*?)(?=^### |\Z)', body or '', re.M | re.S))
    value = lambda label: (sections.get(label) or '').strip()
    clean = lambda text: '' if text == '_No response_' else text
    return {key: clean(value(label)) for key, label in FIELDS.items()}


def record():
    number = int(os.environ['ISSUE_NUMBER'])
    form = parse_form(os.environ.get('ISSUE_BODY', ''))
    resolves = form['resolves'].lstrip('#')
    item = dict(id=f'issue-{number}', revision=REVISION, target=form['target'].strip('` '),
                kind=KINDS.get(form['kind'], form['kind']),
                resolves=f'issue-{resolves}' if resolves.isdigit() else (resolves or None),
                reviewer=os.environ['ISSUE_USER'], notes=form['notes'], issue=number,
                created=os.environ.get('ISSUE_CREATED') or datetime.now(timezone.utc).isoformat())
    errors = validate(item, targets())
    out = Path(os.environ.get('GITHUB_OUTPUT', os.devnull))
    if errors:
        with out.open('a', encoding='utf-8') as f:
            f.write('errors<<EOF\n' + '\n'.join('- ' + e for e in errors) + '\nEOF\n')
        print('\n'.join(errors))
        return 1
    REVIEWS.mkdir(exist_ok=True)
    (REVIEWS / f'issue-{number}.json').write_text(json.dumps(item, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return collect()


def collect():
    known = targets()
    records, failed = [], False
    for path in sorted(REVIEWS.glob('*.json')):
        item = json.loads(path.read_text(encoding='utf-8'))
        errors = validate(item, known)
        if item.get('revision') != REVISION:
            errors.append('review is for another proof revision')
        if path.stem != item.get('id'):
            errors.append('file name must match the record id')
        if errors:
            failed = True
            print(f'{path.name}: ' + '; '.join(errors))
        else:
            records.append(item)
    records.sort(key=lambda r: (r['created'], r['id']))
    (ROOT / 'dist' / 'reviews.json').write_text(json.dumps(dict(revision=REVISION, requiredApprovals=REQUIRED_APPROVALS,
        records=records), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'{len(records)} reviews collected')
    return int(failed)


def remove(number):
    (REVIEWS / f'issue-{number}.json').unlink(missing_ok=True)
    return collect()


if __name__ == '__main__':
    command = sys.argv[1] if len(sys.argv) > 1 else 'collect'
    raise SystemExit(record() if command == 'record' else remove(int(sys.argv[2])) if command == 'remove' else collect())
