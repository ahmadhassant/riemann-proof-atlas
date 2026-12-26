"""Package the atlas as the private Sites worker (dist/server/index.js).

Serves the same static frontend as GitHub Pages. config.js, units.json, reviews.json and
build-report.json are generated or copied here, because the frontend needs all of them.
Pass --repo owner/name to point the review buttons at the GitHub repository; without it the
buttons say that reviews open once the atlas is published.
"""
from pathlib import Path
from hashlib import sha256
import json
import sys

root = Path(__file__).resolve().parent.parent
dist = root / 'dist'
server = dist / 'server'
server.mkdir(exist_ok=True)
sys.path.insert(0, str(root / 'scripts'))
import reviews  # noqa: E402
import reviewers  # noqa: E402
repo = sys.argv[sys.argv.index('--repo') + 1] if '--repo' in sys.argv else None
register = reviews.collect(out=server / 'reviews.json')
directory = reviewers.load(register['records'])
assets = {'/reviewers.json': dict(body=json.dumps(directory), type='application/json; charset=utf-8')}
for name, mime in [('index.html','text/html'),('style.css','text/css'),('app.js','text/javascript'),('catch.js','text/javascript'),('map.js','text/javascript'),('rh-game.html','text/html'),('proof.js','text/javascript'),
                   ('units.json','application/json'),('statement.json','application/json')]:
    assets['/' if name == 'index.html' else '/' + name] = dict(body=(dist/name).read_text(encoding='utf-8'), type=mime+'; charset=utf-8')
assets['/config.js'] = dict(body='const atlasConfig = ' + json.dumps({'repo': repo}) + ';\n', type='text/javascript; charset=utf-8')
assets['/reviews.json'] = dict(body=(server / 'reviews.json').read_text(encoding='utf-8'), type='application/json; charset=utf-8')
assets['/build-report.json'] = dict(body=(root / 'data' / 'build-report.json').read_text(encoding='utf-8'), type='application/json; charset=utf-8')
assets['/out-for-review.json'] = dict(body=(root / 'data' / 'out-for-review.json').read_text(encoding='utf-8'), type='application/json; charset=utf-8')
proof = json.loads(assets['/proof.js']['body'].split(' = ',1)[1].strip().removesuffix(';'))
evidence = dist / 'lean-evidence.json'
if evidence.exists():
    body = evidence.read_text(encoding='utf-8')
    report = json.loads(body)
    if report.get('proofDigest') != sha256((dist / 'proof.js').read_bytes().replace(b'\r\n', b'\n')).hexdigest():
        raise SystemExit('Lean evidence is for an older proof map. Regenerate it before packaging.')
else:
    body = '{"tasks":{}}'
assets['/lean-evidence.json'] = dict(body=body, type='application/json; charset=utf-8')
module = (root/'scripts'/'worker.mjs').read_text(encoding='utf-8').split('\n',1)[1]
module = 'const assets = '+json.dumps(assets)+';\nconst proof = '+json.dumps(proof)+';\nconst revision = "72fead102f663d5c7a407964a13dc0cf9d977207";\nconst mapVersion = "review-2";\n'+module
(server/'index.js').write_text(module,encoding='utf-8')
