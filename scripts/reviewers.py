"""Validate the public directory against accepted issues. No access to private profiles."""
from datetime import date
import json
import re
import sys
from pathlib import Path

from reviews import reviewer_key

DATA = Path(__file__).resolve().parents[1] / 'data' / 'reviewers.json'


def fields(obj, required, optional=()):
    if not isinstance(obj, dict) or not set(required) <= obj.keys() <= set(required).union(optional):
        raise ValueError('Missing or unexpected fields in reviewers.json.')


def check_date(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError('Expected a date in YYYY-MM-DD format.')


def valid_orcid(value):
    """An ORCID iD with a correct check digit (ISO 7064 MOD 11-2), so a typing error is caught."""
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9X]', value):
        return False
    total = 0
    for digit in value.replace('-', '')[:-1]:
        total = (total + int(digit)) * 2
    return value[-1] == '0123456789X'[(12 - total % 11) % 11]


def validate(data, records):
    fields(data, ['reviewed', 'agreed', 'community'])
    if '@' in json.dumps(data, ensure_ascii=False):
        raise ValueError('Email addresses are not allowed in reviewers.json.')
    community = data['community']
    fields(community, ['asOf', 'countries', 'institutions'])
    check_date(community['asOf'])
    for key in ('countries', 'institutions'):
        if type(community[key]) is not int or community[key] < 0:
            raise ValueError(f'{key} must be a nonnegative whole number.')

    # A name must come from a signed record, never from the filing account.
    signatures = {}
    for record in records:
        signed = record.get('onBehalfOf') or record.get('signature') or ''
        if '@' in signed or len(signed.splitlines()) > 1:
            raise ValueError('Email addresses or multiline text in a public signature.')
        name, _, affiliation = signed.partition(',')
        signatures.setdefault(reviewer_key(record), set()).add((name.strip(), affiliation.strip()))
    missing = set(signatures)
    names = set()
    for group in ('reviewed', 'agreed'):
        if not isinstance(data[group], list):
            raise ValueError(f'{group} must be a list.')
        for person in data[group]:
            if group == 'agreed':
                fields(person, ['name', 'affiliation', 'country', 'area', 'consentDate'])
                check_date(person['consentDate'])
            else:
                fields(person, ['name', 'affiliation'], ['country', 'orcid'])
            if any(not isinstance(v, str) or not v.strip() or v != v.strip() for v in person.values()):
                raise ValueError('Expected nonempty text in reviewer fields.')
            if 'orcid' in person and not valid_orcid(person['orcid']):
                raise ValueError('Expected a valid ORCID iD such as 0000-0002-1825-0097.')
            name = person['name']
            normalized = reviewer_key({'onBehalfOf': name})
            if normalized in names:
                raise ValueError('Duplicate reviewer name.')
            names.add(normalized)
            if group == 'reviewed':
                matches = [key for key, pairs in signatures.items()
                           if any(n == name and a.startswith(person['affiliation']) for n, a in pairs)]
                if len(matches) != 1 or matches[0] not in missing:
                    raise ValueError('Each reviewed entry must match one public signature and affiliation.')
                missing.remove(matches[0])
    for key in sorted(missing):
        issue = next(r['id'] for r in records if reviewer_key(r) == key)
        print(f'Warning: {issue} reviewer missing from data/reviewers.json. '
              'Using public record only, with no country.', file=sys.stderr)
    return data


def load(records):
    data = validate(json.loads(DATA.read_text(encoding='utf-8')), records)
    # Ship the identity lookup with the directory only. The register remains unchanged.
    return dict(data, reviewerKeys={r['id']: reviewer_key(r) for r in records})
