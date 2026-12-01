"""Assemble the static site for GitHub Pages into site/.

The review buttons need the repository that hosts the review issues. It is taken from
GITHUB_REPOSITORY (set by GitHub Actions), never from a placeholder, so a fork or a renamed
repository publishes working buttons. The register is rebuilt from reviews/ with identities
verified against GitHub unless --no-verify is given (local previews only).
"""
from pathlib import Path
import json
import os
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import reviews  # noqa: E402

FILES = ['index.html', 'style.css', 'app.js', 'proof.js', 'units.json', 'lean-evidence.json', 'statement.json']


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
    (out / 'config.js').write_text('const atlasConfig = ' + json.dumps({'repo': repo}) + ';\n', encoding='utf-8')
    reviews.collect(fetch=fetch, out=out / 'reviews.json')


if __name__ == '__main__':
    repo = os.environ.get('GITHUB_REPOSITORY', '')
    verify = '--no-verify' not in sys.argv
    assemble(repo, ROOT / 'site', reviews.github_fetch(repo) if verify else None)
