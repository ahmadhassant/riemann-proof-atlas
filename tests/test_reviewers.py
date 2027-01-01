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
        self.data = json.loads(reviewers.DATA.read_text(encoding='utf-8'))

    def test_public_data(self):
        self.assertNotIn('@', reviewers.DATA.read_text(encoding='utf-8'))
        reviewers.validate(self.data, self.records)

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

    def test_orcid_must_be_valid(self):
        for orcid in ('0000-0002-1825-0097', '0000-0002-1694-233X'):
            data = deepcopy(self.data)
            data['reviewed'][0]['orcid'] = orcid
            reviewers.validate(data, self.records)
        for orcid in ('0000-0002-1825-0098', 'https://orcid.org/0000-0002-1825-0097', '', None):
            data = deepcopy(self.data)
            data['reviewed'][0]['orcid'] = orcid
            with self.assertRaises(ValueError):
                reviewers.validate(data, self.records)

    def refresh(self, profile, records, data=None, csv=None):
        import out_for_review
        data = data or dict(reviewed=[], agreed=[], community=self.data['community'])
        with tempfile.TemporaryDirectory() as tmp:
            person = Path(tmp) / 'people' / 'Doe_Ann'
            person.mkdir(parents=True)
            (person / 'profile.md').write_text(profile, encoding='utf-8')
            if csv:
                (Path(tmp) / 'reviewers-page-working.csv').write_text(csv, encoding='utf-8')
            return out_for_review.refresh_directory(data, records, person.parent)

    def test_update_adds_reviewers_and_orcids_they_sent(self):
        orcid = '- **ORCID:** 0000-0002-1825-0097 (from their signature)\n'
        hide = '- **ORCID on Reviewers page:** no (asked 2026-12-28)\n'
        record = dict(id='issue-1', issue=1, reviewer='filer', signature=None,
                      onBehalfOf='Ann Doe, Example University, France')
        listed = {'name': 'Ann Doe', 'affiliation': 'Example University', 'country': 'France'}
        data, _ = self.refresh(orcid + hide.replace('no (', 'not yet ('), [record])
        self.assertEqual(data, self.refresh(orcid, [record])[0])
        self.assertEqual(data['reviewed'], [dict(listed, orcid='0000-0002-1825-0097')])
        for profile in (orcid + hide, '- **ORCID:** not given\n', orcid.replace('0097', '0098')):
            # Also takes off a link that is already shown.
            again, notes = self.refresh(profile, [record], data)
            self.assertEqual(again['reviewed'], [listed])
            self.assertTrue(any('ORCID link removed' in note for note in notes))
        self.assertIn('orcid', data['reviewed'][0])   # the input is left alone

    def test_update_reads_country_and_drops_orcid_from_signature(self):
        record = dict(id='issue-1', issue=1, reviewer='ann', onBehalfOf=None,
                      signature='Ann Doe, Example University. ORCID 0000-0002-1825-0097.')
        csv = 'profile folder (private),country ISO,country counted\nDoe_Ann,FR,'
        agreed = [dict(name='Ann Doe', affiliation='X', country='France', area='Analysis', consentDate='2026-12-20')]
        start = dict(reviewed=[], agreed=agreed, community=self.data['community'])
        for counted, country in (('yes', {'country': 'France'}), ('no', {})):
            data, _ = self.refresh('# Ann Doe\n', [record], start, csv + counted + '\n')
            self.assertEqual(data['reviewed'], [{'name': 'Ann Doe', 'affiliation': 'Example University', **country}])
            self.assertEqual(data['agreed'], [])

    def test_update_reads_linked_orcid_and_pr_china(self):
        for signed, shown in (('Independent Researcher, [ORCID](https://orcid.org/0000-0002-1825-0097)',
                               {'affiliation': 'Independent Researcher'}),
                              ('Example University, P. R. China', {'affiliation': 'Example University', 'country': 'China'})):
            record = dict(id='issue-1', issue=1, reviewer='filer', signature=None, onBehalfOf='Ann Doe, ' + signed)
            data, _ = self.refresh('# Ann Doe\n', [record])
            self.assertEqual(data['reviewed'], [dict(name='Ann Doe', **shown)])

    def test_reject_email_in_fallback(self):
        bad = dict(self.records[0], onBehalfOf='New Reviewer, user@example.org')
        with self.assertRaisesRegex(ValueError, 'Email'):
            reviewers.validate(self.data, self.records + [bad])

    @unittest.skipUnless(shutil.which('node'), 'Node is required to run the frontend test')
    def test_unknown_reviewer_builds_and_appears(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            out = root / 'site'
            shutil.copytree(ROOT / 'reviews', root / 'reviews')
            new = dict(self.records[0], id='issue-999999', issue=999999, target='New.Main',
                       reviewer='new-reviewer', kind='gap', resolves=None, onBehalfOf=None,
                       signature='New Reviewer, Faculty of Science, Example University')
            (root / 'reviews/issue-999999.json').write_text(json.dumps(new), encoding='utf-8')
            collect = reviews.collect
            warnings = StringIO()
            with patch.object(reviews, 'load_atlas', return_value=reviews.load_atlas()), \
                    patch.object(reviews, 'collect', side_effect=lambda **kw: collect(root=root, **kw)), \
                    redirect_stderr(warnings):
                assemble_site.assemble('example/atlas', out, None)
            self.assertIn('Warning: issue-999999', warnings.getvalue())
            app = (out / 'app.js').read_text(encoding='utf-8')
            functions = app[app.index('function signedReviewer'):app.index('function reviewerTable')]
            script = functions + """
const assert = require('node:assert/strict');
const register = require('./reviews.json'), directory = require('./reviewers.json');
assert.ok(!('reviewerKeys' in register));
for (const data of [directory, null]) {
  const rows = reviewerRows(register.records, data?.reviewerKeys, data);
  const row = rows.find(r => r.name === 'New Reviewer');
  assert.equal(row.affiliation, 'Faculty of Science, Example University');
  assert.equal(row.country, undefined);
  assert.equal(row.issues[0].kind, 'gap');
}
"""
            subprocess.run(['node'], cwd=out, input=script.encode(), check=True)

    @unittest.skipUnless(shutil.which('node'), 'Node is required to run the frontend test')
    def test_one_row_per_person_gaps_and_consent(self):
        app = (ROOT / 'dist/app.js').read_text(encoding='utf-8')
        functions = app[app.index('function signedReviewer'):app.index('function renderVolunteer')]
        records = [dict(id=f'issue-{i}', issue=i, onBehalfOf=name + ', University', reviewer='filer',
                        target='New.Main', kind=kind)
                   for i, (name, kind) in enumerate([('A. Doe', 'approve'), ('A Doe', 'gap'),
                                                      ('B Roe', 'resolution')], 1)]
        register = dict(records=records)
        script = 'const register = ' + json.dumps(register) + ';\n' + functions + """
const assert = require('node:assert/strict');
const loaded = true, CREDIT = '', repo = 'example/atlas', steps = new Map(), stepTitle = t => t;
const directory = {reviewed: [], agreed: [], reviewerKeys: {'issue-1':'signed:a doe', 'issue-2':'signed:a doe'}}, outFile = null, registerReady = () => true;
const el = (tag, props, ...children) => ({tag, ...props, children:children.filter(Boolean)});
let tree;
const show = (...nodes) => { tree = JSON.stringify(nodes); };
renderReviewers();
const page = JSON.parse(tree);
const stats = page.findIndex(node => node?.className === 'reviewer-stats');
const coordination = page.findIndex(node => node?.children?.[0]?.children?.[0] === 'Coordination');
const returned = page.findIndex(node => node?.children?.[0] === 'Reviews returned');
assert.ok(stats >= 0 && stats < coordination && coordination < returned);
assert.match(JSON.stringify(page[coordination]), /coordinator's own opinion does not count as a review/);
assert.doesNotMatch(JSON.stringify(page.filter(node => node?.tag === 'table')), /Ahmad Hassanat/);
assert.equal((tree.match(/"scope":"row"/g)||[]).length, 2);
assert.match(tree, /Reported gap #2/);
assert.match(tree, /University/);
assert.match(tree, /Approval #1/);
assert.match(tree, /issues\\/2/);
assert.match(tree, /#unit\\/New.Main/);
assert.doesNotMatch(tree, /Reviews in progress/);
assert.doesNotMatch(tree, /orcid/i);
directory.reviewed.push({name:'A. Doe', affiliation:'University', orcid:'0000-0002-1825-0097'});
renderReviewers();
assert.equal((tree.match(/https:\\/\\/orcid.org\\/0000-0002-1825-0097/g)||[]).length, 1);
directory.agreed.push({name:'C Poe', area:'Analysis'});
renderReviewers();
assert.match(tree, /Reviews in progress, listed with permission/);
"""
        subprocess.run(['node'], input=script.encode(), check=True)
