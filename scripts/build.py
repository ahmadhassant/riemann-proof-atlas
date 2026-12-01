from pathlib import Path
import json
import re

root = Path(__file__).resolve().parent.parent
src = root.parent / 'grh-lean' / 'grh' / 'src'
revision = '72fead102f663d5c7a407964a13dc0cf9d977207'
nodes = [
 ('rh','Riemann hypothesis','Main','riemannHypothesis',['reduction'],'Every nontrivial zero of ζ has real part 1/2. Apply the right-half-plane nonvanishing theorem to ζ, then reflect zeros across the critical line using the functional equation.','Check the treatment of the pole, trivial zeros, and reflection.'),
 ('reduction','Exclude zeros off the line','New/Reduction/OneSidedBound','grh',['landau','twists','prime'],'Given a proposed zero, choose a rectangle containing it and select an auxiliary quadratic character whose twists avoid that rectangle. Keep that character fixed while taking the prime-sum limit.','Check the order of quantifiers and the modulus enlargement for a given Dirichlet character.'),
 ('landau','Landau’s positivity argument','New/Reduction/Zeros/Criterion','New.LFunction_ne_zero_of_primeRemainder_le',[],'A one-sided bound makes the difference between a power function and the remainder nonnegative on a tail. Landau’s theorem puts any first Mellin singularity on the real axis. There, the residue sign rules out a pole. Inside the chosen rectangle a zero of an untwisted function would still give a pole.','Check the Mellin transform, the removable singularity at 1, and the signs at real zeros.'),
 ('twists','Choose a zero-free family of twists','Lib/Analytic/QuadraticTwist','exists_entireL_quadTwist_ne_zero',[],'A zero-density estimate excludes too few primes to exhaust the admissible residue class. Take the union of the exceptional sets over the finitely many characters of the fixed modulus.','Check the density estimate, primitivity, and the treatment of missing Euler factors.'),
 ('prime','Bound the inert-prime remainder','New/Reduction/OneSidedBound','eventually_primeRemainder_le_rpow',['determinant'],'The determinant comparison bounds the weighted error. Use the classical prime number theorem at the much larger second cutoff, and take about √x theta lifts to obtain the exponent −1/2 + ε.','Check the parameter hierarchy, the loss in the exponent, and passage to real cutoffs.'),
 ('determinant','Compare one Gram determinant','New/Reduction/MainInequality','star_inequality',['short','span','long'],'The upper estimate uses short vectors, their index, and enough independent images. The lower estimate bounds the corrected covolume against the same main term. Subtract and divide by the surviving dimension proportion.','Check that the two sides refer to the same lattice and normalization, and reconcile the error budgets.'),
 ('short','A · Construct short forms','New/Reduction/ShortAndEnough','span_short_integralRamified_eq_top',['index'],'The seesaw identity gives a computable lift. Compare its size at infinite places with divisibility forced by CM at inert primes.','Check the normalization and exact source and target of the lift. The exposition here is an outline.'),
 ('index','A · Bound the index','New/Reduction/ShortAndEnough','indexLe_normalizedPoincare',[],'The normalized images have controlled local denominators. Bound the index required to make a family integral across the selected translates.','Check the local colength bound and its sum over primes.'),
 ('span','B · Find enough independent forms','New/Reduction/ShortAndEnough','enough_forms',[],'A second-moment estimate controls translated Poincaré images and produces a family spanning a fixed positive fraction of the target.','Check the moment estimate and dimension threshold used in the comparison.'),
 ('long','C · Bound the determinant below','New/Determinant/Twist/LongForms','integral_forms_long',[],'Apply the product formula with local twists. The determinant ratios and the local denominator bounds control the total loss.','Check the local twist choices, comparison of determinants, and dependence on Hecke L-values and Euler systems.'),
]

extensions = [
 ('density','Count exceptional twists','Lib/Analytic/QuadraticTwist','zero_density_quadTwist',[], 'Bound the set of bad quadratic twists.', 'Check the zero detector and averaged theta-series estimates.'),
 ('index-local','Control local colength','New/Reduction/ShortAndEnough','indexLe_of_mem_image_normalizedPoincare',[], 'Control local denominators for the normalized map.', 'Check the hypotheses for integral source forms and the local bounds.'),
 ('spanning','Bound the rank of translated images','New/Reduction/ShortAndEnough','exists_le_finrank_iSup_range_normalizedPoincare',[], 'Use the spreading estimate to control the dimension of a sum of ranges.', 'Check the second moment and compare the ranks.'),
 ('ratio','Bound the height of the chain ratio','New/Determinant/Twist/LongForms','heightLe_chainDeterminant_one_div',['single-lift','chain-ratio'], 'Compare twisted and untwisted determinants along the chain.', 'Check the transfer identities and the accumulation of losses.'),
 ('single-lift','Bound the determinant ratio of one lift','New/Determinant/Twist/LongForms','exists_hasSmallRatios_heightLe_liftDeterminant_div',[], 'Select compatible twists with controlled local denominators.', 'Check the denominator budget and the dependency on Euler systems.'),
 ('chain-ratio','Decompose the chain determinant ratio','New/Determinant/Twist/LongForms','exists_chainDeterminant_one_div_eq',[], 'Express the chain ratio via individual ratios and transfer factors.', 'Check all nonvanishing and normalization conditions.'),
]
extra_edges = {'twists':['density'], 'index':['index-local'], 'span':['spanning'], 'long':['ratio']}
data = []
for key, title, file, name, deps, sketch, task in nodes + extensions:
    path = file + '.lean'
    source = (src / path).read_text(encoding='utf-8')
    start = re.search(r'^(?:theorem|lemma) ' + re.escape(name) + r'(?=\s|:)', source, re.M)
    if start is None:
        raise ValueError(name)
    signature = source[start.start():].split(':= by', 1)[0] if key != 'rh' else source[start.start():].split(' := ', 1)[0]
    line = source.count('\n', 0, start.start()) + 1
    children = deps + extra_edges.get(key, [])
    namespace = ''
    if file in ('New/Reduction/ShortAndEnough', 'New/Determinant/Twist/LongForms'):
        namespace = 'New.Data.'
    elif file != 'Main' and not name.startswith('New.'):
        namespace = 'New.'
    data.append(dict(id=key,title=title,name=name,deps=children,sketch=sketch,task=task,signature=signature.strip(),
        leanModule=file.replace('/', '.'), leanDeclaration=namespace + name,
        round=1 if any(row[0] == key for row in nodes) else 2,
        mappingPending=not children,
        source=f'https://github.com/lsernau/grh-lean/blob/{revision}/grh/src/{path}#L{line}'))
(root/'dist'/'proof.js').write_text('const proof = ' + json.dumps(data, ensure_ascii=False, indent=2) + ';\n',encoding='utf-8')

