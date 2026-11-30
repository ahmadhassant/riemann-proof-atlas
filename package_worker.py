from pathlib import Path
import json

root = Path(__file__).resolve().parent
dist = root / 'dist'
server = dist / 'server'
server.mkdir(exist_ok=True)
assets = {}
for name, mime in [('index.html','text/html'),('style.css','text/css'),('app.js','text/javascript'),('proof.js','text/javascript')]:
    assets['/' if name == 'index.html' else '/' + name] = dict(body=(dist/name).read_text(encoding='utf-8'), type=mime+'; charset=utf-8')
proof = json.loads(assets['/proof.js']['body'].split(' = ',1)[1].strip().removesuffix(';'))
module = (root/'worker.mjs').read_text(encoding='utf-8').split('\n',1)[1]
module = 'const assets = '+json.dumps(assets)+';\nconst proof = '+json.dumps(proof)+';\nconst revision = "72fead102f663d5c7a407964a13dc0cf9d977207";\nconst mapVersion = "review-2";\n'+module
(server/'index.js').write_text(module,encoding='utf-8')
