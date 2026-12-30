"""Tests for the publication blockers found in review (1 December 2026).

Run from the repository root:  python -m unittest discover -s tests -v
"""
from pathlib import Path
import hashlib
import json
import re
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


def find_bash():
    """Prefer Git for Windows' bash on Windows; System32\bash.exe is WSL and sees other paths."""
    if os.name == 'nt' and shutil.which('git'):
        git = Path(shutil.which('git')).resolve()
        for candidate in (git.parent.parent / 'bin' / 'bash.exe', git.parent.parent.parent / 'bin' / 'bash.exe'):
            if candidate.exists():
                return str(candidate)
    return shutil.which('bash')


BASH = find_bash()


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


KIND_LABELS = {v: k for k, v in reviews.KINDS.items()}


def issue_for(record, user=None, labels=('review',), consent=True, association='NONE'):
    """The GitHub issue (as github_fetch returns it) that a record should have come from."""
    gap = record["resolves"][6:] if record.get("resolves") else "_No response_"
    sections = [("What you reviewed", record["target"]), ("Review type", KIND_LABELS[record["kind"]]),
                ("Gap being resolved", gap), ("Notes and evidence", record["notes"]),
                ("Name and affiliation", record.get("signature") or "_No response_"),
                ("Filed on behalf of (maintainers only)", record.get("onBehalfOf") or "_No response_"),
                ("License", f"- [{'X' if consent else ' '}] I agree that this review is published under CC BY 4.0")]
    body = "".join(f"### {label}\n\n{value}\n\n" for label, value in sections)
    return dict(user=user or record['reviewer'], labels=list(labels), body=body, created=record['created'], state='open',
                association=association)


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

    def test_a_new_page_never_uses_an_old_stylesheet_or_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'site'
            assemble_site.assemble('someone/riemann-proof-atlas', out, None)
            html = (out / 'index.html').read_text(encoding='utf-8')
            for name in ('style.css', 'config.js', 'proof.js', 'catch.js', 'map.js', 'app.js'):
                tag = hashlib.sha256((out / name).read_bytes()).hexdigest()[:10]
                self.assertIn(f'"{name}?v={tag}"', html, name)
        # A drawing without its own size fills the page whenever the stylesheet is missing or old.
        for svg in re.findall(r'<svg[^>]*>', html):
            self.assertRegex(svg, r' width="\d+" height="\d+"')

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

    def test_runs_are_serialised_per_issue_only(self):
        # One group per issue: pending runs for the same issue may be replaced, which is safe
        # because each run reads the issue's latest state; other issues are never affected.
        self.assertRegex(self.workflow, r'(?m)^concurrency:\n  group: review-issue-\$\{\{ github\.event\.issue\.number \}\}')

    def test_runs_read_the_issue_afresh_instead_of_the_event(self):
        self.assertIn('python scripts/reviews.py sync', self.workflow)
        for stale in ('ISSUE_BODY', 'ISSUE_USER', 'github.event.issue.body', 'github.event.issue.state'):
            self.assertNotIn(stale, self.workflow)

    def test_only_per_issue_files_are_committed(self):
        self.assertIn('git add -A reviews', self.workflow)
        code = '\n'.join(l for l in self.workflow.splitlines() if not l.lstrip().startswith('#'))
        self.assertNotIn('dist/reviews.json', code)

    def _run(self, script, args=(), env=None, fakes=None):
        """Run a repository shell script in an empty temp folder with fake commands on PATH.

        The script is copied into the folder and run by relative name, and PATH is extended
        inside bash, so this works with Git Bash and WSL bash on Windows as well as on Linux.
        """
        if not BASH:
            self.skipTest('bash not available')
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        shutil.copy(ROOT / 'scripts' / script, Path(tmp) / script)
        for name, body in (fakes or {}).items():
            fake = Path(tmp) / name
            fake.write_text('#!/usr/bin/env bash\n' + body, newline='\n')
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        assigns = ' '.join(f"{k}='{v}'" for k, v in (env or {}).items())
        command = f'export PATH="$PWD:$PATH"; {assigns} bash ./{script} ' + ' '.join(args)
        result = subprocess.run([BASH, '-c', command], cwd=tmp, capture_output=True, text=True)
        log = Path(tmp) / 'calls'
        return result, (log.read_text() if log.exists() else '')

    FAKE_GIT = 'echo "git $*" >> calls\nc=$(grep -c "^git push" calls)\n' \
               'if [ "$1" = "push" ] && [ "$c" -le "$FAIL" ]; then exit 1; fi\nexit 0\n'

    def test_push_reports_failure_when_every_attempt_fails(self):
        result, calls = self._run('push_with_retry.sh', ['3'], {'PUSH_BACKOFF': 0, 'FAIL': 99}, {'git': self.FAKE_GIT})
        self.assertEqual(calls.count('git push'), 3, result.stderr)   # the retry logic really ran
        self.assertNotEqual(result.returncode, 0)

    def test_push_succeeds_after_a_transient_failure(self):
        result, calls = self._run('push_with_retry.sh', ['3'], {'PUSH_BACKOFF': 0, 'FAIL': 1}, {'git': self.FAKE_GIT})
        self.assertEqual(calls.count('git push'), 2, result.stderr)
        self.assertEqual(result.returncode, 0)

    FAKE_GH = 'echo "gh $*" >> calls\nexit 0\n'

    def _reply(self, **env):
        base = dict(N=7, SYNCED='success', ACTION='recorded', ERRORS='', SAVED='success')
        base.update(env)
        return self._run('reply_on_issue.sh', env=base, fakes={'gh': self.FAKE_GH})

    def test_issue_is_closed_after_a_successful_push(self):
        result, calls = self._reply()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('gh issue close 7', calls)

    def test_issue_is_not_acknowledged_when_the_push_failed(self):
        result, calls = self._reply(SAVED='failure')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('issue close', calls)
        self.assertNotIn('Recorded in', calls)

    def test_rejection_reply_follows_what_the_run_did(self):
        result, calls = self._reply(ACTION='removed')
        self.assertIn('removed from the register', calls)
        self.assertNotIn('issue close', calls)
        result, calls = self._reply(ACTION='unchanged')
        self.assertEqual(calls, '')

    def test_test_reply_records_nothing_and_closes(self):
        result, calls = self._reply(ACTION='test')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('nothing was recorded', calls)
        self.assertIn('issue close 7', calls)


class Round2OverlappingEvents(unittest.TestCase):
    """An edit run and a rejection run for the same issue, in either order."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        shutil.copytree(ROOT / 'dist', self.root / 'dist', ignore=shutil.ignore_patterns('server'))
        (self.root / 'reviews').mkdir()
        self.issue = issue_for(rec(5, 'New.Main'))
        self.path = self.root / 'reviews' / 'issue-5.json'

    def fetch(self, n):
        return dict(self.issue) if n == 5 else None

    def test_late_edit_run_cannot_resurrect_a_rejected_review(self):
        # The reported race: the issue is edited, then rejected. The rejection run finishes
        # first (nothing to remove yet); the edit run, triggered earlier, finishes last.
        self.issue['labels'] = ['review', 'rejected']
        self.assertEqual(reviews.sync(5, self.fetch, self.root), ('unchanged', []))
        self.assertEqual(reviews.sync(5, self.fetch, self.root)[0], 'unchanged')   # the late edit run
        self.assertFalse(self.path.exists())

    def test_runs_in_either_order_converge_on_the_current_issue(self):
        self.assertEqual(reviews.sync(5, self.fetch, self.root)[0], 'recorded')
        self.issue['labels'] = ['review', 'rejected']
        self.assertEqual(reviews.sync(5, self.fetch, self.root)[0], 'removed')
        self.assertEqual(reviews.sync(5, self.fetch, self.root)[0], 'unchanged')
        self.assertFalse(self.path.exists())
        self.issue['labels'] = ['review']                      # rejection withdrawn
        self.assertEqual(reviews.sync(5, self.fetch, self.root)[0], 'recorded')
        self.assertTrue(self.path.exists())

    def test_edit_into_an_invalid_review_drops_the_old_record(self):
        reviews.sync(5, self.fetch, self.root)
        self.issue['body'] = self.issue['body'].replace('New.Main', 'No.Such.File')
        action, errors = reviews.sync(5, self.fetch, self.root)
        self.assertEqual(action, 'invalid')
        self.assertTrue(errors)
        self.assertFalse(self.path.exists())

    def test_test_only_issue_is_never_recorded(self):
        # A newcomer trying the form chooses "Test only": nothing enters the register, and an
        # earlier record from the same issue is removed.
        self.assertEqual(reviews.sync(5, self.fetch, self.root)[0], 'recorded')
        kind = reviews.parse_form(self.issue['body'])['kind']
        self.issue['body'] = self.issue['body'].replace(kind, reviews.TEST_KIND)
        self.assertEqual(reviews.sync(5, self.fetch, self.root), ('test', []))
        self.assertFalse(self.path.exists())

    def test_synced_record_matches_its_issue_exactly(self):
        reviews.sync(5, self.fetch, self.root)
        stored = json.loads(self.path.read_text(encoding='utf-8'))
        self.assertEqual(reviews.verify_sources([stored], self.fetch), {})


class Round2ReviewOnlyMerges(unittest.TestCase):
    def test_any_push_to_the_default_branch_republishes(self):
        pages = (WORKFLOWS / 'pages.yml').read_text(encoding='utf-8')
        self.assertNotIn('paths-ignore', pages)
        self.assertNotIn('paths:', pages)
        self.assertIn('github.ref_name == github.event.repository.default_branch', pages)

    def test_review_pull_requests_are_validated(self):
        tests = (WORKFLOWS / 'validate.yml').read_text(encoding='utf-8')
        self.assertNotIn('paths-ignore', tests)
        self.assertIn('pull_request', tests)
        self.assertIn('collect --verify --strict', tests)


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
        records = [rec(n, 'New.Main', reviewer='alice') for n in (1, 2, 3, 4, 5)]
        issues = {1: issue_for(records[0]), 2: issue_for(records[1], user='mallory'),
                  3: issue_for(records[2], labels=['review', 'rejected']), 4: issue_for(records[3], labels=[])}
        problems = reviews.verify_sources(records, issues.get)
        self.assertEqual(sorted(problems), ['issue-2', 'issue-3', 'issue-4', 'issue-5'])

    def test_record_content_must_match_its_source_issue(self):
        # A JSON record merged by pull request, pointing at a genuine issue by the same author,
        # but saying something else than the issue does.
        original = rec(1, 'New.Main', 'gap', reviewer='alice')
        issue = issue_for(original)
        self.assertEqual(reviews.verify_sources([original], {1: issue}.get), {})
        for field, value in (('kind', 'approve'), ('target', 'Statements'), ('notes', 'all fine'),
                             ('license', None), ('created', '2026-12-09T00:00:00Z')):
            forged = dict(original, **{field: value})
            problems = reviews.verify_sources([forged], {1: issue}.get)
            self.assertIn(field, ' '.join(problems.get('issue-1', [])), field)
        resolution = rec(2, 'New.Main', 'resolution', reviewer='alice', resolves='issue-1')
        forged = dict(resolution, resolves='issue-9')
        self.assertIn('resolves', ' '.join(reviews.verify_sources([forged], {2: issue_for(resolution)}.get)['issue-2']))

    def test_issue_without_license_consent_cannot_back_a_record(self):
        record = rec(1, 'New.Main')
        issue = issue_for(record, consent=False)
        self.assertIn('license', ' '.join(reviews.verify_sources([record], {1: issue}.get)['issue-1']))

    def test_collect_with_verification_drops_forged_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / 'dist', root / 'dist', ignore=shutil.ignore_patterns('server'))
            (root / 'reviews').mkdir()
            good, forged = rec(1, 'New.Main', reviewer='alice'), rec(2, 'New.Main', reviewer='bob')
            for r in (good, forged):
                (root / 'reviews' / f"{r['id']}.json").write_text(json.dumps(r))
            report = reviews.collect(root, fetch={1: issue_for(good), 2: issue_for(forged, user='alice')}.get,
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
        records = approve_all(ALL_TARGETS) + [
            dict(rec(n, 'statement', reviewer=who, created=f'2026-12-01T12:00:0{n - 80000}Z'), signature=f'{who}, University')
            for n, who in ((80001, 'alice'), (80002, 'bob'))]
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
        body = ('### What you reviewed\n\n`New.Main`\n\n### Review type\n\nApprove: I checked the claims listed in my notes and found no error\n\n'
                '### Gap being resolved\n\n_No response_\n\n### Notes and evidence\n\nok\n\n### License\n\n'
                '- [X] I agree that this review is published under CC BY 4.0')
        item = reviews.record_from_issue(6, body, 'alice', '2026-12-01T00:00:00Z')
        self.assertEqual((item['target'], item['kind'], item['resolves'], item['license']),
                         ('New.Main', 'approve', None, reviews.LICENSE))
        self.assertEqual(REG.check(item), [])


    def test_human_audit_box_is_required_and_separate_from_the_license(self):
        form = (ROOT / '.github' / 'ISSUE_TEMPLATE' / 'review.yml').read_text(encoding='utf-8')
        fields = dict(re.findall(r'^    id: (\w+)\n(.*?)(?=^  - type:|\Z)', form, re.M | re.S))
        for name in ('human', 'license'):
            self.assertEqual((fields[name].count('- label:'), fields[name].count('required: true')), (1, 1), name)
        rule = ('I checked the mathematics myself, and this review is in my own words. '
                'If I used an AI tool, I say what for.')
        self.assertIn(rule, fields['human'])
        self.assertIn(rule, (ROOT / 'CONTRIBUTING.md').read_text(encoding='utf-8'))
        # The box changes nothing in the record, and ticking it is not consent to the licence.
        record = rec(6, 'New.Main')
        for consent in (True, False):
            old = issue_for(record, consent=consent)['body']
            new = old.replace('### License', f'### Human audit\n\n- [X] {rule}\n\n### License')
            self.assertNotEqual(old, new)
            read = [reviews.record_from_issue(6, body, 'alice', record['created']) for body in (old, new)]
            self.assertEqual(read[0], read[1])
            self.assertEqual(read[1]['license'], reviews.LICENSE if consent else None)

    def test_issue_form_options_match_the_register(self):
        form = (ROOT / '.github' / 'ISSUE_TEMPLATE' / 'review.yml').read_text(encoding='utf-8')
        for label in [*reviews.KINDS, reviews.TEST_KIND]:
            self.assertIn(label, form)
        self.assertNotIn('it is correct', form)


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
        needed = {'config.js', 'proof.js', 'catch.js', 'map.js', 'app.js', 'style.css'} & set(html.replace('"', ' ').split())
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


class Round3ClaimsAndStatementPilot(unittest.TestCase):
    AUDIT = "The Atlas's structured human audit is pending."
    SCOPE = "We are auditing the argument as presented in Anthropic's readable rewrite of Alpöge's proof."
    DEFINITION = ('  ∀ (s : ℂ) (_ : riemannZeta s = 0) (_ : ¬∃ n : ℕ, s = -2 * (n + 1)) (_ : s ≠ 1), '
                  's.re = 1 / 2')

    def test_exact_wording_in_readme_and_site(self):
        readme = ' '.join((ROOT / 'README.md').read_text(encoding='utf-8').split())
        site = (ROOT / 'dist' / 'index.html').read_text(encoding='utf-8').replace('’', "'")
        for text in (readme, site):
            self.assertIn('Lean kernel-checked', text)
            self.assertIn(self.AUDIT, text)
            self.assertIn(self.SCOPE, text)
            self.assertNotIn('peer-reviewed', text)

    def test_statement_unit_quotes_the_pinned_definition_verbatim(self):
        data = json.loads((ROOT / 'dist' / 'statement.json').read_text(encoding='utf-8'))
        rh = data['quotes'][0]
        self.assertEqual(rh['role'], 'The formal statement')
        self.assertIn('def RiemannHypothesis : Prop :=\n' + self.DEFINITION, rh['text'])
        self.assertIn('56a005855ea17e0b0958f73ec801ae140b0a1679', rh['url'])
        mathlib = ROOT.parent / 'grh-lean' / 'grh' / '.lake' / 'packages' / 'mathlib' / rh['file']
        if mathlib.exists():   # regenerate from the pinned checkout and compare
            sys.path.insert(0, str(ROOT / 'scripts'))
            import statement
            self.assertEqual(statement.build(), data)

    def test_statement_review_must_be_signed(self):
        unsigned = rec(1, 'statement')
        self.assertTrue(any('signed' in e for e in REG.check(unsigned)))
        signed = dict(unsigned, signature='A. Number Theorist, Some University')
        self.assertEqual(REG.check(signed), [])

    def test_signature_must_match_the_source_issue(self):
        record = dict(rec(1, 'statement'), signature='A. Number Theorist, Some University')
        issue = issue_for(record)
        issue['body'] += '### Name and affiliation\n\nA. Number Theorist, Some University\n\n'
        self.assertEqual(reviews.verify_sources([record], {1: issue}.get), {})
        forged = dict(record, signature='Someone Famous, Elsewhere')
        self.assertIn('signature', ' '.join(reviews.verify_sources([forged], {1: issue}.get)['issue-1']))

    def test_rh_needs_the_statement_unit(self):
        records = approve_all([t for t in ALL_TARGETS])
        cov = REG.coverage(REG.validate(records)[0])
        self.assertEqual(cov['statement'], 'waiting')
        self.assertNotEqual(cov['steps']['rh'], 'covered')
        signed = [dict(rec(n, 'statement', reviewer=who, created=f'2026-12-03T00:00:0{n - 70000}Z'),
                       signature=f'{who}, University') for n, who in ((70001, 'alice'), (70002, 'bob'))]
        cov = REG.coverage(REG.validate(records + signed)[0])
        self.assertEqual(cov['statement'], 'covered')
        self.assertEqual(cov['steps']['rh'], 'covered')

    def test_site_and_sites_package_ship_the_statement(self):
        self.assertIn("'statement.json'", (ROOT / 'scripts' / 'assemble_site.py').read_text(encoding='utf-8'))
        self.assertIn("'statement.json'", (ROOT / 'scripts' / 'package_worker.py').read_text(encoding='utf-8'))
        self.assertIn("load('statement.json')", (ROOT / 'dist' / 'app.js').read_text(encoding='utf-8'))
        form = (ROOT / '.github' / 'ISSUE_TEMPLATE' / 'review.yml').read_text(encoding='utf-8')
        self.assertIn('id: signature', form)
        self.assertIn('label: Name and affiliation', form)


class Round4LineEndings(unittest.TestCase):
    """CI failed on a fresh Linux checkout: the evidence digest had been taken over CRLF bytes."""

    def test_map_digest_ignores_line_endings(self):
        import run_lean_checks
        data = (ROOT / 'dist' / 'proof.js').read_bytes()
        lf = data.replace(b'\r\n', b'\n')
        crlf = lf.replace(b'\n', b'\r\n')
        evidence = json.loads((ROOT / 'dist' / 'lean-evidence.json').read_text(encoding='utf-8'))
        self.assertEqual(run_lean_checks.map_digest(lf), evidence['proofDigest'])
        self.assertEqual(run_lean_checks.map_digest(crlf), evidence['proofDigest'])
        self.assertIn("replace(b'\\r\\n', b'\\n')", (ROOT / 'scripts' / 'package_worker.py').read_text(encoding='utf-8'))




class EmailReviewsOnBehalf(unittest.TestCase):
    """Reviews sent by email and filed by a maintainer count for the signed reviewer."""

    def on_behalf(self, n, target, name, reviewer='ahmad', **kw):
        return dict(rec(n, target, reviewer=reviewer, **kw), onBehalfOf=name)

    def test_two_email_reviews_filed_by_one_maintainer_count_as_two(self):
        records = [self.on_behalf(1, 'New.Main', 'Jane Doe, University of X'),
                   self.on_behalf(2, 'New.Main', 'John Roe, Institute Y')]
        self.assertEqual([REG.check(r) for r in records], [[], []])
        self.assertEqual(REG.coverage(records)['units']['New.Main'], 'covered')

    def test_the_same_signed_reviewer_counts_once(self):
        records = [self.on_behalf(1, 'New.Main', 'Jane Doe, University of X'),
                   self.on_behalf(2, 'New.Main', 'jane  doe, Univ. X', reviewer='other')]
        self.assertEqual(REG.coverage(records)['units']['New.Main'], 'partial')

    def test_github_review_and_email_review_count_separately(self):
        records = [rec(1, 'New.Main', reviewer='ahmad'), self.on_behalf(2, 'New.Main', 'Jane Doe, University of X')]
        self.assertEqual(REG.coverage(records)['units']['New.Main'], 'covered')

    def test_on_behalf_needs_name_and_affiliation_and_no_second_signature(self):
        self.assertTrue(REG.check(self.on_behalf(1, 'New.Main', 'Jane Doe')))
        both = dict(self.on_behalf(1, 'New.Main', 'Jane Doe, University of X'), signature='Ahmad, Somewhere')
        self.assertTrue(any('leave' in e for e in REG.check(both)))

    def test_on_behalf_statement_review_is_signed(self):
        self.assertEqual(REG.check(self.on_behalf(1, 'statement', 'Jane Doe, University of X')), [])

    def test_only_maintainers_can_file_on_behalf(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        shutil.copytree(ROOT / 'dist', root / 'dist', ignore=shutil.ignore_patterns('server'))
        (root / 'reviews').mkdir()
        record = self.on_behalf(7, 'New.Main', 'Jane Doe, University of X', reviewer='mallory')
        issue = issue_for(record, association='NONE')
        action, errors = reviews.sync(7, lambda n: dict(issue), root)
        self.assertEqual(action, 'invalid')
        self.assertTrue(any('collaborator' in e for e in errors))
        for association in ('OWNER', 'COLLABORATOR'):
            issue = issue_for(record, association=association)
            self.assertIn(reviews.sync(7, lambda n: dict(issue), root)[0], ('recorded', 'unchanged'))  # same record twice
            stored = json.loads((root / 'reviews' / 'issue-7.json').read_text(encoding='utf-8'))
            self.assertEqual(stored['onBehalfOf'], 'Jane Doe, University of X')
            self.assertEqual(reviews.verify_sources([stored], lambda n: dict(issue)), {})

    def test_on_behalf_record_lapses_if_the_filer_is_no_longer_a_collaborator(self):
        record = self.on_behalf(7, 'New.Main', 'Jane Doe, University of X', reviewer='former')
        stored = reviews.record_from_issue(7, issue_for(record)['body'], 'former', record['created'])
        problems = reviews.verify_sources([stored], lambda n: issue_for(record, association='CONTRIBUTOR'))
        self.assertIn('issue-7', problems)

    def test_form_has_the_on_behalf_field(self):
        form = (ROOT / '.github' / 'ISSUE_TEMPLATE' / 'review.yml').read_text(encoding='utf-8')
        self.assertIn(reviews.FIELDS['onbehalf'], form)

if __name__ == '__main__':
    unittest.main()


class SiteAuditFixes(unittest.TestCase):
    """Fixes from the external site audit of 14 Dec 2026."""
    APP = (ROOT / 'dist' / 'app.js').read_text(encoding='utf-8')

    def test_every_listed_note_is_published(self):
        import re as _re
        block = self.APP.split('const NOTES = new Set([', 1)[1].split('])', 1)[0]
        ids = _re.findall(r"'([^']+)'", block)
        self.assertGreater(len(ids), 10)
        known = {u['id'] for u in json.loads((ROOT / 'dist' / 'units.json').read_text(encoding='utf-8'))['units']} | {'statement'}
        for i in ids:
            self.assertIn(i, known, i)
            self.assertTrue((ROOT / 'docs' / 'notes' / f'{i}.pdf').exists(), i)
        self.assertEqual(sorted(p.stem for p in (ROOT / 'docs' / 'notes').glob('*.pdf')), sorted(ids))

    def test_site_ships_the_docs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'site'
            assemble_site.assemble('someone/riemann-proof-atlas', out, None)
            self.assertTrue((out / 'docs' / 'reviewer-guide.pdf').exists())
            self.assertTrue((out / 'docs' / 'notes' / 'statement.pdf').exists())

    def test_no_review_recorded_label_from_dependencies(self):
        self.assertNotIn("'Review recorded'", self.APP)
        self.assertIn('Prerequisites partly reviewed', self.APP)
        self.assertNotIn('.slice(0, 60)', self.APP)

    def test_coauthor_wording_and_no_deadlines(self):
        site = (ROOT / 'dist' / 'index.html').read_text(encoding='utf-8') + self.APP
        self.assertIn('reviewers who complete two units are invited to co-author the results paper', site)
        for word in ('deadline', 'weeks', 'by the end of'):
            self.assertNotIn(word, site.lower())


class GameAndMap(unittest.TestCase):
    """The "Can you catch it?" game and the map of the proof."""

    CATCH = (ROOT / 'dist' / 'catch.js').read_text(encoding='utf-8')
    MAP = (ROOT / 'dist' / 'map.js').read_text(encoding='utf-8')

    def test_every_line_in_the_game_is_proved_in_the_lean_file(self):
        lean = (ROOT / 'docs' / 'games' / 'Catch.lean').read_text(encoding='utf-8')
        lines = [a or b for a, b in re.findall(r"""\blean: (?:'([^']+)'|"([^"]+)")""", self.CATCH)]
        self.assertEqual(len(lines), 15)
        self.assertEqual(self.CATCH.count('trap: true'), 5)
        for line in lines:
            self.assertRegex(lean, r'theorem r\w+ : ' + re.escape(line) + r' :=', line)
        self.assertNotIn('sorry', lean)

    def test_game_says_its_examples_are_not_from_the_proof(self):
        self.assertIn('None comes from the proof of the Riemann hypothesis, and they do not suggest a mistake in it.', self.CATCH)

    def test_map_keeps_out_for_review_apart_from_approved_and_names_nobody(self):
        self.assertIn('Out for review, result pending', self.MAP)
        self.assertIn('Review threshold met', self.MAP)
        self.assertIn('One approval received, second review pending', self.MAP)
        for word in ('onBehalfOf', 'signature', '.reviewer)'):
            self.assertNotIn(word, self.MAP)

    def test_both_carry_their_own_styles(self):
        css = (ROOT / 'dist' / 'style.css').read_text(encoding='utf-8')
        for name, prefix in ((self.CATCH, 'cg-'), (self.MAP, 'pm-')):
            self.assertIn('const css = `', name)
            self.assertNotIn('.' + prefix, css)


class RiemannGame(unittest.TestCase):
    """The student game "Play the Riemann Hypothesis": one page that needs no other file."""

    GAME = (ROOT / 'dist' / 'rh-game.html').read_text(encoding='utf-8')

    def test_page_is_self_contained_and_linked(self):
        self.assertNotRegex(self.GAME, r'<link |<script[^>]* src=|@import')
        self.assertIn('href="rh-game.html"', (ROOT / 'dist' / 'index.html').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'site'
            assemble_site.assemble('someone/riemann-proof-atlas', out, None)
            self.assertEqual((out / 'rh-game.html').read_text(encoding='utf-8'), self.GAME)

    def test_audit_status_is_worded_as_pending(self):
        self.assertIn('Lean kernel-checked. The Atlas’s structured human audit is pending.', self.GAME)

    def test_zeros_are_200_increasing_heights(self):
        zeros = json.loads(re.search(r'const Z=(\[[^\]]+\])', self.GAME)[1])
        self.assertEqual(len(zeros), 200)
        self.assertEqual(zeros, sorted(set(zeros)))
        self.assertAlmostEqual(zeros[0], 14.134725141735, places=9)

    def test_detector_level_needs_the_waves(self):
        self.assertIn('if(!S.fit||S.n<MINH)return', self.GAME)


class OutForReview(unittest.TestCase):
    """The second progress bar: units out with reviewers, counted from the private profiles."""

    HEAD = '| Unit | Note sent | Review returned | Verdict | Filed | Status |\n|---|---|---|---|---|---|\n'

    def count(self, profiles, records=()):
        import out_for_review as o
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in profiles.items():
                (Path(tmp) / name).mkdir()
                (Path(tmp) / name / 'profile.md').write_text(text, encoding='utf-8')
            rows, unknown, joined = o.read_folder(tmp, o.known_units())
        self.assertEqual(unknown, [])
        data = o.validate(o.count(rows, joined, list(records), '2026-12-24'))
        self.people = data['people']
        return data['reviewers'], o.out_now(data, list(records))

    def person(self, *rows, yes='- **Said yes on:** 2026-12-20'):
        return f'# Someone\n{yes}\n{self.HEAD}' + ''.join(f'| {r} |\n' for r in rows)

    PENDING = 'New.Main | v1 | - | - | - | 1st reviewer; the other one declined'

    def test_only_people_who_said_yes_are_counted(self):
        people, out = self.count({
            'A_A': self.person(self.PENDING),
            'B_B': self.person(self.PENDING, yes='- **Said yes on:** not yet'),
            'C_C': self.person(self.PENDING, yes='- **Status:** CONSIDERING'),
            'D_D': self.person(self.PENDING, yes='- **Status:** DECLINED. Earlier said yes.')})
        self.assertEqual(people, {'New.Main': 1})
        self.assertEqual(out, ['New.Main'])
        self.assertEqual(self.people, 1)

    def test_each_person_is_counted_once_in_the_number_of_reviewers(self):
        two = self.person(self.PENDING, 'Lib.Analytic.Primes | v1 | - | - | - | 1st reviewer')
        filed = dict(rec(5, 'New.Main'), onBehalfOf='A. A., Somewhere')
        by_carol = [rec(6, 'New.Main', reviewer='carol'), rec(7, 'Lib.Analytic.Primes', reviewer='carol')]
        self.count({'A_A': two, 'B_B': self.person()}, [filed, *by_carol])
        self.assertEqual(self.people, 3)

    def test_rows_stepped_back_optional_or_unsent_are_not_counted(self):
        people, _ = self.count({'A_A': self.person(
            'New.Main | v1 | - | - | - | STEPPED BACK 24 Dec',
            'Lib.Analytic.Landau | v1 | - | - | - | optional second unit',
            'Lib.Analytic.Primes | v1 (not yet confirmed sent) | - | - | - | 1st reviewer',
            'Lib.Analytic.ZeroSymmetry | v1 | - | - | - | 1st; someone else is an optional extra')})
        self.assertEqual(people, {'Lib.Analytic.ZeroSymmetry': 1})

    def test_filed_reviews_leave_the_count_and_are_not_counted_twice(self):
        filed = dict(rec(5, 'New.Main'), onBehalfOf="Émile O'Neil, Somewhere")
        done = 'New.Main | v1 | 10 Dec 2026 | Approve | not yet | '
        people, out = self.count({'ONeil_Emile': self.person(done)}, [filed])
        self.assertEqual((people, out), ({'New.Main': 1}, []))
        people, out = self.count({'ONeil_Emile': self.person(done), 'A_A': self.person(self.PENDING)}, [filed])
        self.assertEqual((people, out), ({'New.Main': 2}, ['New.Main']))
        people, out = self.count({'A_A': self.person(self.PENDING)}, [filed, rec(6, 'New.Main', reviewer='bob')])
        self.assertEqual((people, out), ({'New.Main': 3}, []))   # threshold met

    def test_published_file_holds_counts_only(self):
        import out_for_review as o
        data = json.loads(o.OUT.read_text(encoding='utf-8'))
        o.validate(data)
        for bad in (dict(data, names=['x']), dict(data, reviewers={'New.Main': ['A Name']}),
                    dict(data, reviewers={'A Name': 1}), dict(data, reviewers={'New.Main': True}), dict(data, people=['A Name'])):
            with self.assertRaises(ValueError):
                o.validate(bad)

    def test_site_keeps_out_for_review_apart_from_approved(self):
        app = (ROOT / 'dist' / 'app.js').read_text(encoding='utf-8')
        self.assertIn("load('out-for-review.json')", app)
        self.assertIn('Out for review, result pending', app)
        self.assertIn('Review threshold met', app)

    def test_publish_never_forces_and_retries_on_top_of_a_bot_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            env = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')
            def run(*a, cwd=tmp):
                done = subprocess.run(a, cwd=cwd, env=env, capture_output=True, text=True, encoding='utf-8')
                self.assertEqual(done.returncode, 0, done.stderr)
                return done.stdout
            seed = tmp / 'seed'
            for d in ('scripts', 'dist', 'reviews', 'data'):
                (seed / d).mkdir(parents=True)
            for f in ('scripts/out_for_review.py', 'scripts/reviews.py', 'scripts/reviewers.py', 'dist/units.json'):
                shutil.copy(ROOT / f, seed / f)
            (seed / 'reviews' / 'issue-1.json').write_text(json.dumps(rec(1, 'New.Main')))
            (seed / 'data' / 'out-for-review.json').write_text('{"asOf": "2026-12-01", "people": 0, "reviewers": {}}\n')
            (seed / 'data' / 'reviewers.json').write_text(json.dumps(dict(
                reviewed=[], agreed=[], community=dict(asOf='2026-12-01', countries=0, institutions=0))))
            run('git', 'init', '-q', '-b', 'main', cwd=seed)
            run('git', 'add', '-A', cwd=seed)
            run('git', 'commit', '-q', '-m', 'seed', cwd=seed)
            run('git', 'clone', '-q', '--bare', str(seed), 'hub.git')
            run('git', 'clone', '-q', 'hub.git', 'mine')
            run('git', 'clone', '-q', 'hub.git', 'bot')
            people = tmp / 'people'
            (people / 'A_A').mkdir(parents=True)
            (people / 'A_A' / 'profile.md').write_text(self.person(self.PENDING), encoding='utf-8')
            # The bot pushes while the maintainer is reading the numbers, so the first push is rejected.
            driver = ("import sys, subprocess; sys.path.insert(0, r'%s'); import out_for_review as o\n"
                      "def ask(_):\n"
                      "    b = r'%s'\n"
                      "    open(b + '/reviews/issue-2.json', 'w').write(open(b + '/reviews/issue-1.json').read())\n"
                      "    for a in (['add', '-A'], ['commit', '-q', '-m', 'bot'], ['push', '-q', 'origin', 'main']):\n"
                      "        subprocess.run(['git', '-C', b, *a], check=True)\n"
                      "    return 'y'\n"
                      "o.publish(r'%s', ask)\n") % (tmp / 'mine' / 'scripts', tmp / 'bot', people)
            out = run(sys.executable, '-c', driver)
            self.assertIn('Published', out)
            log = run('git', '--git-dir', 'hub.git', 'log', '--format=%s', 'main').split('\n')
            self.assertEqual(log[1:3], ['bot', 'seed'])
            self.assertTrue(log[0].startswith('Units out for review'))
            changed = run('git', '--git-dir', 'hub.git', 'show', '--name-only', '--format=', 'main').split()
            self.assertEqual(changed, ['data/out-for-review.json'])
