"""Count the review units that are out with reviewers, for the second progress bar.

  python scripts/out_for_review.py REVIEWERS_FOLDER            # show the count, change nothing
  python scripts/out_for_review.py REVIEWERS_FOLDER --write    # also write data/out-for-review.json
  python scripts/out_for_review.py REVIEWERS_FOLDER --publish  # write, commit and push after a yes

REVIEWERS_FOLDER is the maintainer's private folder with one <person>/profile.md per volunteer.
It is never published. The output holds a date and, for each unit, how many people have agreed to
review it: no names, because most of them have not agreed to be named.

Who is counted: a unit row in the "Units" table of a person who said yes (a "Said yes" line without
"not yet", or a review already returned). Not counted: people who are still considering, prospective
or declined, and rows that are stepped back, declined, optional, or not confirmed as sent. Every
row left out is printed with the reason. Reviews in the public register by people without a row
are added, so the number for a unit is everyone who reviewed it or agreed to. The site subtracts
the reviews already in the register, so a review that is filed leaves the count at once.
"""
from datetime import date
from pathlib import Path
import argparse
import json
import re
import subprocess
import sys
import unicodedata

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import reviews  # noqa: E402
OUT = ROOT / 'data' / 'out-for-review.json'
RETRIES = 3


def known_units():
    units = json.loads((ROOT / 'dist' / 'units.json').read_text(encoding='utf-8'))['units']
    return {u['id'] for u in units} | {'statement'}


def validate(data, known=None):
    """Refuse anything but a date and per-unit counts, so no private detail can be published."""
    known = known or known_units()
    if not isinstance(data, dict) or set(data) != {'asOf', 'reviewers'}:
        raise ValueError('out-for-review.json must hold exactly "asOf" and "reviewers".')
    date.fromisoformat(data['asOf'])
    for unit, n in data['reviewers'].items():
        if unit not in known:
            raise ValueError(f'Not a review unit: {unit}')
        if type(n) is not int or n < 1:
            raise ValueError(f'{unit}: the number of reviewers must be a positive whole number.')
    return data


def why_person_not_counted(text, returned):
    status = re.search(r'\*\*Status:\*\*\s*(\w+)', text)
    if status and status.group(1).upper() in ('DECLINED', 'WITHDRAWN'):
        return 'declined'
    if returned:
        return None
    yes = [line for line in text.splitlines() if re.search(r'said yes', line, re.I)]
    if not any('not yet' not in line.lower() for line in yes):
        return 'has not said yes'
    return None


def why_row_not_counted(sent, status):
    if re.match(r'\W*(stepped back|declined|withdr[ae]w|not yet agreed)', status, re.I):
        return 'stepped back or declined'
    if re.search(r'not (yet )?(confirmed )?sent\b', sent, re.I) and not re.search(r'_not_sent', sent):
        return 'note not confirmed as sent'
    if re.search(r'optional (\w+ )?unit', sent + ' ' + status, re.I):
        return 'optional unit, not confirmed'
    return None


def read_folder(folder, known):
    """[(person, unit, issue or None, reason it is not counted or None)] from every profile.md."""
    rows, unknown = [], []
    for profile in sorted(Path(folder).glob('*/profile.md')):
        text = profile.read_text(encoding='utf-8-sig')
        table = []
        for line in text.splitlines():
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if not line.startswith('|') or len(cells) != 6 or cells[0] == 'Unit' or not cells[0].strip('-: '):
                continue
            table.append(cells)
        done = lambda cells: bool(re.search(r'\d', cells[2]))
        person = why_person_not_counted(text, any(map(done, table)))
        for cells in table:
            unit = 'statement' if cells[0].lower().startswith('statement') else cells[0].strip('`')
            if unit not in known:
                unknown.append(f'{profile.parent.name}: {cells[0]}')
                continue
            issue = re.search(r'#(\d+)', cells[4])
            reason = person or (None if done(cells) else why_row_not_counted(cells[1], cells[5]))
            rows.append((profile.parent.name, unit, int(issue.group(1)) if issue else None, reason))
    return rows, unknown


def register():
    return [json.loads(p.read_text(encoding='utf-8')) for p in sorted((ROOT / 'reviews').glob('issue-*.json'))]


def same_person(folder, signed):
    """Whether folder Surname_Firstname belongs to the signed name, ignoring accents and punctuation."""
    letters = lambda s: re.sub('[^a-z]', '', unicodedata.normalize('NFKD', s).casefold())
    parts = [letters(p) for p in folder.split('_')]
    return ':' not in folder and all(parts) and all(p in letters(signed.split(',', 1)[0]) for p in parts)


def count(rows, records, today):
    people = {}
    for person, unit, _, reason in rows:
        if not reason:
            people.setdefault(unit, set()).add(person)
    filed = {issue for _, _, issue, reason in rows if issue and not reason}
    for r in records:   # reviews filed by people who have no row for that unit
        signed = r.get('onBehalfOf') or r.get('signature') or ''
        already = r['issue'] in filed or any(same_person(p, signed) for p in people.get(r['target'], ()))
        if not already and r['kind'] in ('approve', 'gap'):
            people.setdefault(r['target'], set()).add('register:' + (r.get('onBehalfOf') or r['reviewer']))
    known = known_units()
    return {'asOf': today, 'reviewers': {u: len(p) for u, p in sorted(people.items()) if u in known}}


def out_now(data, records):
    """Units with someone still to report (agreed reviewers minus those already in the register)
    that do not yet meet the review threshold. The site computes the same in outForReview()."""
    seen, approved = {}, {}
    for r in records:
        who = r.get('onBehalfOf') or r['reviewer']
        seen.setdefault(r['target'], set()).add(who)
        if r['kind'] == 'approve':
            approved.setdefault(r['target'], set()).add(who)
    return [u for u, n in data['reviewers'].items()
            if n > len(seen.get(u, ())) and len(approved.get(u, ())) < reviews.REQUIRED_APPROVALS]


def git(*args, check=True):
    return subprocess.run(['git', '-C', str(ROOT), *args], check=check, capture_output=True, text=True, encoding='utf-8')


def build(folder):
    known = known_units()
    rows, unknown = read_folder(folder, known)
    if not rows:
        raise SystemExit(f'No reviewer profiles found in {folder}. Nothing was changed.')
    if unknown:
        raise SystemExit('These rows name no review unit. Fix the unit name in profile.md and run again:\n  '
                         + '\n  '.join(unknown))
    records = register()
    data = validate(count(rows, records, date.today().isoformat()), known)
    return data, rows, records


def report(data, rows, records):
    left = [r for r in rows if r[3]]
    if left:
        print('Not counted:')
        for person, unit, _, reason in left:
            print(f'  {person:26} {unit}  ({reason})')
        print()
    out = out_now(data, records)
    print(f'{len(out)} of {len(known_units())} units are out for review, as of {data["asOf"]}.')
    print(f'{sum(1 for u in out if data["reviewers"][u] == 1)} of them have one reviewer and need a second.')


def write(data):
    OUT.write_text(json.dumps(data, indent=1) + '\n', encoding='utf-8', newline='\n')


def publish(folder, ask=input):
    """Commit the counts on top of GitHub's main and push. Never forces: if main moved, start again."""
    asked = False
    for _ in range(RETRIES):
        git('fetch', 'origin', 'main')
        if git('status', '--porcelain', '--untracked-files=no').stdout.strip() or git('log', 'origin/main..HEAD', '--oneline').stdout.strip():
            raise SystemExit(f'{ROOT} has changes that are not on GitHub. Nothing was published.')
        git('checkout', '-q', '-B', 'main', 'origin/main')
        data, rows, records = build(folder)
        if not asked:
            report(data, rows, records)
            if OUT.exists() and json.loads(OUT.read_text(encoding='utf-8')) == data:
                print('The Atlas already shows these numbers. Nothing to publish.')
                return False
            if ask('Publish this on the Atlas? Type y and press Enter: ').strip().lower() not in ('y', 'yes'):
                print('Nothing was published.')
                return False
            asked = True
        write(data)
        git('add', 'data/out-for-review.json')
        if git('diff', '--cached', '--quiet', check=False).returncode == 0:
            print('The Atlas already shows these numbers. Nothing to publish.')
            return False
        git('commit', '-q', '-m', f'Units out for review, as of {data["asOf"]}')
        pushed = git('push', 'origin', 'HEAD:main', check=False)
        if pushed.returncode == 0:
            print('Published. The site updates in a few minutes.')
            return True
        git('reset', '-q', '--hard', 'origin/main')   # drops only the commit made just above
        if 'rejected' not in pushed.stderr:
            break
    raise SystemExit('GitHub did not accept the push. Nothing was published:\n' + pushed.stderr)


def main():
    parser = argparse.ArgumentParser(description='Count the review units that are out with reviewers.')
    parser.add_argument('folder')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    if args.publish:
        publish(args.folder)
        return
    data, rows, records = build(args.folder)
    report(data, rows, records)
    if args.write:
        write(data)
        print(f'Wrote {OUT}')


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(f'git failed. Nothing was published.\n{e.stderr}')
