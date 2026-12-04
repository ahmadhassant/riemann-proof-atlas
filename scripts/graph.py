"""Turn the raw Lean dependency graph into review units.

Input:  dist/graph/depgraph.jsonl (from lean/DepGraph.lean) and dist/proof.js (the atlas map).
Output: dist/graph/declarations.json  one node per named declaration, helpers folded in
        dist/units.json               one review unit per source file, with its edges, the
                                      atlas step it serves, and its external (library) inputs
A review unit is a source file of the proof: every file is under 1,500 lines, has a title in
CONTENTS.md, and imports only earlier files, so a reviewer can check it on its own once the
statements it uses from other units are accepted.
"""
from collections import defaultdict, Counter
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ROOT.parent / 'grh-lean' / 'grh'
REVISION = '72fead102f663d5c7a407964a13dc0cf9d977207'
GRAPH = ROOT / 'data'

raw = [json.loads(line) for line in (GRAPH / 'depgraph.jsonl').open(encoding='utf-8')]
by_name = {n['n']: n for n in raw}
project = {n['n']: n for n in raw if not n.get('ext')}

INTERNAL = re.compile(r'^(_|match_\d+$|proof_\d+$|eq_\d+$|eq_def$|eq_unfold$|congr_simp$|_simp|_proof|_auxLemma|_unfold|_sunfold|_cstage|_spec|_rarg|_lambda|_closed)')


def owner(name):
    """The user-facing declaration a compiler-generated helper belongs to."""
    if name.startswith('_private.'):
        # _private.<Module>.0.<decl>
        name = name.split('.0.', 1)[1] if '.0.' in name else name
    parts = name.split('.')
    while len(parts) > 1 and INTERNAL.match(parts[-1]):
        parts.pop()
    base = '.'.join(parts)
    return base if base in project or base in by_name else name


decl_refs = defaultdict(set)
decl_ext = defaultdict(set)
decl_module = {}
decl_line = {}
for n in project.values():
    o = owner(n['n'])
    if o not in project and o in by_name:
        continue    # an equation lemma of an external (Mathlib) constant, generated on first use
    decl_module.setdefault(o, project[o]['m'] if o in project else n['m'])
    if not n.get('aux') and n.get('line'):
        decl_line[o] = n['line']
    for r in n['refs']:
        if r in project:
            ro = owner(r)
            if ro not in project and ro in by_name:
                decl_ext[o].add(ro)
            elif ro != o:
                decl_refs[o].add(ro)
        elif r in by_name:
            decl_ext[o].add(r)
for o in decl_module:
    decl_refs.setdefault(o, set())

# Atlas steps: assign every declaration to the most specific step that reaches it.
proof = json.loads((ROOT / 'dist' / 'proof.js').read_text(encoding='utf-8').split(' = ', 1)[1].strip().removesuffix(';'))


def reach(start):
    seen, stack = set(), [start]
    while stack:
        x = stack.pop()
        if x in seen:
            continue
        seen.add(x)
        stack.extend(decl_refs.get(x, ()))
    return seen


reaches = {t['id']: reach(t['leanDeclaration']) for t in proof}
t_decl = {t['id']: t['leanDeclaration'] for t in proof}
for t in proof:
    if t['leanDeclaration'] not in decl_module:
        raise SystemExit(f"atlas declaration missing from graph: {t['leanDeclaration']}")
step_of = {}
for d in decl_module:
    candidates = [k for k, s in reaches.items() if d in s]
    minimal = [k for k in candidates
               if not any(j != k and t_decl[j] in reaches[k] for j in candidates)]
    step_of[d] = minimal[0] if len(minimal) == 1 else ('shared' if minimal else 'rh')

# Titles and sizes from CONTENTS.md.
titles = {}
for m in re.finditer(r'^- `([^`]+)` \((\d+)\): (.*)$', (PROJECT / 'CONTENTS.md').read_text(encoding='utf-8'), re.M):
    titles[m[1].replace('/', '.')] = (m[3].strip(), int(m[2]))
titles.setdefault('Main', ('The five headline theorems: RH and GRH for Dirichlet L-functions', 0))
titles.setdefault('Statements', ('The theorem statements in Mathlib’s terms: read these to see what is proved', 0))

modules = sorted({decl_module[d] for d in decl_module})

# Coverage sets: every file a step's declaration reaches in the compiled graph. A step can only
# be verified when all of these files are, whichever step a file is displayed under.
step_files = {k: sorted({decl_module[d] for d in s}) for k, s in reaches.items()}
# Reading-map links are checked against the graph. A link without a Lean dependency path is an
# exposition link: it is shown, but does not count toward the parent's coverage.
step_meta = {}
for t in proof:
    step_meta[t['id']] = dict(
        files=step_files[t['id']],
        deps={c: t_decl[c] in reaches[t['id']] for c in t['deps']})
unit_decls = defaultdict(list)
for d, m in decl_module.items():
    unit_decls[m].append(d)
units = []
for m in modules:
    decls = unit_decls[m]
    uses, used_by_decl, ext = Counter(), set(), set()
    for d in decls:
        for r in decl_refs[d]:
            if decl_module[r] != m:
                uses[decl_module[r]] += 1
        ext |= decl_ext[d]
    steps = Counter('rh' if m in ('Main', 'Statements') else step_of[d] for d in decls)
    path = 'src/' + m.replace('.', '/') + '.lean'
    file = PROJECT / path
    title, code_lines = titles.get(m, ('', 0))
    units.append(dict(
        id=m, title=title, codeLines=code_lines,
        lines=sum(1 for _ in file.open(encoding='utf-8')) if file.exists() else 0,
        primaryStep=steps.most_common(1)[0][0],
        reachedBy=sorted(k for k in reaches if m in step_files[k]),
        declarations=len(decls),
        uses=sorted(uses),
        externalInputs=len(ext),
        source=f'https://github.com/lsernau/grh-lean/blob/{REVISION}/grh/{path}'))
used_by = defaultdict(list)
for u in units:
    for v in u['uses']:
        used_by[v].append(u['id'])
for u in units:
    u['usedBy'] = sorted(used_by[u['id']])

all_files = sorted(p.relative_to(PROJECT / 'src').with_suffix('').as_posix().replace('/', '.')
                   for p in (PROJECT / 'src').rglob('*.lean'))
unused = [f for f in all_files if f not in set(modules)]
summary = dict(revision=REVISION, roots=['riemannHypothesis'], units=len(units),
               declarations=len(decl_module), rawProjectNodes=len(project),
               externalLeaves=sum(1 for n in raw if n.get('ext')),
               edges=sum(len(v) for v in decl_refs.values()), unusedFiles=unused,
               byStep=dict(Counter(u['primaryStep'] for u in units)),
               expositionLinks=sorted(f'{k}->{c}' for k, v in step_meta.items() for c, ok in v['deps'].items() if not ok),
               multiStepFiles=sum(1 for u in units if len(u['reachedBy']) > 1))
(GRAPH / 'declarations.json').write_text(json.dumps(
    {d: dict(module=decl_module[d], line=decl_line.get(d), step=step_of[d], uses=sorted(decl_refs[d]))
     for d in sorted(decl_module)}, ensure_ascii=False) + '\n', encoding='utf-8')
(ROOT / 'dist' / 'units.json').write_text(json.dumps(dict(summary=summary, steps=step_meta, units=units), ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
print(json.dumps(summary, indent=1))
