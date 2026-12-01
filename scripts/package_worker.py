from pathlib import Path
from hashlib import sha256
import json

root = Path(__file__).resolve().parent.parent
dist = root / 'dist'
server = dist / 'server'
server.mkdir(exist_ok=True)
assets = {}
for name, mime in [('index.html','text/html'),('style.css','text/css'),('app.js','text/javascript'),('proof.js','text/javascript')]:
    assets['/' if name == 'index.html' else '/' + name] = dict(body=(dist/name).read_text(encoding='utf-8'), type=mime+'; charset=utf-8')
proof = json.loads(assets['/proof.js']['body'].split(' = ',1)[1].strip().removesuffix(';'))
evidence = dist / 'lean-evidence.json'
if evidence.exists():
    body = evidence.read_text(encoding='utf-8')
    report = json.loads(body)
    if report.get('proofDigest') != sha256((dist / 'proof.js').read_bytes()).hexdigest():
        raise SystemExit('Lean evidence is for an older proof map. Regenerate it before packaging.')
else:
    body = '{"tasks":{}}'
assets['/lean-evidence.json'] = dict(body=body, type='application/json; charset=utf-8')
module = (root/'scripts'/'worker.mjs').read_text(encoding='utf-8').split('\n',1)[1]
module = 'const assets = '+json.dumps(assets)+';\nconst proof = '+json.dumps(proof)+';\nconst revision = "72fead102f663d5c7a407964a13dc0cf9d977207";\nconst mapVersion = "review-2";\n'+module
(server/'index.js').write_text(module,encoding='utf-8')
