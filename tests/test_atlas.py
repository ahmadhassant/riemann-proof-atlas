"""Tests for the publication blockers found in review (1 December 2026).

Run from the repository root:  python -m unittest discover -s tests -v
"""
from pathlib import Path
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import reviews  # noqa: E402
import assemble_site  # noqa: E402

PROOF, UNITS = reviews.load_atlas()
REG = reviews.Register(PROOF, UNITS)
WORKFLOWS = ROOT / '.github' / 'workflows'
BASH = shutil.which('bash')


def rec(n, target, kind='approve', reviewer='alice', resolves=None, created=None):
    return dict(id=f'issue-{n}', revision=reviews.REVISION, target=target, kind=kind, resolves=resolves,
                reviewer=reviewer, notes='checked', issue=n, license=reviews.LICENSE,
                created=created or f'2026-12-01T00:{n // 60 % 60:02d}:{n % 60:02d}Z')


def approve_all(targets, start=1000):
    out, n = [], start
    for t in targets:
        for who in ('alice', 'bob'):
            out.append(rec(n, t, reviewer=who, created=f'2026-12-01T00:00:00.{n:06d}Z'))
            n += 1
    return out


ALL_TARGETS = list(REG.units) + list(REG.proof)


class Blocker1RepositoryAndBranch(unittest.TestCase):
    def test_site_refuses_placeholder_or_missing_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            for repo in ('OWNER/riemann-proof-atlas', '', 'not a repo'):
                with self.assertRaises(SystemExit):
                    assemble_site.assemble(repo, Path(tmp) / 'site', None)

    def test_site_writes_the_real_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'site'
            assemble_site.assemble('someone/riemann-proof-atlas', out, None)
            self.assertIn('"someone/riemann-proof-atlas"', (out / 'config.js').read_text(encoding='utf-8'))
            for name in ('index.html', 'app.js', 'proof.js', 'units.json', 'reviews.json', 'build-report.json'):
                self.assertTrue((out / name).exists(), name)

    def test_no_placeholder_config_is_committed(self):
        tracked = subprocess.run(['git', 'ls-files', 'dist/config.js'], cwd=ROOT, capture_output=True, text=True).stdout
        self.assertEqual(tracked.strip(), '')

    def test_frontend_hides_review_buttons_without_a_repository(self):
        app = (ROOT / 'dist' / 'app.js').read_text(encoding='utf-8')
        self.assertIn("startsWith('OWNER/')", app)
        self.assertIn('if (!repo) return', app)
        self.assertNotIn('/api/', app)

    def test_workflows_follow_the_default_branch(self):
        for name in ('pages.yml', 'record-review.yml'):
            text = (WORKFLOWS / name).read_text(encoding='utf-8')
            self.assertNotIn('branches: [main]', text, name)
            self.assertNotIn('ref: main', text, name)
            self.assertIn('github.event.repository.default_branch', text, name)


class Blocker2WorkflowNeverLosesReviews(unittest.TestCase):
    workflow = (WORKFLOWS / 'record-review.yml').read_text(encoding='utf-8')

    def test_no_concurrency_group_that_drops_pending_runs(self):
        self.assertNotRegex(self.workflow, r'(?m)^concurrency:')

    def test_only_per_issue_files_are_committed(self):
        self.assertIn('git add -A reviews', self.workflow)
        code = '\n'.join(l for l in self.workflow.splitlines() if not l.lstrip().startswith('#'))
        self.assertNotIn('dist/reviews.json', code)

    def test_issue_is_closed_only_after_a_successful_push(self):
        reply = self.workflow[self.workflow.index('- name: Reply on the issue'):]
        self.assertIn('SAVED: ${{ steps.commit.outcome }}', reply)
        self.assertLess(reply.index('"$SAVED" != "success"'), reply.index('gh issue close'))

    def _run_push(self, fail_times):
        if not BASH:
            self.skipTest('bash not available')
        with tempfile.TemporaryDirectory() as tmp:
            counter = Path(tmp) / 'count'
            counter.write_text('0')
            fake = Path(tmp) / 'git'
            fake.write_text(f'''#!/usr/bin/env bash
c=$(cat "{counter.as_posix()}")
if [ "$1" = "push" ]; then c=$((c+1)); echo $c > "{counter.as_posix()}"; [ $c -gt {fail_times} ] || exit 1; fi
exit 0
''', newline='\n')
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            env = dict(os.environ, PUSH_BACKOFF='0', PATH=tmp + os.pathsep + os.environ['PATH'])
            script = (ROOT / 'scripts' / 'push_with_retry.sh').as_posix()
            # cwd is the empty temp folder, so a real git could never touch this repository.
            result = subprocess.run([BASH, script, '3'], cwd=tmp, env=env, capture_output=True, text=True)
            self.assertTrue(int(counter.read_text()) > 0, 'the fake git was not used: ' + result.stderr)
            return result

    def test_push_reports_failure_when_every_attempt_fails(self):
        self.assertNotEqual(self._run_push(fail_times=99).returncode, 0)

    def test_push_succeeds_after_a_transient_failure(self):
        self.assertEqual(self._run_push(fail_times=1).returncode, 0)


class Blocker3RegisterValidation(unittest.TestCase):
    def test_resolution_on_another_target_does_not_clear_a_gap(self):
        gap = rec(1, 'New.Reduction.MainInequality', 'gap', 'bob')
        wrong = rec(2, 'New.Main', 'resolution', 'carol', resolves='issue-1')
        accepted, rejected = REG.validate([gap, wrong, *approve_all(['New.Reduction.MainInequality'])])
        self.assertIn('issue-2', rejected)
        self.assertEqual(REG.coverage(accepted)['units']['New.Reduction.MainInequality'], 'gap')
        # Even fed directly to the coverage rules, the mismatched resolution is ignored.
        self.assertIn('issue-1', REG.coverage([gap, wrong])['openGaps'])

    def test_resolution_on_the_same_target_clears_the_gap(self):
        gap = rec(1, 'New.Reduction.MainInequality', 'gap', 'bob')
        fix = rec(2, 'New.Reduction.MainInequality', 'resolution', 'carol', resolves='issue-1')
        accepted, rejected = REG.validate([gap, fix, *approve_all(['New.Reduction.MainInequality'])])
        self.assertEqual(rejected, {})
        self.assertEqual(REG.coverage(accepted)['units']['New.Reduction.MainInequality'], 'covered')

    def test_resolution_of_a_non_gap_is_rejected(self):
        _, rejected = REG.validate([rec(1, 'New.Main'), rec(2, 'New.Main', 'resolution', resolves='issue-1')])
        self.assertIn('issue-2', rejected)

    def test_record_without_a_source_issue_is_rejected(self):
        bad = rec(1, 'New.Main')
        bad['id'] = 'manual-1'
        self.assertTrue(REG.check(bad))
        bad = rec(1, 'New.Main')
        bad['issue'] = 7
        self.assertTrue(REG.check(bad))

    def test_claimed_identity_must_match_the_issue_author(self):
        issues = {1: dict(user='alice', labels=['review']), 2: dict(user='mallory', labels=['review']),
                  3: dict(user='alice', labels=['review', 'rejected']), 4: dict(user='alice', labels=[])}
        records = [rec(n, 'New.Main', reviewer='alice') for n in (1, 2, 3, 4, 5)]
        problems = reviews.verify_identities(records, issues.get)
        self.assertEqual(sorted(problems), ['issue-2', 'issue-3', 'issue-4', 'issue-5'])

    def test_collect_with_verification_drops_forged_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / 'dist', root / 'dist', ignore=shutil.ignore_patterns('server'))
            (root / 'reviews').mkdir()
            for r in (rec(1, 'New.Main', reviewer='alice'), rec(2, 'New.Main', reviewer='bob')):
                (root / 'reviews' / f"{r['id']}.json").write_text(json.dumps(r))
            report = reviews.collect(root, fetch={1: dict(user='alice', labels=['review']),
                                                   2: dict(user='alice', labels=['review'])}.get,
                                     out=root / 'out.json')
            self.assertEqual([r['id'] for r in report['records']], ['issue-1'])
            self.assertEqual(report['coverage']['units']['New.Main'], 'partial')

    def test_review_files_must_be_named_after_their_issue(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / 'dist', root / 'dist', ignore=shutil.ignore_patterns('server'))
            (root / 'reviews').mkdir()
            (root / 'reviews' / 'mine.json').write_text(json.dumps(rec(1, 'New.Main')))
            report = reviews.collect(root, out=root / 'out.json')
            self.assertEqual(report['records'], [])

    def test_premature_final_audit_is_rejected(self):
        _, rejected = REG.validate([rec(1, 'rh', 'audit')])
        self.assertIn('premature', ' '.join(rejected['issue-1']))

    def test_final_audit_is_accepted_once_everything_is_verified(self):
        records = approve_all(ALL_TARGETS)
        accepted, _ = REG.validate(records)
        self.assertEqual(REG.coverage(accepted)['steps']['rh'], 'covered')
        audit = rec(9, 'rh', 'audit', created='2026-12-02T00:00:00Z')
        _, rejected = REG.validate(records + [audit])
        self.assertNotIn('issue-9', rejected)

    def test_issue_without_license_consent_is_rejected(self):
        body = ('### What you reviewed\n\nrh\n\n### Review type\n\nFinal coverage audit (round 3, root only)\n\n'
                '### Gap being resolved\n\n_No response_\n\n### Notes and evidence\n\ndone\n\n### License\n\n'
                '- [ ] I agree that this review is published under CC BY 4.0')
        item = reviews.record_from_issue(5, body, 'alice', '2026-12-01T00:00:00Z')
        self.assertIsNone(item['license'])
        self.assertTrue(any('CC BY' in e for e in REG.check(item)))

    def test_issue_with_license_consent_parses(self):
        body = ('### What you reviewed\n\n`New.Main`\n\n### Review type\n\nApprove: I checked it and it is correct\n\n'
                '### Gap being resolved\n\n_No response_\n\n### Notes and evidence\n\nok\n\n### License\n\n'
                '- [X] I agree that this review is published under CC BY 4.0')
        item = reviews.record_from_issue(6, body, 'alice', '2026-12-01T00:00:00Z')
        self.assertEqual((item['target'], item['kind'], item['resolves'], item['license']),
                         ('New.Main', 'approve', None, reviews.LICENSE))
        self.assertEqual(REG.check(item), [])


class Blocker4StepCoverage(unittest.TestCase):
    def test_step_waits_for_shared_files_displayed_elsewhere(self):
        steps = UNITS['steps']
        shared = next(u for u in UNITS['units'] if u['primaryStep'] != 'long' and 'long' in u['reachedBy'])
        self.assertIn(shared['id'], steps['long']['files'])
        records = approve_all([t for t in ALL_TARGETS if t != shared['id']])
        cov = REG.coverage(REG.validate(records)[0])
        self.assertNotEqual(cov['steps']['long'], 'covered')
        records += approve_all([shared['id']], start=90000)
        self.assertEqual(REG.coverage(REG.validate(records)[0])['steps']['long'], 'covered')

    def test_gap_in_a_shared_file_reaches_every_step_that_needs_it(self):
        shared = next(u for u in UNITS['units'] if len(u['reachedBy']) >= 3 and u['primaryStep'] == 'shared')
        cov = REG.coverage([rec(1, shared['id'], 'gap')])
        for step in shared['reachedBy']:
            self.assertEqual(cov['steps'][step], 'gap', step)

    def test_rh_needs_every_review_unit(self):
        self.assertEqual(sorted(UNITS['steps']['rh']['files']), sorted(REG.units))
        self.assertEqual(len(REG.units), 802)

    def test_reading_map_links_without_a_lean_path_are_exposition_links(self):
        steps = UNITS['steps']
        self.assertFalse(steps['short']['deps']['index'])
        self.assertFalse(steps['ratio']['deps']['single-lift'])
        self.assertEqual(sorted(UNITS['summary']['expositionLinks']), ['ratio->single-lift', 'short->index'])
        lean_links = sum(ok for s in steps.values() for ok in s['deps'].values())
        self.assertEqual(lean_links, sum(len(s['deps']) for s in steps.values()) - 2)

    def test_exposition_links_do_not_count_toward_coverage(self):
        cov = REG.coverage([rec(1, 'index', 'gap'), rec(2, 'single-lift', 'gap')])
        self.assertEqual(cov['steps']['index'], 'gap')
        self.assertNotEqual(cov['steps']['short'], 'gap')
        self.assertNotEqual(cov['steps']['ratio'], 'gap')
        # A Lean-linked child still counts.
        self.assertEqual(REG.coverage([rec(3, 'long', 'gap')])['steps']['determinant'], 'gap')


class Blocker5SitesPackage(unittest.TestCase):
    def test_sites_package_serves_every_file_the_frontend_loads(self):
        subprocess.run([sys.executable, str(ROOT / 'scripts' / 'package_worker.py')], cwd=ROOT, check=True,
                       capture_output=True)
        bundle = (ROOT / 'dist' / 'server' / 'index.js').read_text(encoding='utf-8')
        html = (ROOT / 'dist' / 'index.html').read_text(encoding='utf-8')
        app = (ROOT / 'dist' / 'app.js').read_text(encoding='utf-8')
        needed = {'config.js', 'proof.js', 'app.js', 'style.css'} & set(html.replace('"', ' ').split())
        needed |= {'units.json', 'reviews.json', 'lean-evidence.json', 'build-report.json'}
        for name in needed:
            self.assertIn(f'"/{name}"', bundle, name)
            if name.endswith('.json'):
                self.assertIn(f"'{name}'", app, name)

    def test_handoff_uses_the_new_script_paths(self):
        handoff = ROOT.parent / 'PROJECT_HANDOFF.md'
        if not handoff.exists():
            self.skipTest('handoff lives outside the repository')
        text = handoff.read_text(encoding='utf-8')
        for old in ('python build.py', 'python package_worker.py', 'python run_lean_checks.py'):
            self.assertNotIn(old, text)


if __name__ == '__main__':
    unittest.main()
