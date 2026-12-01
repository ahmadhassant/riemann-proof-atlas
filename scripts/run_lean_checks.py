"""Generate reproducible, task-level evidence from the pinned readable Lean edition."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
CHECKOUT = ROOT.parent / 'grh-lean'
PROJECT = CHECKOUT / 'grh'
REVISION = '72fead102f663d5c7a407964a13dc0cf9d977207'
MATHLIB = '56a005855ea17e0b0958f73ec801ae140b0a1679'
LEAN = '4.35.0'
ALLOWED_AXIOMS = {'propext', 'Classical.choice', 'Quot.sound'}


def map_digest(data):
    """Digest of the reading map, independent of line endings (Git may check out CRLF on Windows)."""
    return sha256(data.replace(b'\r\n', b'\n')).hexdigest()


def checked_output(args, cwd):
    return subprocess.check_output(args, cwd=cwd, text=True, encoding='utf-8', errors='replace').strip()


def git(path, *args):
    return checked_output(['git', '-c', f'safe.directory={path.as_posix()}', *args], path)


def check_task(task, lake, directory):
    declaration = task['leanDeclaration']
    source = f"import {task['leanModule']}\n\n#check @{declaration}\n#print axioms {declaration}\n"
    probe = directory / f"{task['id']}.lean"
    probe.write_text(source, encoding='utf-8')
    result = subprocess.run([lake, 'env', 'lean', str(probe)], cwd=PROJECT,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding='utf-8', errors='replace')
    log = result.stdout.strip()
    pattern = re.escape(declaration) + r"' depends on axioms: \[([^\]]*)\]"
    match = re.search(pattern, log, flags=re.DOTALL)
    axioms = sorted(part.strip() for part in match[1].split(',') if part.strip()) if match else []
    axiom_report = match is not None or f"'{declaration}' does not depend on any axioms" in log
    passed = result.returncode == 0 and axiom_report and set(axioms) <= ALLOWED_AXIOMS
    return dict(declaration=declaration, module=task['leanModule'], source=source,
                status='passed' if passed else 'failed', axioms=axioms,
                exitCode=result.returncode, log=log, checkedAt=datetime.now(timezone.utc).isoformat())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lake', default='lake', help='Lake executable from the pinned toolchain')
    parser.add_argument('--build', action='store_true', help='Fetch the Mathlib cache and build before checking')
    parser.add_argument('--task', action='append', help='Run only these task IDs. Default: all tasks')
    args = parser.parse_args()
    if git(CHECKOUT, 'rev-parse', 'HEAD') != REVISION or git(CHECKOUT, 'status', '--porcelain', '--untracked-files=no'):
        parser.error('The proof checkout must be at the pinned commit with clean tracked files.')
    version = checked_output([args.lake, 'env', 'lean', '--version'], PROJECT)
    if not re.search(r'\bversion ' + re.escape(LEAN) + r'(?:,|\s|$)', version):
        parser.error(f'Expected Lean {LEAN}; got {version}')
    if args.build:
        subprocess.run([args.lake, 'exe', 'cache', 'get'], cwd=PROJECT, check=True)
        subprocess.run([args.lake, 'build'], cwd=PROJECT, check=True)
    mathlib = PROJECT / '.lake' / 'packages' / 'mathlib'
    if not mathlib.is_dir() or git(mathlib, 'rev-parse', 'HEAD') != MATHLIB or git(mathlib, 'status', '--porcelain', '--untracked-files=no'):
        parser.error('The pinned Mathlib checkout is missing or modified. Run with --build from a clean checkout.')
    proof = (ROOT / 'dist' / 'proof.js').read_bytes()
    tasks = json.loads(proof.decode('utf-8').split(' = ', 1)[1].strip().removesuffix(';'))
    ids = {task['id'] for task in tasks}
    selected = set(args.task or ids)
    if selected - ids:
        parser.error('Unknown task IDs: ' + ', '.join(sorted(selected - ids)))
    output = ROOT / 'dist' / 'lean-evidence.json'
    metadata = dict(revision=REVISION, mathlib=MATHLIB, lean=version, proofDigest=map_digest(proof))
    report = dict(**metadata, tasks={})
    if output.exists():
        previous = json.loads(output.read_text(encoding='utf-8'))
        if all(previous.get(key) == value for key, value in metadata.items()):
            report['tasks'].update(previous['tasks'])
    with tempfile.TemporaryDirectory(prefix='atlas-lean-', dir=ROOT) as temp:
        for task in tasks:
            if task['id'] in selected:
                record = check_task(task, args.lake, Path(temp))
                report['tasks'][task['id']] = record
                print(f"{task['id']}: {record['status']}", flush=True)
    temporary = output.with_suffix('.tmp')
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(output)
    return int(any(report['tasks'][id]['status'] != 'passed' for id in selected))


if __name__ == '__main__':
    raise SystemExit(main())
