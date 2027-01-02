// Riemann Proof Atlas: static site for GitHub Pages.
// Data: proof.js (the reading map), units.json (one review unit per Lean file, from the
// dependency graph), reviews.json (the review register built from reviews/*.json),
// lean-evidence.json and build-report.json (the Lean build and axiom checks).
const steps = new Map(proof.map(n => [n.id, n]));
const view = document.querySelector('#step');
const search = document.querySelector('#search');
const filter = document.querySelector('#filter');
const repo = (typeof atlasConfig === 'object' && /^[\w.-]+\/[\w.-]+$/.test(atlasConfig.repo) && !atlasConfig.repo.startsWith('OWNER/')) ? atlasConfig.repo : null;
let units = new Map(), unitList = [], summary = {}, register = {records: [], requiredApprovals: 2, coverage: null};
let leanEvidence, buildReport, statement, certificate;
// Units out with reviewers (scripts/out_for_review.py): a date, how many people have joined, and
// how many reviewed or agreed to review each unit, those already in the register included. Null when it could not be loaded.
let outFile = null, directory = null;
// Set once the downloads have settled; `failed` names the files that could not be loaded.
let loaded = false;
const failed = new Set();

const CONTACT = 'hasanat@mutah.edu.jo';
const STATEMENT_TITLE = 'Pilot · Does the formal statement say RH?';
// Plain-mathematics notes (docs/notes/<unit>.pdf). Each explains one unit without Lean and
// ends with the questions a reviewer answers. Add a unit here when its note is published.
const NOTES = new Set(['statement', 'New.Main', 'Lib.Analytic.Landau', 'Lib.Analytic.EntireLFunction',
  'Lib.Analytic.ZeroSymmetry', 'Lib.Analytic.DirichletTheta', 'Lib.Analytic.PolyaVinogradov',
  'Lib.Analytic.PrimeNumberTheorem.LFunctionGrowth', 'Lib.Analytic.PrimeNumberTheorem.Tauberian',
  'Lib.Analytic.PrimeNumberTheorem.ZeroFreeRegion', 'Lib.ClassField.Global.Chebotarev',
  'Lib.General.Analysis.MeanValueAndTaylor', 'Lib.General.LinearAlgebra.GramDeterminant',
  'Lib.General.LinearAlgebra.MatrixNormBounds', 'Lib.General.LinearAlgebra.MatrixPolynomials', 'Lib.General.Measure.FibreMeasure',
  'Lib.General.Measure.IdempotentKernel']);
const noteUrl = id => `docs/notes/${encodeURIComponent(id)}.pdf`;
// How the unit notes were written. The full statement is on the About and Volunteer pages; wherever notes are
// offered, a short form links to it. Keep one wording, so that the pages never say different things.
const NOTE_ORIGIN = 'The unit notes were made in two ways. The earlier ones were drafted by Claude (Anthropic) directly from the Lean source, ' +
  'and many of them, but not all, were also compared with the source by a second AI tool, Codex (OpenAI). ' +
  'In the newer ones, a program with fixed rules and no AI writes the definitions and statements from the Lean source, Claude drafts the rest, and Codex compares the note with the source. ' +
  'The project lead, a computer scientist, looks through all the notes for anything unusual, in some cases only after they were sent, but does not check the mathematics. ' +
  'None of this replaces a human check: the mathematics of the notes is for the reviewers to check, so please read them critically.';
const noteOrigin = () => el('p', {className: 'small'}, 'Claude, an AI system, drafted the earlier notes from the Lean source. In the newer ones, a program without AI writes the statements and Claude drafts the rest. The mathematics is for the reviewers to check. ',
  el('a', {href: '#about', textContent: 'How the notes were written'}));
const CREDIT = 'Every review is credited by name in the Atlas’s public register, and reviewers who complete two units are invited to co-author the results paper.';

// Status keys and their colours. A step's status combines its own reviews with those of
// everything it depends on, so a step whose files have reviews but which has none of its own
// is "prerequisites partly reviewed", never "review recorded".
const legend = {waiting: 'Awaiting direct review', prereq: 'Prerequisites partly reviewed', partial: 'Direct review recorded', gap: 'Open gap', covered: 'Review threshold met'};
const plural = (n, word) => `${n.toLocaleString()} ${word}${n === 1 ? '' : 's'}`;
const route = () => {
  let hash = location.hash.slice(1);
  try { hash = decodeURIComponent(hash); } catch { /* malformed escape: use the raw fragment */ }
  if (hash.startsWith('unit/')) return {kind: 'unit', id: hash.slice(5)};
  if (hash === 'library' || hash.startsWith('library/')) return {kind: 'library', id: hash.slice(8)};
  if (hash === 'about') return {kind: 'about'};
  if (hash === 'statement') return {kind: 'statement'};
  if (hash === 'reviewers') return {kind: hash};
  if (hash === 'volunteer') return {kind: 'volunteer'};
  if (hash === 'catch' || hash === 'map') return {kind: hash};
  return {kind: 'step', id: steps.has(hash) ? hash : 'rh'};
};
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter(c => c !== null && c !== undefined));
  return node;
};
const reviewUrl = target => `https://github.com/${repo}/issues/new?template=review.yml&labels=review&title=${encodeURIComponent('Review: ' + target)}&target=${encodeURIComponent(target)}`;
const mailto = (subject, body) => `mailto:${CONTACT}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
const volunteerMail = () => mailto('Volunteer as an Atlas reviewer',
  'Name:\nAffiliation:\nAreas of mathematics I work in:\nA unit I would like to review (optional):\n');
const folderOf = id => id.split('.').slice(0, 2).join('.');
const stepTitle = id => steps.get(id)?.title || id;

// ---- Coverage -------------------------------------------------------------------------
// Coverage is computed by scripts/reviews.py and shipped in reviews.json; the site only shows it.
const empty = {units: {}, steps: {}, library: 'waiting', openGaps: [], approvals: {}};
let stepMeta = {};
function coverage() {
  const c = register.coverage || empty;
  const byStep = new Map();
  for (const u of unitList) {
    if (!byStep.has(u.primaryStep)) byStep.set(u.primaryStep, []);
    byStep.get(u.primaryStep).push(u.id);
  }
  const direct = new Map();
  for (const r of register.records) direct.set(r.target, (direct.get(r.target) || 0) + 1);
  return {openGaps: register.records.filter(r => (c.openGaps || []).includes(r.id)),
    unitStatus: new Map(Object.entries(c.units || {})), stepStatus: new Map(Object.entries(c.steps || {})),
    byStep, library: c.library, approvals: c.approvals || {}, statement: c.statement || 'waiting', direct};
}
let cov = coverage();
const registerReady = () => loaded && !failed.has('reviews.json') && !!register.coverage;
const approvalsOf = target => cov.approvals[target] || 0;
const approvalText = target => `${approvalsOf(target)}/${register.requiredApprovals} approvals`;

// How many people have reviewed a target or agreed to, and how many of them have yet to report.
// A review that reaches the register leaves the second number at once.
const reportedOn = id => new Set(register.records.filter(r => r.target === id).map(r => r.onBehalfOf || r.reviewer)).size;
const reviewersOf = id => Math.max(outFile?.reviewers[id] || 0, reportedOn(id));
const stillToReport = id => reviewersOf(id) - reportedOn(id);
const outForReview = id => stillToReport(id) > 0 && unitState(id)?.key !== 'covered';

// The status shown for a target: {key, text}, or null while the register is unavailable.
// Units (files) and the statement have no prerequisites, so their status is their own.
function unitState(id) {
  if (!registerReady()) return null;
  const s = id === 'statement' ? cov.statement : cov.unitStatus.get(id) || 'waiting';
  if (s === 'gap') return {key: 'gap', text: `Open gap reported · ${approvalText(id)}`};
  if (s === 'covered') return {key: 'covered', text: `Review threshold met · ${approvalText(id)}`};
  if (s === 'partial') return {key: 'partial', text: `Direct review recorded · ${approvalText(id)}`};
  return {key: 'waiting', text: `${stillToReport(id) > 0 ? 'Out for review' : 'Awaiting first review'} · ${approvalText(id)}`};
}
// Steps: the register's status combines the step with everything below it. Only reviews of
// the step itself count as a direct review.
function stepState(id) {
  if (!registerReady()) return null;
  const s = cov.stepStatus.get(id) || 'waiting';
  const own = cov.direct.get(id) || 0;
  const ownGap = cov.openGaps.some(g => g.target === id);
  if (s === 'gap') return {key: 'gap', text: ownGap ? 'Open gap' : 'Open gap in a prerequisite'};
  if (s === 'covered') return {key: 'covered', text: 'Review threshold met'};
  if (own) return {key: 'partial', text: `Direct review recorded · ${approvalText(id)}`};
  if (s === 'partial') return {key: 'prereq', text: 'Prerequisites partly reviewed', long: 'Awaiting direct review · prerequisites partly reviewed'};
  return {key: 'waiting', text: 'Awaiting direct review'};
}
function libraryState() {
  if (!registerReady()) return null;
  const files = cov.byStep.get('shared') || [];
  const reviewed = files.filter(id => (cov.unitStatus.get(id) || 'waiting') !== 'waiting').length;
  if (cov.library === 'gap') return {key: 'gap', text: 'Open gap in a file'};
  if (cov.library === 'covered') return {key: 'covered', text: 'Review threshold met'};
  if (reviewed) return {key: 'prereq', text: `${reviewed} of ${plural(files.length, 'file')} reviewed`};
  return {key: 'waiting', text: 'Awaiting review'};
}

// ---- Navigation -----------------------------------------------------------------------
function badge(state) {
  return state ? el('span', {className: 'branch-status', textContent: state.text}) : null;
}
function stepLink(id) {
  const a = el('a', {href: '#' + id, textContent: stepTitle(id)}, badge(stepState(id)));
  const r = route();
  if (r.kind === 'step' && r.id === id) a.setAttribute('aria-current', 'page');
  return a;
}
function stepList(ids, nested) {
  const ul = el('ul');
  for (const id of ids) {
    const li = el('li', {className: 'branch'}, stepLink(id));
    li.dataset.status = stepState(id)?.key || '';
    if (nested && steps.get(id).deps.length) li.append(stepList(steps.get(id).deps, true));
    ul.append(li);
  }
  return ul;
}
function unitLink(id) {
  const u = units.get(id);
  const state = unitState(id);
  const li = el('li', {className: 'unit'}, el('a', {href: '#unit/' + encodeURIComponent(id)},
    el('code', {textContent: id}), u?.title ? ' · ' + u.title : '',
    NOTES.has(id) ? el('span', {className: 'has-note', textContent: ' · note available'}) : null, badge(state)));
  li.dataset.status = state?.key || '';
  return li;
}
function statementLink() {
  const state = unitState('statement');
  const li = el('li', {className: 'branch'}, el('a', {href: '#statement', textContent: STATEMENT_TITLE}, badge(state)));
  li.dataset.status = state?.key || '';
  return li;
}
// Search results and filters are shown a page at a time, with a count, so nothing is hidden silently.
const PAGE = 60;
let shown = PAGE, lastQuery = null;
const filters = {
  all: () => true,
  first: id => reviewersOf(id) === 0 && cov.unitStatus.get(id) !== 'gap' && !(id === 'statement' && cov.statement === 'gap'),
  second: id => reviewersOf(id) > 0 && reviewersOf(id) < register.requiredApprovals,
  note: id => NOTES.has(id),
};
function tree() {
  const query = search.value.toLowerCase().trim();
  const mode = filters[filter?.value] ? filter.value : 'all';
  const nav = document.querySelector('#tree');
  if (query + '|' + mode !== lastQuery) { shown = PAGE; lastQuery = query + '|' + mode; }
  if (!query && mode === 'all') {
    const top = stepList(['rh'], true);
    top.prepend(statementLink());
    const libState = libraryState();
    const lib = el('li', {className: 'branch'}, el('a', {href: '#library', textContent: `Shared library (${plural((cov.byStep.get('shared') || []).length, 'file')})`}, badge(libState)));
    lib.dataset.status = libState?.key || '';
    top.append(lib);
    nav.replaceChildren(top);
    return;
  }
  if ((mode === 'first' || mode === 'second') && !registerReady()) {
    nav.replaceChildren(el('p', {className: 'small', textContent: loaded ? 'The review register could not be loaded, so this filter is unavailable. Reload the page to try again.' : 'Loading the review register…'}));
    return;
  }
  const keep = filters[mode];
  const matches = (...texts) => !query || texts.some(v => String(v || '').toLowerCase().includes(query));
  const statementHit = keep('statement') && matches(STATEMENT_TITLE, 'statement', 'RiemannHypothesis', 'riemannZeta', 'pilot');
  const stepHits = proof.filter(n => mode !== 'note' && keep(n.id) && matches(n.title, n.name, n.signature));
  const allUnits = unitList.filter(u => keep(u.id) && matches(u.id, u.title));
  const unitHits = allUnits.slice(0, shown);
  const total = allUnits.length + stepHits.length + (statementHit ? 1 : 0);
  const head = el('p', {className: 'small result-count', textContent: total
    ? `${plural(total, 'result')}` + (allUnits.length > unitHits.length ? `. Showing the first ${unitHits.length.toLocaleString()} of ${plural(allUnits.length, 'file')}.` : '.')
    : (unitList.length || loaded ? 'Nothing matches.' : 'Loading the list of files…')});
  const rest = allUnits.length - unitHits.length;
  const more = rest > 0 ? el('button', {type: 'button', className: 'more',
    textContent: `Show ${Math.min(PAGE, rest)} more (${rest.toLocaleString()} not shown yet)`,
    onclick: () => { shown += PAGE; tree(); }}) : null;
  nav.replaceChildren(head, mode === 'note' ? noteOrigin() : '',
    statementHit || stepHits.length ? (() => { const ul = stepList(stepHits.map(n => n.id), false); if (statementHit) ul.prepend(statementLink()); return ul; })() : '',
    unitHits.length ? el('ul', {}, ...unitHits.map(u => unitLink(u.id))) : '',
    more || '');
}
// Two bars on one scale (all review units), so a unit that is only out for review can never be
// read as an approved one.
function progressBars() {
  const targets = ['statement', ...unitList.map(u => u.id)];
  const bar = (label, n, kind) => el('div', {className: 'progress-row'},
    el('p', {className: 'small'}, el('strong', {textContent: label}), ` · ${n.toLocaleString()} of ${targets.length} units`),
    el('div', {className: `progress ${kind}`}, el('span', {style: `width:${(100 * n / targets.length).toFixed(2)}%${n ? ';min-width:3px' : ''}`})));
  const met = targets.filter(id => unitState(id)?.key === 'covered').length;
  const people = outFile?.people;
  const rows = [people ? el('p', {}, el('a', {href: '#reviewers', className: 'volunteer-link', textContent: `${plural(people, 'reviewer')} ${people === 1 ? 'has' : 'have'} joined so far`}),
    ', each with a review returned or agreed.') : '', bar('Review threshold met', met, 'met')];
  if (outFile) {
    const asOf = new Date(outFile.asOf + 'T12:00:00Z').toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
    const out = targets.filter(outForReview);
    const usual = out.filter(id => reviewersOf(id) >= 2).length > out.length / 2 ? ', usually two or more people to a unit' : '';
    const needSecond = targets.filter(filters.second).length;
    const open = targets.filter(filters.first).length;
    rows.push(bar('Out for review, result pending', out.length, 'out'),
      el('p', {className: 'small', textContent: `${plural(out.length, 'unit')} ${out.length === 1 ? 'is' : 'are'} with these reviewers now${usual} (as of ${asOf}). ` +
        `${plural(open, 'unit')} ${open === 1 ? 'has' : 'have'} no reviewer yet` + (needSecond ? `, and ${plural(needSecond, 'unit')} ${needSecond === 1 ? 'has' : 'have'} only one.` : '.')}),
      route().kind === 'volunteer' ? '' : el('p', {className: 'small'}, el('a', {href: '#map', textContent: 'See the map of all units'}), ' · ', el('a', {href: '#volunteer', textContent: 'Choose a unit to review'})));
  }
  return el('div', {}, ...rows);
}
function dashboard() {
  const box = document.querySelector('#coverage');
  if (!unitList.length) {
    box.replaceChildren(loaded ? el('p', {className: 'small', textContent: 'The list of files could not be loaded. Reload the page to try again.'}) : '');
    return;
  }
  if (!registerReady()) {
    box.replaceChildren(el('h3', {textContent: 'Progress'}), el('p', {className: 'small', textContent: loaded
      ? 'The review register (reviews.json) could not be loaded, so review progress is not shown. Reload the page to try again.'
      : 'Loading the review register…'}));
    return;
  }
  const count = s => unitList.filter(u => cov.unitStatus.get(u.id) === s).length;
  const lines = s => unitList.filter(u => cov.unitStatus.get(u.id) === s).reduce((a, u) => a + u.lines, 0);
  const total = unitList.reduce((a, u) => a + u.lines, 0);
  const allTargets = ['statement', ...unitList.map(u => u.id)];
  const approvedUnits = allTargets.filter(id => approvalsOf(id) > 0).length;
  const approvals = allTargets.reduce((a, id) => a + approvalsOf(id), 0);
  const metUnits = allTargets.filter(id => unitState(id)?.key === 'covered').length;
  box.replaceChildren(
    el('h3', {textContent: 'Progress'}),
    progressBars(),
    el('p', {className: 'small', textContent:
      `${metUnits} of ${allTargets.length} review units meet the review threshold. ${plural(approvals, 'approval')} recorded so far, on ${plural(approvedUnits, 'unit')}. ` +
      `${cov.openGaps.length} open ${cov.openGaps.length === 1 ? 'gap' : 'gaps'}.`}),
    el('p', {className: 'small', textContent:
      `The ${allTargets.length} review units are the ${plural(unitList.length, 'Lean file')} of the proof plus the pilot unit on the formal statement. ` +
      `Among the files, ${count('covered')} meet the threshold (${lines('covered').toLocaleString()} of ${total.toLocaleString()} lines, comments included) and ${count('partial')} have a review in progress. ` +
      `The register requires approvals from ${register.requiredApprovals} different reviewers and no recorded open gap. Each GitHub account counts once, and so does each signed reviewer whose emailed review a maintainer filed.`}),
    summary.unusedFiles?.length ? el('p', {className: 'small', textContent:
      `The proof’s root file imports ${(summary.units + summary.unusedFiles.length).toLocaleString()} files. ${summary.unusedFiles.join(', ')} ${summary.unusedFiles.length === 1 ? 'is' : 'are'} imported but not used by the proof, so ${summary.unusedFiles.length === 1 ? 'it is not a review unit' : 'they are not review units'}.`}) : '',
    register.identitiesVerified ? '' : el('p', {className: 'small', textContent: 'Local preview: reviewer identities have not been checked against GitHub.'}),
    el('p', {className: 'small'}, `${plural(register.records.length, 'review')} recorded · `, el('a', {href: 'reviews.json', textContent: 'download the register (JSON)'})),
    certificate ? el('p', {className: 'small', title: certificate.scope},
      `Audit certificate. ${certificate.status}. ${certificate.statement} The certificate checks coverage and composition, not the mathematics. `,
      el('a', {href: 'certificate.json', textContent: `sha256:${certificate.fingerprint.slice(0, 12)}…`})) : '');
}

const show = (...items) => view.replaceChildren(...items.filter(x => x !== null && x !== undefined && x !== ''));

// ---- Review notes as Markdown ---------------------------------------------------------
// A small, safe subset: paragraphs, bulleted and numbered lists, **bold**, *italic*, `code`
// and http(s) links. Everything is built as DOM nodes and text; nothing is parsed as HTML.
function inline(text) {
  const out = [];
  const re = /\*\*([^*]+)\*\*|`([^`]+)`|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|(?<![\w*])\*([^*\s][^*]*?)\*(?![\w*])|(?<!\w)_([^_\s][^_]*?)_(?!\w)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    if (m[1] !== undefined) out.push(el('strong', {}, ...inline(m[1])));
    else if (m[2] !== undefined) out.push(el('code', {textContent: m[2]}));
    else if (m[3] !== undefined) out.push(el('a', {href: m[4], rel: 'noopener nofollow', textContent: m[3]}));
    else out.push(el('em', {}, ...inline(m[5] ?? m[6])));
    last = re.lastIndex;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}
function markdown(text) {
  const blocks = [];
  for (const block of String(text || '').replace(/\r\n/g, '\n').split(/\n\s*\n/)) {
    const lines = block.split('\n').filter(l => l.trim());
    if (!lines.length) continue;
    const bullet = /^\s*[-*]\s+/, number = /^\s*\d+[.)]\s+/;
    const re = lines.every(l => bullet.test(l)) ? bullet : lines.every(l => number.test(l)) ? number : null;
    if (re) {
      blocks.push(el(re === bullet ? 'ul' : 'ol', {}, ...lines.map(l => el('li', {}, ...inline(l.replace(re, ''))))));
    } else {
      const p = el('p');
      lines.forEach((l, i) => { if (i) p.append(el('br')); p.append(...inline(l.replace(/^#+\s+/, ''))); });
      blocks.push(p);
    }
  }
  return el('div', {className: 'review-notes'}, ...blocks);
}

// ---- Pages ----------------------------------------------------------------------------
function records(target, none) {
  if (!loaded) return el('p', {className: 'small', textContent: 'Loading reviews…'});
  if (!registerReady()) return el('p', {className: 'note', textContent: 'The review register could not be loaded, so reviews are not shown here. Reload the page to try again.'});
  const list = register.records.filter(r => r.target === target);
  if (!list.length) return el('p', {textContent: none || 'No reviews yet. Be the first.'});
  return el('div', {}, ...list.map(r => el('div', {className: 'review'},
    el('p', {className: 'small'}, ...(r.onBehalfOf
        ? [el('strong', {textContent: r.onBehalfOf}), ' (by email, filed by ', el('a', {href: `https://github.com/${r.reviewer}`, textContent: '@' + r.reviewer}), ')']
        : [el('a', {href: `https://github.com/${r.reviewer}`, textContent: '@' + r.reviewer}), r.signature ? ` (${r.signature})` : '']),
      ` · ${r.kind}${r.resolves ? ' of ' + r.resolves : ''} · ${String(r.created).slice(0, 10)} · `,
      repo ? el('a', {href: `https://github.com/${repo}/issues/${r.issue}`, textContent: '#' + r.issue}) : '#' + r.issue,
      cov.openGaps.some(g => g.id === r.id) ? el('strong', {textContent: ' · open'}) : null),
    markdown(r.notes))));
}
// One name for the review form everywhere, matching the reviewer guide.
const REVIEW_BUTTON = 'Write a review';
function emailOption(target) {
  return el('p', {className: 'small'}, 'No GitHub account? Email your signed review to ',
    el('a', {href: mailto(`Atlas review: ${target}`, `Unit: ${target}\nName and affiliation:\n\nReview (answers to the note's questions, or what you checked):\n\nI agree to publication of this review in the Atlas's public register under CC BY 4.0 (yes/no):\n`), textContent: CONTACT}),
    ' and a maintainer files it in the register on your behalf, under your name. ' + CREDIT);
}
function reviewButton(target) {
  if (!repo) return el('div', {}, el('p', {className: 'note', textContent: 'Reviews open once the atlas is published on GitHub.'}), emailOption(target));
  return el('div', {},
    el('p', {}, el('a', {className: 'button', href: reviewUrl(target), target: '_blank', rel: 'noopener', textContent: REVIEW_BUTTON}),
      el('span', {className: 'small', textContent: ' Opens the review form on GitHub, with this page already filled in. Your GitHub account is recorded as the reviewer.'})),
    el('p', {className: 'small', textContent: 'After you submit, a bot replies on GitHub within seconds, but the review can take up to 10 minutes to appear here. If it is not shown after that, hard-refresh this page (Ctrl+Shift+R, or Cmd+Shift+R on a Mac).'}),
    emailOption(target));
}
function noteBox(id) {
  return el('div', {}, NOTES.has(id)
    ? el('p', {className: 'note-link'}, el('a', {className: 'button secondary', href: noteUrl(id), target: '_blank', rel: 'noopener', textContent: 'Download the plain-mathematics note (PDF)'}),
      el('span', {className: 'small', textContent: ' Explains this unit like a short paper, without Lean, and lists the questions a reviewer answers. No Lean or Mathlib knowledge is needed.'}))
    : el('p', {className: 'small note-link'}, 'No plain-mathematics note for this unit yet. ',
      el('a', {href: mailto(`Atlas: note for ${id}`, `I would like to review ${id}. Please send me a plain-mathematics note for it.\n\nName and affiliation:\n`), textContent: 'Ask for one'}),
      ' if you would like to review it: you do not need to read Lean.'), noteOrigin());
}
function coverageBox(node, needed, neededLines, files, lines) {
  const own = new Set(files.map(u => u.id));
  const shared = needed.filter(id => units.get(id)?.primaryStep === 'shared');
  const elsewhere = needed.filter(id => !own.has(id) && units.get(id)?.primaryStep !== 'shared');
  const linesOf = ids => ids.reduce((a, id) => a + (units.get(id)?.lines || 0), 0);
  const row = (label, n, l) => el('tr', {}, el('td', {textContent: label}), el('td', {textContent: plural(n, 'file')}), el('td', {textContent: `${l.toLocaleString()} lines`}));
  const rows = [row('Listed below (this step only)', files.length, lines)];
  if (shared.length) rows.push(row('In the shared library', shared.length, linesOf(shared)));
  if (elsewhere.length) rows.push(row('Under prerequisite steps', elsewhere.length, linesOf(elsewhere)));
  const reviewed = needed.filter(id => (cov.unitStatus.get(id) || 'waiting') !== 'waiting').length;
  const met = needed.filter(id => cov.unitStatus.get(id) === 'covered').length;
  return el('div', {className: 'coverage-box'},
    el('p', {textContent: `This step’s Lean proof uses ${plural(needed.length, 'file')} of the proof (${neededLines.toLocaleString()} lines, comments included). Each file is reviewed once, on its own page, so they are listed in different places:`}),
    el('table', {}, el('tbody', {}, ...rows,
      el('tr', {className: 'total'}, el('td', {textContent: 'Total this step depends on'}), el('td', {textContent: plural(needed.length, 'file')}), el('td', {textContent: `${neededLines.toLocaleString()} lines`})))),
    registerReady() ? el('p', {textContent: `So far ${reviewed.toLocaleString()} of these ${reviewed === 1 ? 'file has' : 'files have'} at least one review, and ${met.toLocaleString()} ${met === 1 ? 'meets' : 'meet'} the review threshold.`}) : null,
    el('p', {className: 'small', textContent: `The step shows “${legend.covered}” only when the step itself, all ${plural(needed.length, 'file')} and its prerequisite steps have each met the review threshold.`}));
}
function renderStep(node) {
  const files = (cov.byStep.get(node.id) || []).map(id => units.get(id)).sort((a, b) => a.id.localeCompare(b.id));
  const lines = files.reduce((a, u) => a + u.lines, 0);
  const evidence = el('section', {id: 'lean-evidence'});
  const meta = stepMeta[node.id] || {files: [], deps: {}};
  const exposition = Object.entries(meta.deps).filter(([, ok]) => !ok).map(([c]) => c);
  const needed = meta.files;
  const neededLines = needed.reduce((a, id) => a + (units.get(id)?.lines || 0), 0);
  const state = stepState(node.id);
  show(
    el('p', {className: 'small', textContent: `PROOF STEP${state ? ' · ' + (state.long || state.text).toUpperCase() : ''}`}),
    el('h2', {textContent: node.title}),
    el('p', {textContent: node.sketch}),
    el('p', {className: 'note', textContent: node.task}),
    el('h3', {textContent: 'Lean statement'}),
    el('pre', {textContent: node.signature}),
    el('a', {href: node.source, textContent: 'Open pinned Lean source ↗'}),
    evidence,
    el('h3', {textContent: 'Prerequisite steps'}),
    node.deps.length ? stepList(node.deps, false) : el('p', {className: 'small', textContent: node.id === 'rh' ? '' : 'No further proof steps. The files below and the shared library carry the rest.'}),
    node.id === 'rh' ? el('p', {}, el('a', {href: '#library', textContent: 'Shared library'}), ` · background results used by several steps (${plural((cov.byStep.get('shared') || []).length, 'file')})`) : null,
    node.id === 'rh' ? el('p', {}, el('a', {href: '#statement', textContent: STATEMENT_TITLE}), ' · the pilot unit, which this step also needs') : null,
    exposition.length ? el('p', {className: 'note', textContent: `Exposition link${exposition.length > 1 ? 's' : ''}: ${exposition.map(stepTitle).join(', ')}. The compiled Lean graph has no dependency path from this step’s declaration to ${exposition.length > 1 ? 'them' : 'it'}, so ${exposition.length > 1 ? 'they are' : 'it is'} shown for reading only and ${exposition.length > 1 ? 'do' : 'does'} not count toward this step’s coverage.`}) : null,
    el('h3', {textContent: 'What must be reviewed for this step'}),
    unitList.length ? coverageBox(node, needed, neededLines, files, lines) : el('p', {className: 'small', textContent: loaded ? 'The list of files could not be loaded. Reload the page to try again.' : 'Loading…'}),
    el('h3', {textContent: `Files listed under this step (${plural(files.length, 'file')}, ${lines.toLocaleString()} lines)`}),
    files.length ? el('p', {className: 'small', textContent: 'Only the files that belong to this step alone. Files it shares with other steps are listed under the shared library or under the prerequisite step they belong to.'}) : null,
    files.length ? el('ul', {className: 'units'}, ...files.map(u => unitLink(u.id))) : el('p', {className: 'small', textContent: unitList.length ? 'None. This step’s inputs come from its prerequisite steps and the shared library.' : ''}),
    el('h3', {textContent: 'Direct reviews of this step'}),
    registerReady() ? el('p', {className: 'small', textContent: `${approvalText(node.id)} for the step itself. Reviews of the files it uses are shown on each file’s page and are not repeated here.`}) : null,
    records(node.id, 'No direct review of this step yet.'),
    reviewButton(node.id));
  renderLeanEvidence(node);
}
// Whether a unit still needs reviewers. More than the required number are always welcome.
function placesNote(id) {
  if (!registerReady() || !outFile || unitState(id)?.key === 'covered' || cov.unitStatus.get(id) === 'gap') return null;
  const n = reviewersOf(id), need = register.requiredApprovals;
  return el('p', {className: 'note', textContent: n === 0 ? `No reviewer yet: ${need} are needed.`
    : n < need ? `${n} of the ${need} reviewers needed ${n === 1 ? 'has' : 'have'} come forward: one place is left.`
    : `${n} reviewers have come forward for this unit. Another review is still welcome, but units with no reviewer yet need help more.`});
}
function renderUnit(id) {
  const u = units.get(id);
  if (!u) {
    show(el('p', {textContent: !loaded ? 'Loading…' : failed.has('units.json') ? 'The list of files could not be loaded. Reload the page to try again.' : `There is no review unit named “${id}”.`}),
      loaded ? el('p', {}, el('a', {href: '#rh', textContent: 'Back to the proof tree'})) : null);
    return;
  }
  const stepId = u.primaryStep === 'shared' || !steps.has(u.primaryStep) ? null : u.primaryStep;
  const state = unitState(id);
  show(
    el('p', {className: 'small', textContent: `REVIEW UNIT${state ? ' · ' + state.text.toUpperCase() : ''}`}),
    el('h2', {textContent: u.title || id}),
    el('p', {}, el('code', {textContent: id}), ` · ${u.lines.toLocaleString()} lines (comments included) · ${plural(u.declarations, 'declaration')} used by the proof`),
    el('p', {}, stepId ? 'Serves the step ' : 'Part of the ', stepId ? el('a', {href: '#' + stepId, textContent: stepTitle(stepId)}) : el('a', {href: '#library/' + folderOf(id), textContent: 'shared library'}), '.'),
    el('p', {className: 'small'}, 'Needed by: ', ...u.reachedBy.filter(k => steps.has(k)).flatMap((k, i) => [i ? ', ' : '', el('a', {href: '#' + k, textContent: stepTitle(k)})])),
    el('a', {href: u.source, textContent: 'Open pinned Lean source ↗'}),
    noteBox(id),
    el('p', {className: 'note', textContent: 'Check that each result in this file is proved correctly from the results it uses. Results from other files may be taken as given: they are reviewed in their own units. Library inputs from Mathlib are trusted.'}),
    el('h3', {textContent: `Uses (${plural(u.uses.length, 'file')})`}),
    u.uses.length ? el('details', {}, el('summary', {textContent: 'Show files'}), el('ul', {className: 'units'}, ...u.uses.map(unitLink))) : el('p', {className: 'small', textContent: 'Only Mathlib and Lean.'}),
    el('h3', {textContent: `Used by (${plural(u.usedBy.length, 'file')})`}),
    u.usedBy.length ? el('details', {}, el('summary', {textContent: 'Show files'}), el('ul', {className: 'units'}, ...u.usedBy.map(unitLink))) : null,
    el('h3', {textContent: 'Reviews'}),
    registerReady() ? el('p', {className: 'small', textContent: `${approvalText(id)}. A unit meets the review threshold with approvals from ${register.requiredApprovals} different reviewers and no open gap.`}) : null,
    placesNote(id),
    records(id, stillToReport(id) > 0 ? 'No reviews recorded yet.' : undefined),
    reviewButton(id));
}
function renderLibrary(folder) {
  if (!unitList.length) { show(el('p', {textContent: loaded ? 'The list of files could not be loaded. Reload the page to try again.' : 'Loading…'})); return; }
  const shared = (cov.byStep.get('shared') || []).map(id => units.get(id));
  const folders = new Map();
  for (const u of shared) {
    const f = folderOf(u.id);
    if (!folders.has(f)) folders.set(f, []);
    folders.get(f).push(u);
  }
  const groups = [...folders.entries()].sort();
  show(
    el('p', {className: 'small', textContent: 'SHARED LIBRARY'}),
    el('h2', {textContent: 'Background used by several steps'}),
    el('p', {textContent: `${plural(shared.length, 'file')}, ${shared.reduce((a, u) => a + u.lines, 0).toLocaleString()} lines. These are reached from more than one proof step in the dependency graph. Most state results known in the literature that Mathlib lacks.`}),
    ...groups.map(([f, list]) => el('details', {open: f === folder}, el('summary', {textContent: `${f} · ${plural(list.length, 'file')}`}),
      el('ul', {className: 'units'}, ...list.sort((a, b) => a.id.localeCompare(b.id)).map(u => unitLink(u.id))))));
}
function renderStatement() {
  if (!statement) { show(el('p', {textContent: loaded ? 'The statement data (statement.json) could not be loaded. Reload the page to try again.' : 'Loading…'})); return; }
  const state = unitState('statement');
  show(
    el('p', {className: 'small', textContent: `PILOT REVIEW UNIT · SIGNED NOTE${state ? ' · ' + state.text.toUpperCase() : ''}`}),
    el('h2', {textContent: statement.title}),
    el('p', {className: 'note', textContent: statement.task}),
    noteBox('statement'),
    el('p', {className: 'small', textContent: `${statement.reviewers} Quoted verbatim from Mathlib at ${statement.mathlibRevision.slice(0, 7)} and the proof at ${statement.proofRevision.slice(0, 7)}.`}),
    ...statement.quotes.flatMap(q => [
      el('h3', {textContent: q.role}),
      el('pre', {textContent: q.text}),
      el('a', {href: q.url, textContent: `${q.file}, line ${q.line} ↗`})]),
    el('h3', {textContent: 'Signed review notes'}),
    registerReady() ? el('p', {className: 'small', textContent: `${approvalText('statement')}.`}) : null,
    records('statement'),
    el('p', {className: 'small', textContent: 'Reviews of this unit are published as signed notes, so the form asks for your name and affiliation.'}),
    reviewButton('statement'));
}
// Use the build's reviewer_key lookup. If the directory is unavailable, the public
// register still supplies signed names, affiliations and all verdicts.
function signedReviewer(r) {
  const [name, ...rest] = (r.onBehalfOf || r.signature || '').split(',');
  return {name: name.trim() || r.reviewer, affiliation: rest.join(',').trim()};
}

function reviewerRows(records, keys, directory) {
  const groups = new Map();
  for (const record of records) {
    const key = keys?.[record.id] || (record.onBehalfOf
      ? 'signed:' + signedReviewer(record).name.replace(/[.\s]+/g, ' ').trim().toLowerCase()
      : 'github:' + record.reviewer.toLowerCase());
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(record);
  }
  return Array.from(groups.values(), issues => {
    const signed = issues.filter(r => r.onBehalfOf || r.signature).map(signedReviewer);
    const person = directory?.reviewed.find(p => signed.some(s => s.name === p.name && s.affiliation.startsWith(p.affiliation)));
    const fallback = signed.find(s => s.affiliation) || signed[0] || signedReviewer(issues[0]);
    return {...(person || fallback),
      issues: issues.sort((a, b) => a.issue - b.issue)};
  });
}

function reviewerTable(people, returned) {
  const headings = ['Name', 'Affiliation', 'Country', ...(returned ? ['Units reviewed', 'Links'] : ['Area'])];
  const family = p => p.name.split(/\s+/).pop();
  const sorted = [...people].sort((a, b) => family(a).localeCompare(family(b), 'en') || a.name.localeCompare(b.name, 'en'));
  const verdict = {approve: 'Approval', gap: 'Reported gap', resolution: 'Resolution', map: 'Map approval', audit: 'Final audit'};
  const links = issues => el('ul', {className: 'issue-list'}, ...issues.map(r => {
    const target = r.target;
    const href = target === 'statement' || steps.has(target) ? '#' + target : '#unit/' + encodeURIComponent(target);
    const label = target === 'statement' ? 'Statement' : stepTitle(target);
    const title = (verdict[r.kind] || r.kind) + ' #' + r.issue;
    return el('li', {}, el('a', {href, textContent: label}),
      repo ? el('a', {href: `https://github.com/${repo}/issues/${r.issue}`, textContent: title}) : title);
  }));
  return el('table', {className: 'reviewer-table', ariaLabel: returned ? 'Reviews returned' : 'Reviews in progress, listed with permission'},
    el('thead', {}, el('tr', {}, ...headings.map(textContent => el('th', {scope: 'col', textContent})))),
    el('tbody', {}, ...sorted.map(p => el('tr', {},
      el('th', {scope: 'row'}, p.name, p.orcid ? el('a', {className: 'orcid', href: 'https://orcid.org/' + p.orcid, textContent: 'ORCID ' + p.orcid}) : null),
      el('td', {}, p.affiliation || '—'), el('td', {}, p.country || '—'),
      ...(returned ? [el('td', {className: 'units-count'}, new Set(p.issues.map(r => r.target)).size),
        el('td', {}, links(p.issues))] : [el('td', {}, p.area)])))));
}

function renderReviewers() {
  const community = directory?.community;
  const ready = registerReady();
  const stat = (value, label) => el('div', {}, el('strong', {}, value ?? '—'), label);
  const lowerBound = n => Number.isInteger(n) ? 'at least ' + n : null;
  const rows = ready ? reviewerRows(register.records, directory?.reviewerKeys, directory) : [];
  const agreed = directory?.agreed.filter(p => !rows.some(row => row.name === p.name));
  show(
    el('h2', {textContent: 'Reviewers'}),
    el('p', {className: 'audit-line', textContent: "Lean kernel-checked. The Atlas's structured human audit is pending."}),
    el('div', {className: 'reviewer-stats'},
      stat(outFile?.people, 'Reviewers who have joined'), stat(lowerBound(community?.countries), 'Countries'),
      stat(lowerBound(community?.institutions), 'Institutions'), stat(ready ? register.records.length : null, 'Reviews recorded')),
    community ? el('p', {className: 'small'}, 'Country and institution counts include only supported affiliations as of ' + community.asOf + '.') : null,
    el('p', {className: 'reviewer-disclaimer', textContent: 'Taking part in the Atlas does not imply endorsement of the proof or its conclusions. Each reviewer is responsible only for the units they examined. Affiliations are given for identification and do not imply endorsement by the institution.'}),
    el('section', {},
      el('h3', {}, 'Coordination'),
      el('p', {}, "Ahmad Hassanat, Faculty of Information Technology, Mutah University, Al-Karak, Jordan. Founder and coordinator of the Atlas. The coordinator organises the audit and files reviews received by email under the reviewers' names. The coordinator's own opinion does not count as a review.")),
    !loaded ? el('p', {}, 'Loading reviews…') : !directory || !outFile || !ready
      ? el('p', {className: 'note'}, 'Some reviewer data could not be loaded. Reload to try again.') : null,
    el('h3', {}, 'Reviews returned'),
    ready ? (rows.length ? reviewerTable(rows, true) : el('p', {}, 'No reviews recorded yet.')) :
      loaded ? el('p', {}, 'The review register is unavailable.') : null,
    agreed?.length ? el('section', {}, el('h3', {}, 'Reviews in progress, listed with permission'),
      reviewerTable(agreed, false)) : null,
    el('section', {className: 'reviewer-join'},
      el('h3', {}, 'Join the review. You can check one part of the proof; no Lean knowledge is needed.'),
      el('p', {}, CREDIT), el('a', {className: 'button', href: '#volunteer', textContent: 'Volunteer as a reviewer'})));
}

function renderVolunteer() {
  show(
    el('p', {className: 'small', textContent: 'VOLUNTEER'}),
    el('h2', {textContent: 'Review a unit of the proof'}),
    el('p', {textContent: 'The Atlas splits the proof into 803 review units: one for each of the 802 Lean files the proof uses, plus a pilot unit on whether the formal statement says the Riemann hypothesis. Each unit is a self-contained piece of mathematics, from a page of linear algebra to a chapter of analytic number theory.'}),
    el('ul', {},
      el('li', {}, el('strong', {textContent: 'No Lean or Mathlib knowledge is needed.'}), ' For a unit you review, we provide a plain-mathematics note, written like a short paper, that states what the unit proves and how, and ends with the questions a reviewer answers. You check the mathematics.'),
      el('li', {}, el('strong', {textContent: 'How the notes were written.'}), ' ' + NOTE_ORIGIN),
      el('li', {}, el('strong', {textContent: 'Submit on GitHub or by email.'}), ' Use the Write a review button on a unit’s page, or email a signed review to ', el('a', {href: `mailto:${CONTACT}`, textContent: CONTACT}), ' and a maintainer files it on your behalf, under your name.'),
      el('li', {}, el('strong', {textContent: 'If reviewers disagree.'}), ' A reported gap keeps the unit open until a resolution is recorded. Each substantive gap needs a documented answer and a second review by a relevant specialist. If two specialists disagree, the unit goes to a third specialist, who breaks the tie, and any remaining dissent stays on record. If the person who reported a gap does not answer within 14 days of our reply, another independent specialist may decide whether the gap is resolved. The original report and our reply stay public. The register does not check these steps itself; a maintainer applies them.'),
      el('li', {}, el('strong', {textContent: 'Credit.'}), ' ' + CREDIT, ' ', el('a', {href: '#reviewers', textContent: 'Meet the reviewers'})),
      el('li', {}, el('strong', {textContent: 'Choose a unit.'}), ' The filter beside the proof tree lists units that need a first or a second reviewer, and units that already have a note. Or tell us your area and we will suggest a unit and send its note.')),
    el('p', {}, el('a', {className: 'button', href: volunteerMail(), textContent: 'Volunteer by email'}), ' ',
      el('a', {className: 'button secondary', href: 'docs/reviewer-guide.pdf', target: '_blank', rel: 'noopener', textContent: 'Reviewer guide (PDF)'})),
    registerReady() && unitList.length ? progressBars() : null,
    el('p', {className: 'small', textContent: 'Lean kernel-checked. The Atlas’s structured human audit is pending. A review records what one mathematician checked in one unit. It is not a claim that the proof as a whole has been verified.'}));
}
// The parts of the three figures on the About page.
const step = (who, title, text, className = '') => el('li', {className},
  el('span', {className: 'who', textContent: who}), el('strong', {textContent: title}), el('p', {textContent: text}));
const down = () => el('div', {className: 'down'});
const result = (className, title, text) => el('div', {className}, el('strong', {textContent: title}), el('p', {textContent: text}));
// The figure on the About page: how a unit is prepared and reviewed. Keep it in step with NOTE_ORIGIN.
function unitFlow() {
  return el('figure', {className: 'unit-flow'},
    el('div', {className: 'cycle'},
      el('section', {className: 'by-program'},
        el('h4', {textContent: 'Translated from Lean by fixed rules'}),
        el('ol', {className: 'two'},
          step('Lean source', '1. One unit of the proof', 'One of 803 review units, nearly all of them a single Lean file. The version of the proof is fixed, so everyone reviews the same text.'),
          step('Program with fixed rules (no AI)', '2. The statements are translated', 'The program writes the definitions and statements in mathematical notation. What it cannot translate, it marks.', 'program')),
        el('div', {className: 'tested'}, el('span', {className: 'who', textContent: 'Codex and Claude Fable 5.2 (AI)'}), el('strong', {textContent: 'The program was tested on samples'}),
          el('p', {textContent: 'Codex searched the translations of 234 units for faults. Claude Fable 5.2 compared 30 units, and later 141 more statements, with Lean. The faults they found were corrected in the program, so for all units. This is a test of the program, not a check of every note.'}))),
      down(),
      el('section', {className: 'by-machine'},
        el('h4', {textContent: 'Explained with AI and compared with Lean'}),
        el('ol', {},
          step('Claude (AI)', '3. An explanation is drafted', 'Claude explains what the unit does and how the proofs go, and adds questions for the reviewer.'),
          step('Codex and Claude (AI)', '4. Faults are found and corrected', 'Codex compares the note with the Lean source. Claude checks its findings and corrects the note.'),
          step('Project lead', '5. A person goes over the note', 'The project lead, a computer scientist, goes over the content but does not check the mathematics.', 'person'))),
      down(),
      el('section', {className: 'by-people'},
        el('h4', {textContent: 'Reviewed by mathematicians: always the last step for a unit'}),
        el('ol', {},
          step('Mathematician', '6. A reviewer takes the unit', 'A volunteer who works in the area agrees to review it, and receives the note and the reviewer guide.'),
          step('Mathematician', '7. The reviewer checks the mathematics', 'They check the argument themselves, answer the questions, and reach their own verdict: approve, or report a gap.', 'key'),
          step('Reviewer or maintainer', '8. The review is filed', 'With the reviewer’s consent it is published on GitHub, under their name, and appears in the Atlas’s public register.'))),
      el('div', {className: 'splits'}, down(), down()),
      el('div', {className: 'results'},
        result('gap', 'If the reviewer reports a gap', 'The unit shows an open gap. The gap is answered and a relevant specialist reviews it. It stays open until a resolution is recorded.'),
        result('approved', 'If the reviewer approves', 'The unit gains one approval. It meets the review threshold when it has two independent approvals and no open gap. Its note can help to improve the program.')),
      el('span', {className: 'return', textContent: 'Approved notes can help to improve the program, in rounds'})),
    el('p', {className: 'route'}, el('b', {textContent: 'The program is improved in rounds.'}), ' It does not learn by itself. AI tools help to improve its rules by comparing its text with earlier notes and with Lean, but the program itself runs without AI. No mathematician has checked the program.'),
    el('p', {className: 'route'}, 'Before the program existed, Claude drafted 218 notes directly from the Lean source. Many of them, but not all, were compared with Lean by Codex. On 31 December 2026, 33 of these 218 units had at least one recorded approval.'),
    el('p', {className: 'route'}, 'The first round used 61 of these notes, corrected against Lean. None of the 61 units had an approval. The second round had 185 of the notes, and 29 of those units had an approval when it ended. On 31 December 2026 the first ten notes made with the program were ready. The first of them went to a reviewer in January 2027.'),
    el('figcaption', {textContent: 'A review records what one mathematician checked in one unit. It is not a claim that the proof as a whole has been verified.'}));
}
// How the rules of the program were developed.
function rulesFlow() {
  return el('figure', {className: 'unit-flow'},
    el('div', {className: 'cycle'},
      el('section', {className: 'by-both'},
        el('h4', {textContent: 'Start'}),
        el('ol', {className: 'two'},
          step('Claude Opus 5.6, to the project lead’s plan', '1. First version', 'A program with written rules that turn Lean into ordinary mathematics. Tried on 16 units.'),
          step('Two separate sets', '2. Units divided', 'Development units (61, later 234) are used to refine the rules. Held-out test units (29, later 20 more) are not.', 'fixed'))),
      down(),
      el('section', {className: 'by-machine'},
        el('h4', {textContent: 'Refine the rules'}),
        el('ol', {className: 'two'},
          step('Codex in round 1, Claude Opus 5.6 in round 2', '3. Read the output', 'The statements the program wrote for development units are read beside the Lean source and earlier notes.'),
          step('The program changes here', '4. Correct a general rule', 'Each correction holds for every unit, not only for the one where the fault was seen. A rule may not name a unit.', 'program rules'))),
      down(),
      el('section', {className: 'by-program'},
        el('h4', {textContent: 'Test the change'}),
        el('ol', {},
          step('Program, no AI', '5. Small tests', '76 tests, each for a single convention of the translation.'),
          step('Program, no AI', '6. All 802 units', 'Since version 0.4.1, every unit is run again and its statements are compared before and after.'),
          step('Program, no AI', '7. Held-out units', 'A score measures how much is translated, not whether it is right. Last scored at version 0.4.3.'))),
      down(),
      el('section', {className: 'by-machine'},
        el('h4', {textContent: 'Search for faults'}),
        el('ol', {className: 'two'},
          step('Codex and Claude Fable 5.2', '8. Look for wrong statements', 'They compare the program’s statements with Lean, for part of the units, not for all.'),
          step('Claude Opus 5.6, using Lean and Mathlib', '9. Confirm each fault', 'A reported fault leads to a correction only after it is confirmed in the source.'))),
      el('div', {className: 'splits'}, down(), down()),
      el('div', {className: 'results'},
        result('', 'If no confirmed fault is left to correct', 'The version is used. On 31 December 2026 this was version 0.4.4.'),
        result('approved', 'If a fault is confirmed', 'Back to step 4. The rule is corrected and the change is tested again.')),
      el('span', {className: 'return', textContent: 'Refining the rules, again'})),
    el('p', {className: 'route'}, el('b', {textContent: 'This is not machine learning: no model is trained.'}), ' The rules are written in plain text. AI tools helped to write and correct them, but the finished program uses no AI. No mathematician has checked the program itself. Codex was used with the model GPT-6.3 Astra.'));
}
// How the program makes a note.
function noteFlow() {
  return el('figure', {className: 'unit-flow'},
    el('section', {className: 'by-program'},
      el('h4', {textContent: 'The program, without AI'}),
      el('ol', {className: 'two'},
        step('Input', '1. Lean file', 'One unit, at the fixed commit. The program stops if the file differs.'),
        step('Lean itself', '2. Read by Lean', 'Lean processes the unit. Every definition, statement and proof step is recorded as data.')),
      down(),
      el('ol', {className: 'one'},
        step('The program', '3. Fixed rules', '1,351 written rules, and special cases in the code, turn the data into ordinary mathematics.', 'rules')),
      el('div', {className: 'splits'}, down(), down()),
      el('ol', {className: 'two either'},
        step('The program detects no loss', 'Translated', 'The same input always gives the same text. A name without a rule keeps its Lean name and is listed.'),
        step('The program cannot do it safely', 'NOT TRANSLATED', 'The program says so, gives the reason and shows the exact Lean text. This happens for 44 of 24,161 statements and definitions.', 'marked')),
      el('div', {className: 'splits'}, down(), down()),
      el('ol', {className: 'one'},
        step('Output', '4. Reference file', 'All statements of the unit, with a report. The PDF is read back to check that its formulas can be copied.'))),
    down(),
    el('section', {className: 'by-machine'},
      el('h4', {textContent: 'The short note, with AI'}),
      el('ol', {},
        step('Claude Opus 5.6', '5. Explanation', 'Writes what the unit does, the ideas of the proofs and the questions for the reviewer. Chooses which statements to show.'),
        step('Program, no AI', '6. Exact statements', 'Inserts the statements unchanged and lists those not shown. The ten trial notes have 5 to 7 pages.', 'fixed'),
        step('Codex, then Claude Opus 5.6', '7. Comparison with Lean', 'Codex reports problems. Claude confirms them in Lean and corrects them.'))),
    down(),
    el('section', {className: 'by-people'},
      el('h4', {textContent: 'People'}),
      el('ol', {className: 'two'},
        step('Project lead', '8. Content', 'Goes over the content of the note, but does not check its mathematics.'),
        step('Mathematicians', '9. Human review', 'Each reviewer approves the argument or reports a gap. This is always the last step.'))),
    el('p', {className: 'route'}, 'A wrong statement is corrected in the program’s rules, never by hand in the note. On 31 December 2026, ten trial notes had been made this way. The first of them went to a reviewer in January 2027. Codex was used with the model GPT-6.3 Astra.'));
}
function renderAbout() {
  const r = buildReport;
  show(el('h2', {textContent: 'How the atlas was built'}),
    el('h3', {textContent: 'Why the last step is human'}),
    el('p', {textContent: 'Levent Alpöge found the proof working with Claude, an AI system, and it was formalised in about 17.4 million lines of Lean. A team at Anthropic then released a shorter, readable rewrite, whose Lean text was written by Claude: about 477,000 lines, of which about 300,000 are code. Most mathematicians do not read Lean, so the Atlas divides the review of this rewrite into 803 units, which are being explained one by one in ordinary mathematical language, again with AI.'}),
    el('p', {textContent: 'But the sequence cannot end with AI. Lean has checked the formal proof, but people must still understand it, and confirm that it says what we think it says. So the last step is always a human. Reviewers may use an AI tool for small help, such as recalling a term, but they check the mathematics themselves, and the conclusions must be their own. We do not encourage using AI for the review itself.'}),
    el('h3', {textContent: 'How a unit is prepared and reviewed'}),
    unitFlow(),
    el('h3', {textContent: 'How the rules of the program were developed'}),
    rulesFlow(),
    el('h3', {textContent: 'How the program makes a note'}),
    noteFlow(),
    el('h3', {textContent: 'How the unit notes were written'}),
    el('p', {textContent: NOTE_ORIGIN}),
    el('h3', {textContent: 'Build report'}),
    r ? el('pre', {textContent: JSON.stringify(r, null, 1)}) : el('p', {textContent: loaded ? 'The build report could not be loaded. Reload the page to try again.' : 'Loading…'}));
}
function renderLeanEvidence(node) {
  const panel = view.querySelector('#lean-evidence');
  if (!panel) return;
  const check = leanEvidence?.tasks?.[node.id];
  panel.replaceChildren(el('h3', {textContent: 'Lean 4 evidence'}),
    el('p', {textContent: !leanEvidence ? 'Loading evidence…' : !check ? 'No run has been published for this step.'
      : check.status === 'passed' ? `Declaration and axiom check passed. Axioms: ${check.axioms.join(', ')}.` : 'The check failed. See the log.'}),
    el('code', {textContent: node.leanDeclaration}),
    check ? el('details', {}, el('summary', {textContent: 'Runner input and output'}),
      el('pre', {textContent: [leanEvidence.lean, 'Proof revision ' + leanEvidence.revision, 'Mathlib ' + leanEvidence.mathlib,
        'Checked at ' + check.checkedAt, check.source, check.log].join('\n\n')})) : null);
}
const SITE_TITLE = document.title;
function render() {
  cov = coverage();
  try { tree(); } catch (e) { console.error(e); }
  try { dashboard(); } catch (e) { console.error(e); }
  const r = route();
  const reviewing = r.kind === 'reviewers';
  document.title = (reviewing ? 'Reviewers · ' : '') + SITE_TITLE;
  document.body.classList.toggle('reviewers-page', reviewing);
  const reviewersLink = document.querySelector('header a[href="#reviewers"]');
  if (reviewing) reviewersLink.setAttribute('aria-current', 'page');
  else reviewersLink.removeAttribute('aria-current');
  const wide = reviewing || r.kind === 'catch' || r.kind === 'map';
  document.querySelector('aside').hidden = wide;
  document.querySelector('main').style.display = wide ? 'block' : '';
  try {
    if (r.kind === 'unit') renderUnit(r.id);
    else if (r.kind === 'library') renderLibrary(r.id);
    else if (r.kind === 'about') renderAbout();
    else if (r.kind === 'statement') renderStatement();
    else if (reviewing) renderReviewers();
    else if (r.kind === 'volunteer') renderVolunteer();
    else if (r.kind === 'catch') show(catchGame.node());
    else if (r.kind === 'map') show(proofMap.node());
    else renderStep(steps.get(r.id));
  } catch (e) {
    console.error(e);
    show(el('p', {textContent: 'This page could not be shown. '}, el('a', {href: '#rh', textContent: 'Back to the proof tree'})));
  }
}
// After a click in the tree, bring the selected content into view and move focus to its
// heading, so readers (and screen readers) see that something changed.
function focusContent() {
  const heading = view.querySelector('h2');
  if (heading) { heading.tabIndex = -1; heading.focus({preventScroll: true}); }
  if (route().kind === 'reviewers') window.scrollTo(0, 0);
  else view.scrollIntoView?.({behavior: 'smooth', block: 'start'});
}

const load = path => fetch(path, {cache: 'no-cache'}).then(r => r.ok ? r.json() : Promise.reject(new Error(path)));
search.addEventListener('input', tree);
filter?.addEventListener('change', tree);
window.addEventListener('hashchange', () => { render(); focusContent(); });
render();
const sources = ['units.json', 'reviews.json', 'lean-evidence.json', 'build-report.json', 'statement.json', 'certificate.json', 'out-for-review.json', 'reviewers.json'];
Promise.allSettled([load('units.json'), load('reviews.json'), load('lean-evidence.json'), load('build-report.json'), load('statement.json'), load('certificate.json'), load('out-for-review.json'), load('reviewers.json')]).then(results => {
  results.forEach((x, i) => { if (x.status !== 'fulfilled') failed.add(sources[i]); });
  const [u, rv, ev, br, sj, ce, or, dr] = results;
  if (u.status === 'fulfilled' && Array.isArray(u.value?.units)) {
    summary = u.value.summary || {}; stepMeta = u.value.steps || {}; unitList = u.value.units; units = new Map(unitList.map(x => [x.id, x]));
  } else failed.add('units.json');
  if (rv.status === 'fulfilled' && Array.isArray(rv.value?.records) && rv.value.coverage) register = rv.value;
  else failed.add('reviews.json');
  leanEvidence = ev.status === 'fulfilled' ? ev.value : {tasks: {}};
  if (br.status === 'fulfilled') buildReport = br.value;
  if (sj.status === 'fulfilled') statement = sj.value;
  if (ce.status === 'fulfilled') certificate = ce.value;
  if (or.status === 'fulfilled' && or.value?.asOf && or.value.reviewers) outFile = or.value;
  if (dr.status === 'fulfilled' && Array.isArray(dr.value?.reviewed) && Array.isArray(dr.value.agreed) && dr.value.community) directory = dr.value;
  loaded = true;
  render();
  if (location.hash) focusContent();
});
