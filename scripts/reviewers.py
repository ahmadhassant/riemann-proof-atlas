"""Validate the public directory against accepted issues. No access to private profiles."""
from datetime import date
import json
from pathlib import Path

from reviews import reviewer_key

DATA = Path(__file__).resolve().parents[1] / 'data' / 'reviewers.json'


def fields(obj, required, optional=()):
    if not isinstance(obj, dict) or not set(required) <= obj.keys() <= set(required).union(optional):
        raise ValueError('Missing or unexpected fields in reviewers.json.')


def check_date(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError('Expected a date in YYYY-MM-DD format.')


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
                fields(person, ['name', 'affiliation'], ['country'])
            if any(not isinstance(v, str) or not v.strip() or v != v.strip() for v in person.values()):
                raise ValueError('Expected nonempty text in reviewer fields.')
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
    if missing:
        raise ValueError('Recorded reviewer missing from reviewed. Update data/reviewers.json.')
    return data


def load(records):
    return validate(json.loads(DATA.read_text(encoding='utf-8')), records)
