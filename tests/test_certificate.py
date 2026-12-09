"""Tests for the audit certificate (scripts/certificate.py).

They need a clone of lsernau/grh-lean holding the pinned commit: ../grh-lean next to this
repository, or the path in ATLAS_PROOF_SOURCE (the Tests workflow checks it out there).
"""
from pathlib import Path
from unittest import mock
import json
import os
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'tests'))
import certificate  # noqa: E402
import reviews  # noqa: E402
from test_atlas import rec  # noqa: E402

SOURCE = Path(os.environ.get('ATLAS_PROOF_SOURCE', ROOT.parent / 'grh-lean'))
GRAPH = ROOT / 'data' / 'depgraph.jsonl.gz'
HAVE_SOURCE = (SOURCE / '.git').exists()


def run(records=None):
    if records is None:
        return certificate.build(SOURCE, GRAPH, skip_build=True)
    with mock.patch.object(reviews, 'read_records', return_value=records):
        return certificate.build(SOURCE, GRAPH, skip_build=True)


def unit(cert, name):
    return next(e for e in cert['certified']['units'] if e['unit'] == name)


@unittest.skipUnless(HAVE_SOURCE, f'no clone of the pinned edition at {SOURCE}')
class AuditCertificate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.today = run()

    def test_fingerprint_is_deterministic(self):
        again = run()
        self.assertEqual(self.today['fingerprint'], again['fingerprint'])
        self.assertEqual(json.dumps(self.today, sort_keys=True), json.dumps(again, sort_keys=True))

    def test_units_are_the_whole_proof(self):
        c = self.today['certified']
        self.assertEqual(self.today['unitsTotal'], 803)
        self.assertEqual(c['composition']['importClosureOfMain'], 803)
        self.assertEqual(c['composition']['filesUsedByTheorems'], 802)
        self.assertEqual(c['composition']['importedButUnused'], ['New.Spanning.RemainingTerms.Denominators'])
        files = [e for e in c['units'] if 'gitBlob' in e]
        self.assertEqual(len(files), 802)
        self.assertTrue(all(len(e['sha256']) == 64 for e in files))

    def test_composition_uses_only_the_standard_axioms(self):
        axioms = self.today['certified']['composition']['axioms']
        self.assertEqual(sorted(axioms), sorted(certificate.ROOTS))
        for found in axioms.values():
            self.assertLessEqual(set(found), set(certificate.ALLOWED_AXIOMS))

    def test_an_incomplete_audit_is_never_called_verified(self):
        cert = run([])
        self.assertEqual(cert['status'], 'Unit coverage: 0 of 803 units meet the review threshold')
        self.assertEqual(cert['statement'], certificate.PENDING)
        self.assertEqual(cert['finalReview']['status'], 'pending')
        self.assertFalse(cert['auditComplete'])
        self.assertNotIn('verified', (cert['statement'] + cert['scope']).lower())

    def test_two_distinct_reviewers_complete_a_unit(self):
        cert = run([rec(1, 'New.Main', reviewer='alice'), rec(2, 'New.Main', reviewer='bob')])
        self.assertTrue(unit(cert, 'New.Main')['atThreshold'])
        self.assertEqual(unit(cert, 'New.Main')['approvalIssues'], [1, 2])
        self.assertEqual(cert['unitsAtThreshold'], 1)

    def test_one_reviewer_counts_once(self):
        cert = run([rec(1, 'New.Main', reviewer='alice'), rec(2, 'New.Main', reviewer='Alice')])
        self.assertFalse(unit(cert, 'New.Main')['atThreshold'])
        self.assertEqual(unit(cert, 'New.Main')['reviewers'], ['@alice'])

    def test_email_reviews_count_for_the_signed_name(self):
        a = dict(rec(1, 'New.Main', reviewer='ahmadhassant'), onBehalfOf='Jane Doe, University of X')
        b = dict(rec(2, 'New.Main', reviewer='ahmadhassant'), onBehalfOf='John Roe, University of Y')
        cert = run([a, b])
        self.assertTrue(unit(cert, 'New.Main')['atThreshold'])
        self.assertEqual(unit(cert, 'New.Main')['reviewers'], ['Jane Doe', 'John Roe'])

    def test_an_open_gap_blocks_completion(self):
        cert = run([rec(1, 'New.Main', reviewer='alice'), rec(2, 'New.Main', reviewer='bob'),
                    rec(3, 'New.Main', 'gap', 'carol')])
        self.assertFalse(unit(cert, 'New.Main')['atThreshold'])
        self.assertEqual(unit(cert, 'New.Main')['openGapIssues'], [3])

    def test_reviews_of_another_revision_do_not_count(self):
        stale = dict(rec(1, 'New.Main', reviewer='alice'), revision='0' * 40)
        cert = run([stale, rec(2, 'New.Main', reviewer='bob')])
        self.assertFalse(unit(cert, 'New.Main')['atThreshold'])
        self.assertIn('issue-1', cert['checks']['rejectedReviews'])

    def full_coverage(self):
        # every unit, and every proof step (the final audit needs `rh` covered), approved twice
        targets = [e['unit'] for e in self.today['certified']['units']] + [n['id'] for n in reviews.load_atlas()[0]]
        records = [rec(10000 + 2 * i + j, t, reviewer=who) for i, t in enumerate(targets)
                   for j, who in enumerate(('alice', 'bob'))]
        for r in records:
            if r['target'] == reviews.STATEMENT:
                r['signature'] = 'A. Reviewer, University of X'
        return records

    def test_full_unit_coverage_is_not_a_completed_audit(self):
        cert = run(self.full_coverage())
        self.assertEqual(cert['status'], 'Unit coverage: 803 of 803 units meet the review threshold')
        self.assertTrue(cert['fullUnitCoverage'])
        self.assertFalse(cert['auditComplete'])
        self.assertEqual(cert['finalReview']['status'], 'pending')
        self.assertEqual(cert['statement'], certificate.FULL_COVERAGE)
        self.assertNotIn('is complete', cert['statement'])

    def test_the_audit_is_complete_only_with_the_final_review(self):
        final = rec(99999, 'rh', 'audit', 'carol', created='2027-01-01T00:00:00Z')
        cert = run(self.full_coverage() + [final])
        self.assertTrue(cert['auditComplete'])
        self.assertEqual(cert['finalReview'], dict(status='recorded', auditIssues=[99999],
                                                   requires=certificate.FINAL_REVIEW))
        self.assertEqual(cert['statement'], certificate.COMPLETE.format(issue=99999))

    def test_a_premature_final_review_does_not_count(self):
        final = rec(99999, 'rh', 'audit', 'carol')
        cert = run([final])
        self.assertFalse(cert['auditComplete'])
        self.assertIn('issue-99999', cert['checks']['rejectedReviews'])

    def test_the_fingerprint_changes_with_the_reviews(self):
        self.assertNotEqual(run([])['fingerprint'], run([rec(1, 'New.Main')])['fingerprint'])


if __name__ == '__main__':
    unittest.main()
