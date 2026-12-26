"""Assemble the static site for GitHub Pages into site/.

The review buttons need the repository that hosts the review issues. It is taken from
GITHUB_REPOSITORY (set by GitHub Actions), never from a placeholder, so a fork or a renamed
repository publishes working buttons. The register is rebuilt from reviews/ with identities
verified against GitHub unless --no-verify is given (local previews only).
The audit certificate (scripts/certificate.py, without the slow Lean rebuild) is written to
certificate.json when ATLAS_PROOF_SOURCE names a clone of the pinned edition; the deploy then
fails rather than publish a site whose certificate checks did not pass.
"""
from pathlib import Path
from hashlib import sha256
import json
import os
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import reviews  # noqa: E402
import certificate  # noqa: E402
import out_for_review  # noqa: E402
import reviewers  # noqa: E402

FILES = ['index.html', 'style.css', 'app.js', 'catch.js', 'map.js', 'rh-game.html', 'proof.js', 'units.json', 'lean-evidence.json', 'statement.json']


def version_assets(out):
    """Tag the stylesheet and script links with a hash of their content (style.css?v=1a2b3c4d5e).

    GitHub Pages lets browsers keep files for ten minutes, each on its own clock, so without this a
    returning visitor can get a new page with an old stylesheet.
    """
    page = out / 'index.html'
    html = page.read_text(encoding='utf-8')
    for name in ('style.css', 'config.js', 'proof.js', 'catch.js', 'map.js', 'app.js'):
        if html.count(f'"{name}"') != 1:
            raise SystemExit(f'dist/index.html should link {name} exactly once.')
        html = html.replace(f'"{name}"', f'"{name}?v={sha256((out / name).read_bytes()).hexdigest()[:10]}"')
    page.write_text(html, encoding='utf-8')


def assemble(repo, out, fetch):
    if not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9._-]+', repo or '') or repo.startswith('OWNER/'):
        raise SystemExit(f'Refusing to build the site for repository {repo!r}: set GITHUB_REPOSITORY to owner/name.')
    app = (ROOT / 'dist' / 'app.js').read_text(encoding='utf-8')
    if '/api/' in app or 'atlasConfig' not in app:
        raise SystemExit('dist/app.js is not the GitHub Pages frontend.')
    out.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copy(ROOT / 'dist' / name, out / name)
    shutil.copy(ROOT / 'data' / 'build-report.json', out / 'build-report.json')
    # Counts only: validate() refuses anything else, so no reviewer's name can be published here.
    out_for_review.validate(json.loads(out_for_review.OUT.read_text(encoding='utf-8')))
    shutil.copy(out_for_review.OUT, out / 'out-for-review.json')
    # The reviewer guide and the plain-mathematics notes (docs/notes/<unit>.pdf) are linked from the site.
    shutil.copytree(ROOT / 'docs', out / 'docs', dirs_exist_ok=True)
    (out / 'config.js').write_text('const atlasConfig = ' + json.dumps({'repo': repo}) + ';\n', encoding='utf-8')
    version_assets(out)
    register = reviews.collect(fetch=fetch, out=out / 'reviews.json')
    directory = reviewers.load(register['records'])
    (out / 'reviewers.json').write_text(json.dumps(directory, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    source = os.environ.get('ATLAS_PROOF_SOURCE')
    if source:
        try:
            cert = certificate.build(source, ROOT / 'data' / 'depgraph.jsonl.gz', skip_build=True, fetch=fetch)
        except certificate.Failure as e:
            raise SystemExit(f'Audit certificate not issued: {e}')
        (out / 'certificate.json').write_text(json.dumps(cert, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        print(cert['status'], 'sha256:' + cert['fingerprint'])


if __name__ == '__main__':
    repo = os.environ.get('GITHUB_REPOSITORY', '')
    verify = '--no-verify' not in sys.argv
    assemble(repo, ROOT / 'site', reviews.github_fetch(repo) if verify else None)
