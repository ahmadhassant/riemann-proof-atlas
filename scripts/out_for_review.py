"""Count the review units that are out with reviewers, and refresh the Reviewers page.

  python scripts/out_for_review.py REVIEWERS_FOLDER            # show the count, change nothing
  python scripts/out_for_review.py REVIEWERS_FOLDER --write    # also write the two data files
  python scripts/out_for_review.py REVIEWERS_FOLDER --publish  # write, commit and push after a yes

REVIEWERS_FOLDER is the maintainer's private folder with one <person>/profile.md per volunteer.
It is never published. The output holds a date, how many people have joined (reviewed a unit or
agreed to, each counted once) and, for each unit, how many of them it has: no names, because most of them have not agreed to be named.

Who is counted: a unit row in the "Units" table of a person who said yes (a "Said yes" line without
"not yet", or a review already returned). Not counted: people who are still considering, prospective
or declined, and rows that are stepped back, declined, optional, or not confirmed as sent. Every
row left out is printed with the reason. Reviews in the public register by people without a row
are added, so the number for a unit is everyone who reviewed it or agreed to. The site subtracts
the reviews already in the register, so a review that is filed leaves the count at once.

The same run updates data/reviewers.json: it adds people whose review is in the public register, with
the country from their signature or from the maintainer's private reviewers-page-working.csv, and it
links an ORCID iD only while profile.md holds both of these lines:

  - **ORCID:** 0000-0002-1825-0097
  - **ORCID on Reviewers page:** yes (date and where they agreed)

Without that "yes" the iD stays private, and a link already on the page is taken off.
"""
from datetime import date
from pathlib import Path
from copy import deepcopy
import argparse
import csv
import json
import re
import subprocess
import sys
import unicodedata

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import reviewers  # noqa: E402
import reviews  # noqa: E402
DIRECTORY = 'data/reviewers.json'
OUT = ROOT / 'data' / 'out-for-review.json'
RETRIES = 3
# Country names as the page writes them, by the ISO code in the maintainer's CSV.
COUNTRIES = dict(pair.split('=') for pair in (
    'AE=United Arab Emirates|AR=Argentina|AT=Austria|AU=Australia|BD=Bangladesh|BE=Belgium|BG=Bulgaria|BN=Brunei|'
    'BR=Brazil|CA=Canada|CH=Switzerland|CL=Chile|CM=Cameroon|CN=China|CO=Colombia|CZ=Czech Republic|DE=Germany|'
    'DK=Denmark|DZ=Algeria|EG=Egypt|ES=Spain|ET=Ethiopia|FI=Finland|FR=France|GB=United Kingdom|GH=Ghana|GR=Greece|'
    'HK=Hong Kong|HR=Croatia|HU=Hungary|ID=Indonesia|IE=Ireland|IL=Israel|IN=India|IQ=Iraq|IR=Iran|IT=Italy|JO=Jordan|'
    'JP=Japan|KE=Kenya|KR=South Korea|KW=Kuwait|LB=Lebanon|LK=Sri Lanka|MA=Morocco|MN=Mongolia|MX=Mexico|MY=Malaysia|'
    'NG=Nigeria|NL=Netherlands|NO=Norway|NP=Nepal|NZ=New Zealand|OM=Oman|PH=Philippines|PK=Pakistan|PL=Poland|'
    'PS=Palestine|PT=Portugal|QA=Qatar|RO=Romania|RS=Serbia|RU=Russia|SA=Saudi Arabia|SE=Sweden|SG=Singapore|'
    'SI=Slovenia|SK=Slovakia|TH=Thailand|TJ=Tajikistan|TN=Tunisia|TR=Turkey|TW=Taiwan|TZ=Tanzania|UA=Ukraine|'
    'UG=Uganda|US=USA|UY=Uruguay|UZ=Uzbekistan|VN=Vietnam|YE=Yemen|ZA=South Africa').split('|'))


def known_units():
    units = json.loads((ROOT / 'dist' / 'units.json').read_text(encoding='utf-8'))['units']
    return {u['id'] for u in units} | {'statement'}


def validate(data, known=None):
    """Refuse anything but a date and counts, so no private detail can be published."""
    known = known or known_units()
    if not isinstance(data, dict) or set(data) != {'asOf', 'people', 'reviewers'}:
        raise ValueError('out-for-review.json must hold exactly "asOf", "people" and "reviewers".')
    date.fromisoformat(data['asOf'])
    if type(data['people']) is not int or data['people'] < 0:
        raise ValueError('"people" must be a whole number.')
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
    """From every profile.md: [(person, unit, issue or None, reason it is not counted or None)],
    the rows that name no unit, and the people who have joined."""
    rows, unknown, joined = [], [], []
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
        if not person:
            joined.append(profile.parent.name)
        for cells in table:
            unit = 'statement' if cells[0].lower().startswith('statement') else cells[0].strip('`')
            if unit not in known:
                unknown.append(f'{profile.parent.name}: {cells[0]}')
                continue
            issue = re.search(r'#(\d+)', cells[4])
            reason = person or (None if done(cells) else why_row_not_counted(cells[1], cells[5]))
            rows.append((profile.parent.name, unit, int(issue.group(1)) if issue else None, reason))
    return rows, unknown, joined


def register():
    return [json.loads(p.read_text(encoding='utf-8')) for p in sorted((ROOT / 'reviews').glob('issue-*.json'))]


def signed_name(r):
    return (r.get('onBehalfOf') or r.get('signature') or r['reviewer']).split(',', 1)[0].strip()


def words(name):
    """The words of a name in plain lower-case letters: accents, dots and apostrophes are dropped."""
    plain = unicodedata.normalize('NFKD', name.translate(str.maketrans('ıłŁøØđĐ', 'ilLoOdD'))).casefold()
    return {re.sub('[^a-z]', '', w) for w in re.split(r'[\s_-]+', plain)} - {''}


def same_person(folder, signed):
    """Whether folder Surname_Firstname belongs to the signed name."""
    return ':' not in folder and words(folder) <= words(signed.split(',', 1)[0])


def count(rows, joined, records, today):
    people = {}
    for person, unit, _, reason in rows:
        if not reason:
            people.setdefault(unit, set()).add(person)
    filed = {issue for _, _, issue, reason in rows if issue and not reason}
    for r in records:   # reviews filed by people who have no row for that unit
        already = r['issue'] in filed or any(same_person(p, signed_name(r)) for p in people.get(r['target'], ()))
        if not already and r['kind'] in ('approve', 'gap'):
            people.setdefault(r['target'], set()).add('register:' + (r.get('onBehalfOf') or r['reviewer']))
    extra = {signed_name(r) for r in records if not any(same_person(p, signed_name(r)) for p in joined)}
    known = known_units()
    return {'asOf': today, 'people': len(joined) + len(extra), 'reviewers': {u: len(p) for u, p in sorted(people.items()) if u in known}}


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


def checked_countries(folder):
    """{profile folder: country} for the rows the maintainer has marked as supported by evidence."""
    path = Path(folder).resolve().parent / 'reviewers-page-working.csv'
    if not path.exists():
        return {}
    with path.open(encoding='utf-8-sig', newline='') as f:
        return {row['profile folder (private)']: COUNTRIES.get(row['country ISO'].strip().upper())
                for row in csv.DictReader(f) if row['country counted'] == 'yes'}


def agreed_orcid(text):
    """(ORCID iD to show or None, what the maintainer should know or None) from one profile.md."""
    orcid = re.search(r'^\W*ORCID:\W*([0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9X])\b', text, re.M | re.I)
    agreed = re.search(r'^\W*ORCID on Reviewers page:\W*yes\b', text, re.M | re.I)
    if not orcid:
        return None, 'agreed to an ORCID link, but the profile has no ORCID iD' if agreed else None
    if not agreed:
        return None, 'ORCID iD known, but no agreement to show it is recorded'
    if not reviewers.valid_orcid(orcid[1].upper()):
        return None, f'ORCID iD {orcid[1]} has a typing error'
    return orcid[1].upper(), None


def refresh_directory(data, records, folder):
    """The Reviewers page data with new reviewers and agreed ORCID links, and notes to print.
    Names and affiliations come only from the public register."""
    data, notes = deepcopy(data), []
    profiles = {p.parent.name: p.read_text(encoding='utf-8-sig') for p in sorted(Path(folder).glob('*/profile.md'))}
    countries = checked_countries(folder)
    signed = {}
    for r in sorted(records, key=lambda r: r['issue']):
        name, _, affiliation = (r.get('onBehalfOf') or r.get('signature') or '').partition(',')
        signed.setdefault(reviews.reviewer_key(r), []).append((name.strip(), affiliation.strip()))
    listed = {reviews.reviewer_key({'onBehalfOf': p['name']}) for p in data['reviewed']}
    for pairs in signed.values():
        if any(n == p['name'] and a.startswith(p['affiliation']) for n, a in pairs for p in data['reviewed']):
            continue
        name, affiliation = next((pair for pair in pairs if all(pair)), pairs[0])
        affiliation = re.split(r'[\s,.;(]*\bORCID\b', affiliation, flags=re.I)[0].strip()
        key = reviews.reviewer_key({'onBehalfOf': name})
        if not name or not affiliation or key in listed:
            notes.append(f'{name or "A reviewer without a signed name"}: add to {DIRECTORY} by hand')
            continue
        person = {'name': name, 'affiliation': affiliation}
        country = affiliation.rpartition(',')[2].strip()
        if country in COUNTRIES.values() and ',' in affiliation:
            person = {'name': name, 'affiliation': affiliation.rpartition(',')[0].strip(), 'country': country}
        data['agreed'] = [p for p in data['agreed'] if reviews.reviewer_key({'onBehalfOf': p['name']}) != key]
        data['reviewed'].append(person)
        listed.add(key)
        notes.append(f'{name}: new on the Reviewers page')
    for person in data['reviewed']:
        found = [f for f in profiles if same_person(f, person['name'])]
        text = profiles[found[0]] if len(found) == 1 else ''
        if 'country' not in person and len(found) == 1 and countries.get(found[0]):
            person['country'] = countries[found[0]]
        if 'country' not in person:
            notes.append(f'{person["name"]}: shown without a country')
        orcid, note = agreed_orcid(text)
        if len(found) != 1:
            note = f'{len(found)} profile folders match this name, so no ORCID link can be shown'
        old = person.pop('orcid', None)
        if orcid:
            person['orcid'] = orcid
        if orcid != old:
            notes.append(f'{person["name"]}: ORCID link ' + ('added' if not old else 'changed' if orcid else 'removed'))
        if note:
            notes.append(f'{person["name"]}: {note}')
    try:
        reviewers.validate(data, records)
    except ValueError as e:
        raise SystemExit(f'{DIRECTORY} does not match the public register: {e} Nothing was published.')
    return data, notes


def read_directory():
    return json.loads((ROOT / DIRECTORY).read_text(encoding='utf-8'))


def write_directory(data):
    (ROOT / DIRECTORY).write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')


def report_directory(notes):
    if notes:
        print('\nReviewers page:')
        for note in notes:
            print('  ' + note)


def git(*args, check=True):
    return subprocess.run(['git', '-C', str(ROOT), *args], check=check, capture_output=True, text=True, encoding='utf-8')


def build(folder):
    known = known_units()
    rows, unknown, joined = read_folder(folder, known)
    if not rows:
        raise SystemExit(f'No reviewer profiles found in {folder}. Nothing was changed.')
    if unknown:
        raise SystemExit('These rows name no review unit. Fix the unit name in profile.md and run again:\n  '
                         + '\n  '.join(unknown))
    records = register()
    data = validate(count(rows, joined, records, date.today().isoformat()), known)
    return data, rows, records


def report(data, rows, records):
    left = [r for r in rows if r[3]]
    if left:
        print('Not counted:')
        for person, unit, _, reason in left:
            print(f'  {person:26} {unit}  ({reason})')
        print()
    out = out_now(data, records)
    print(f'{data["people"]} people have joined as reviewers.')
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
        shown = read_directory()
        directory, notes = refresh_directory(shown, records, folder)
        if not asked:
            report(data, rows, records)
            report_directory(notes)
            if OUT.exists() and json.loads(OUT.read_text(encoding='utf-8')) == data and directory == shown:
                print('The Atlas already shows these numbers. Nothing to publish.')
                return False
            if ask('Publish this on the Atlas? Type y and press Enter: ').strip().lower() not in ('y', 'yes'):
                print('Nothing was published.')
                return False
            asked = True
        write(data)
        if directory != shown:
            write_directory(directory)
        git('add', 'data/out-for-review.json', DIRECTORY)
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
    directory, notes = refresh_directory(read_directory(), records, args.folder)
    report_directory(notes)
    if args.write:
        write(data)
        write_directory(directory)
        print(f'Wrote {OUT} and {ROOT / DIRECTORY}')


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(f'git failed. Nothing was published.\n{e.stderr}')
