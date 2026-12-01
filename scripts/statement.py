"""Build dist/statement.json: the pilot review unit `statement`.

It quotes, verbatim from the pinned sources, Mathlib's formal Riemann hypothesis and the Mathlib
facts that tie `riemannZeta` to the classical zeta function, together with the headline theorem
that proves it. An analytic number theorist assesses whether the formal statement corresponds to
classical RH and records the assessment as a signed review note (name and affiliation).
"""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ROOT.parent / 'grh-lean' / 'grh'
MATHLIB = PROJECT / '.lake' / 'packages' / 'mathlib'
PROOF_REV = '72fead102f663d5c7a407964a13dc0cf9d977207'
MATHLIB_REV = '56a005855ea17e0b0958f73ec801ae140b0a1679'
ZETA = 'Mathlib/NumberTheory/LSeries/RiemannZeta.lean'

QUOTES = [
    ('mathlib', ZETA, 'def RiemannHypothesis', 'The formal statement'),
    ('mathlib', ZETA, 'def riemannZeta', 'Definition of the zeta function used'),
    ('mathlib', ZETA, 'theorem differentiableAt_riemannZeta', 'It is complex-differentiable away from s = 1'),
    ('mathlib', ZETA, 'theorem zeta_eq_tsum_one_div_nat_cpow', 'It is the Dirichlet series for Re s > 1'),
    ('mathlib', ZETA, 'theorem riemannZeta_neg_two_mul_nat_add_one', 'The trivial zeros excluded by the statement'),
    ('proof', 'src/Main.lean', 'theorem riemannHypothesis', 'The headline theorem of the proof'),
]


def quote(text, head):
    """The declaration starting with `head` with its doc comment: a definition in full, a theorem
    up to its `:=` (the proof is elided)."""
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith(head + ' ') or l.startswith(head + ':') or l == head)
    first, j = start, start
    while j > 0 and lines[j - 1].strip():        # contiguous lines above: doc comment, attributes
        j -= 1
        if lines[j].startswith('/--'):
            first = j
            break
    end = start
    if head.startswith('def'):
        while end + 1 < len(lines) and lines[end + 1].strip():
            end += 1
        body = lines[first:end + 1]
    else:
        while ':=' not in lines[end]:
            end += 1
        body = lines[first:end + 1]
        body[-1] = body[-1].split(':=')[0].rstrip() + ' := …'
    return '\n'.join(body), start + 1


def build():
    items = []
    for where, path, head, role in QUOTES:
        base, rev, url = ((MATHLIB, MATHLIB_REV, 'https://github.com/leanprover-community/mathlib4/blob/')
                          if where == 'mathlib' else (PROJECT, PROOF_REV, 'https://github.com/lsernau/grh-lean/blob/'))
        text, line = quote((base / path).read_text(encoding='utf-8'), head)
        prefix = '' if where == 'mathlib' else 'grh/'
        items.append(dict(role=role, source=where, file=path, line=line, text=text,
                          url=f'{url}{rev}/{prefix}{path}#L{line}'))
    return dict(
        id='statement', title='Does the formal statement say RH?', mathlibRevision=MATHLIB_REV, proofRevision=PROOF_REV,
        quotes=items,
        task=('Assess whether Mathlib’s RiemannHypothesis, read with the definitions quoted here, is equivalent to the '
              'classical Riemann hypothesis: every non-trivial zero of the Riemann zeta function has real part 1/2. '
              'Check the treatment of the pole at s = 1 (Mathlib assigns riemannZeta 1 a finite value), the excluded '
              'trivial zeros −2, −4, …, and that riemannZeta is the analytic continuation of the Dirichlet series. '
              'Record your conclusion as a signed review note: give your name and affiliation in the form.'),
        reviewers='An analytic number theorist. Pilot unit: signed review note required.')


if __name__ == '__main__':
    data = build()
    (ROOT / 'dist' / 'statement.json').write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    for q in data['quotes']:
        print(f"--- {q['role']} ({q['file']}:{q['line']})\n{q['text']}\n")
