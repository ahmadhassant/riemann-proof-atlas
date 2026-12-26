"""Public directory checks. No private inputs required."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import reviewers
import reviews
import assemble_site


class Directory(unittest.TestCase):
    def setUp(self):
        self.records = reviews.read_records(ROOT / 'reviews')
        self.data = reviewers.load(self.records)

    def test_public_data(self):
        self.assertNotIn('@', reviewers.DATA.read_text(encoding='utf-8'))
        self.assertEqual(len(self.data['reviewed']), len({reviews.reviewer_key(r) for r in self.records}))

    def test_validation(self):
        person = dict(name='Example Person', affiliation='Example University', area='Analysis',
                      country='France', consentDate='2026-12-20')
        valid = dict(self.data, agreed=[person])
        reviewers.validate(valid, self.records)
        for change in (dict(consentDate=''), dict(consentDate='2026-02-30'), dict(email='private'),
                       dict(area='example@example.com'), dict(country=42)):
            with self.assertRaises(ValueError):
                reviewers.validate(dict(valid, agreed=[dict(person, **change)]), self.records)
        del person['consentDate']
        with self.assertRaises(ValueError):
            reviewers.validate(valid, self.records)
        for value in (True, 1.5, '1', -1):
            with self.assertRaises(ValueError):
                reviewers.validate(dict(self.data, community=dict(self.data['community'], countries=value)), self.records)
        for path in ([], ['community'], ['reviewed', 0]):
            data = deepcopy(self.data)
            obj = data
            for key in path:
                obj = obj[key]
            obj['private'] = 'extra'
            with self.assertRaises(ValueError):
                reviewers.validate(data, self.records)
        for key in ('name', 'affiliation'):
            data = deepcopy(self.data)
            data['reviewed'][0][key] = 'Unlisted'
            with self.assertRaises(ValueError):
                reviewers.validate(data, self.records)

    def test_missing_reviewer_stops_build(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'incomplete.json'
            self.data['reviewed'].pop()
            path.write_text(json.dumps(self.data), encoding='utf-8')
            with patch.object(reviewers, 'DATA', path), self.assertRaisesRegex(ValueError, 'missing'):
                assemble_site.assemble('example/atlas', Path(folder) / 'site', None)

    @unittest.skipUnless(shutil.which('node'), 'Node is required to run the frontend test')
    def test_one_row_per_person_gaps_and_consent(self):
        app = (ROOT / 'dist/app.js').read_text(encoding='utf-8')
        functions = app[app.index('function reviewerRows'):app.index('function renderVolunteer')]
        records = [dict(id=f'issue-{i}', issue=i, onBehalfOf=name + ', University', reviewer='filer',
                        target='New.Main', kind=kind)
                   for i, (name, kind) in enumerate([('A. Doe', 'approve'), ('A Doe', 'gap'),
                                                      ('B Roe', 'resolution')], 1)]
        register = dict(records=records, reviewerKeys={r['id']: reviews.reviewer_key(r) for r in records})
        script = 'const register = ' + json.dumps(register) + ';\n' + functions + """
const assert = require('node:assert/strict');
const loaded = true, CREDIT = '', repo = 'example/atlas', steps = new Map(), stepTitle = t => t;
const directory = {reviewed: [], agreed: []}, outFile = null, registerReady = () => true;
const el = (tag, props, ...children) => ({tag, ...props, children:children.filter(Boolean)});
let tree;
const show = (...nodes) => { tree = JSON.stringify(nodes); };
renderReviewers();
assert.equal((tree.match(/"scope":"row"/g)||[]).length, 2);
assert.match(tree, /Reported gap #2/);
assert.match(tree, /Approval #1/);
assert.match(tree, /issues\\/2/);
assert.match(tree, /#unit\\/New.Main/);
assert.doesNotMatch(tree, /Reviews in progress/);
directory.agreed.push({name:'C Poe', area:'Analysis'});
renderReviewers();
assert.match(tree, /Reviews in progress, listed with permission/);
"""
        subprocess.run(['node'], input=script.encode(), check=True)
