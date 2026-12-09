// Riemann Proof Atlas: static site for GitHub Pages.
// Data: proof.js (the reading map), units.json (one review unit per Lean file, from the
// dependency graph), reviews.json (the review register built from reviews/*.json),
// lean-evidence.json and build-report.json (the Lean build and axiom checks).
const steps = new Map(proof.map(n => [n.id, n]));
const view = document.querySelector('#step');
const search = document.querySelector('#search');
const repo = (typeof atlasConfig === 'object' && /^[\w.-]+\/[\w.-]+$/.test(atlasConfig.repo) && !atlasConfig.repo.startsWith('OWNER/')) ? atlasConfig.repo : null;
let units = new Map(), unitList = [], summary = {}, register = {records: [], requiredApprovals: 2, coverage: null};
let leanEvidence, buildReport, statement, certificate;

const labels = {waiting: 'Awaiting review', partial: 'Review recorded', gap: 'Open gap', covered: 'Review threshold met'};
const route = () => {
  const hash = decodeURIComponent(location.hash.slice(1));
  if (hash.startsWith('unit/')) return {kind: 'unit', id: hash.slice(5)};
  if (hash.startsWith('library')) return {kind: 'library', id: hash.slice(8)};
  if (hash === 'about') return {kind: 'about'};
  if (hash === 'statement') return {kind: 'statement'};
  return {kind: 'step', id: steps.has(hash) ? hash : 'rh'};
};
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter(c => c !== null && c !== undefined));
  return node;
};
const reviewUrl = target => `https://github.com/${repo}/issues/new?template=review.yml&labels=review&title=${encodeURIComponent('Review: ' + target)}&target=${encodeURIComponent(target)}`;
const folderOf = id => id.split('.').slice(0, 2).join('.');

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
  return {openGaps: register.records.filter(r => c.openGaps.includes(r.id)),
    unitStatus: new Map(Object.entries(c.units)), stepStatus: new Map(Object.entries(c.steps)),
    byStep, library: c.library, approvals: c.approvals};
}
let cov = coverage();

// ---- Navigation -----------------------------------------------------------------------
function badge(status) {
  return status ? el('span', {className: 'branch-status', textContent: labels[status]}) : null;
}
function stepLink(id, status) {
  const a = el('a', {href: '#' + id, textContent: steps.get(id).title}, badge(status));
  const r = route();
  if (r.kind === 'step' && r.id === id) a.setAttribute('aria-current', 'page');
  return a;
}
function stepList(ids, nested) {
  const ul = el('ul');
  for (const id of ids) {
    const status = cov.stepStatus.get(id);
    const li = el('li', {className: 'branch'}, stepLink(id, status));
    li.dataset.status = status;
    if (nested && steps.get(id).deps.length) li.append(stepList(steps.get(id).deps, true));
    ul.append(li);
  }
  return ul;
}
function unitLink(id) {
  const u = units.get(id);
  const status = cov.unitStatus.get(id);
  const li = el('li', {className: 'unit'}, el('a', {href: '#unit/' + encodeURIComponent(id)},
    el('code', {textContent: id}), u?.title ? ' · ' + u.title : '', badge(status)));
  li.dataset.status = status;
  return li;
}
function tree() {
  const query = search.value.toLowerCase().trim();
  const nav = document.querySelector('#tree');
  if (!query) {
    const top = stepList(['rh'], true);
    const stStatus = register.coverage?.statement || 'waiting';
    const st = el('li', {className: 'branch'}, el('a', {href: '#statement', textContent: 'Pilot · Does the formal statement say RH?'}, badge(stStatus)));
    st.dataset.status = stStatus;
    top.prepend(st);
    const lib = el('li', {className: 'branch'}, el('a', {href: '#library', textContent: `Shared library (${(cov.byStep.get('shared') || []).length} files)`}, badge(cov.library)));
    lib.dataset.status = cov.library;
    top.append(lib);
    nav.replaceChildren(top);
    return;
  }
  const stepHits = proof.filter(n => [n.title, n.name, n.signature].some(v => v.toLowerCase().includes(query)));
  const unitHits = unitList.filter(u => u.id.toLowerCase().includes(query) || u.title.toLowerCase().includes(query)).slice(0, 60);
  nav.replaceChildren(
    stepHits.length ? stepList(stepHits.map(n => n.id), false) : '',
    unitHits.length ? el('ul', {}, ...unitHits.map(u => unitLink(u.id))) : '',
    !stepHits.length && !unitHits.length ? 'Nothing matches.' : '');
}
function dashboard() {
  const box = document.querySelector('#coverage');
  if (!unitList.length) return;
  const count = s => unitList.filter(u => cov.unitStatus.get(u.id) === s).length;
  const lines = s => unitList.filter(u => cov.unitStatus.get(u.id) === s).reduce((a, u) => a + u.lines, 0);
  const total = unitList.reduce((a, u) => a + u.lines, 0);
  const covered = count('covered');
  const bar = el('div', {className: 'progress'}, el('span', {style: `width:${(100 * lines('covered') / total).toFixed(2)}%`}));
  box.replaceChildren(
    el('h3', {textContent: 'Progress'}),
    bar,
    el('p', {className: 'small', textContent:
      `${covered} of ${unitList.length} files meet the review threshold (${lines('covered').toLocaleString()} of ${total.toLocaleString()} lines, comments included). ` +
      `${count('partial')} with a review in progress. ${cov.openGaps.length} open gaps. ` +
      `The register requires approvals from ${register.requiredApprovals} different reviewers and no recorded open gap. Each GitHub account counts once, and so does each signed reviewer whose emailed review a maintainer filed.`}),
    register.identitiesVerified ? '' : el('p', {className: 'small', textContent: 'Local preview: reviewer identities have not been checked against GitHub.'}),
    el('p', {className: 'small'}, `${register.records.length} reviews recorded · `, el('a', {href: 'reviews.json', textContent: 'download the register (JSON)'})),
    certificate ? el('p', {className: 'small', title: certificate.scope},
      `Audit certificate. ${certificate.status}. ${certificate.statement} The certificate checks coverage and composition, not the mathematics. `,
      el('a', {href: 'certificate.json', textContent: `sha256:${certificate.fingerprint.slice(0, 12)}…`})) : '');
}

const show = (...items) => view.replaceChildren(...items.filter(x => x !== null && x !== undefined && x !== ''));

// ---- Pages ----------------------------------------------------------------------------
function records(target) {
  const list = register.records.filter(r => r.target === target);
  if (!list.length) return el('p', {textContent: 'No reviews yet. Be the first.'});
  return el('div', {}, ...list.map(r => el('div', {className: 'review'},
    el('p', {className: 'small'}, ...(r.onBehalfOf
        ? [el('strong', {textContent: r.onBehalfOf}), ' (by email, filed by ', el('a', {href: `https://github.com/${r.reviewer}`, textContent: '@' + r.reviewer}), ')']
        : [el('a', {href: `https://github.com/${r.reviewer}`, textContent: '@' + r.reviewer}), r.signature ? ` (${r.signature})` : '']),
      ` · ${r.kind}${r.resolves ? ' of ' + r.resolves : ''} · ${r.created.slice(0, 10)} · `,
      el('a', {href: `https://github.com/${repo}/issues/${r.issue}`, textContent: '#' + r.issue}),
      cov.openGaps.some(g => g.id === r.id) ? el('strong', {textContent: ' · open'}) : null),
    el('p', {textContent: r.notes}))));
}
// One name for the review form everywhere, matching the reviewer guide.
const REVIEW_BUTTON = 'Write a review';
function reviewButton(target) {
  if (!repo) return el('p', {className: 'note', textContent: 'Reviews open once the atlas is published on GitHub.'});
  return el('div', {},
    el('p', {}, el('a', {className: 'button', href: reviewUrl(target), target: '_blank', rel: 'noopener', textContent: REVIEW_BUTTON}),
      el('span', {className: 'small', textContent: ' Opens the review form on GitHub, with this page already filled in. Your GitHub account is recorded as the reviewer.'})),
    el('p', {className: 'small', textContent: 'After you submit, a bot replies on GitHub within seconds, but the review can take up to 10 minutes to appear here. If it is not shown after that, hard-refresh this page (Ctrl+Shift+R, or Cmd+Shift+R on a Mac).'}));
}
function coverageBox(node, needed, neededLines, files, lines) {
  const own = new Set(files.map(u => u.id));
  const shared = needed.filter(id => units.get(id)?.primaryStep === 'shared');
  const elsewhere = needed.filter(id => !own.has(id) && units.get(id)?.primaryStep !== 'shared');
  const linesOf = ids => ids.reduce((a, id) => a + (units.get(id)?.lines || 0), 0);
  const row = (label, n, l) => el('tr', {}, el('td', {textContent: label}), el('td', {textContent: `${n.toLocaleString()} ${n === 1 ? 'file' : 'files'}`}), el('td', {textContent: `${l.toLocaleString()} lines`}));
  const rows = [row('Listed below (this step only)', files.length, lines)];
  if (shared.length) rows.push(row('In the shared library', shared.length, linesOf(shared)));
  if (elsewhere.length) rows.push(row('Under prerequisite steps', elsewhere.length, linesOf(elsewhere)));
  return el('div', {className: 'coverage-box'},
    el('p', {textContent: `This step’s Lean proof uses ${needed.length.toLocaleString()} files of the proof (${neededLines.toLocaleString()} lines, comments included). Each file is reviewed once, on its own page, so they are listed in different places:`}),
    el('table', {}, el('tbody', {}, ...rows,
      el('tr', {className: 'total'}, el('td', {textContent: 'Total this step depends on'}), el('td', {textContent: `${needed.length.toLocaleString()} files`}), el('td', {textContent: `${neededLines.toLocaleString()} lines`})))),
    el('p', {className: 'small', textContent: `The step shows “${labels.covered}” only when the step itself, all ${needed.length.toLocaleString()} files and its prerequisite steps have each met the review threshold.`}));
}
function renderStep(node) {
  const files = (cov.byStep.get(node.id) || []).map(id => units.get(id)).sort((a, b) => a.id.localeCompare(b.id));
  const lines = files.reduce((a, u) => a + u.lines, 0);
  const evidence = el('section', {id: 'lean-evidence'});
  const meta = stepMeta[node.id] || {files: [], deps: {}};
  const exposition = Object.entries(meta.deps).filter(([, ok]) => !ok).map(([c]) => c);
  const needed = meta.files;
  const neededLines = needed.reduce((a, id) => a + (units.get(id)?.lines || 0), 0);
  show(
    el('p', {className: 'small', textContent: `PROOF STEP · ${cov.stepStatus.get(node.id) ? labels[cov.stepStatus.get(node.id)].toUpperCase() : ''}`}),
    el('h2', {textContent: node.title}),
    el('p', {textContent: node.sketch}),
    el('p', {className: 'note', textContent: node.task}),
    el('h3', {textContent: 'Lean statement'}),
    el('pre', {textContent: node.signature}),
    el('a', {href: node.source, textContent: 'Open pinned Lean source ↗'}),
    evidence,
    el('h3', {textContent: 'Prerequisite steps'}),
    node.deps.length ? stepList(node.deps, false) : el('p', {className: 'small', textContent: node.id === 'rh' ? '' : 'No further proof steps. The files below and the shared library carry the rest.'}),
    node.id === 'rh' ? el('p', {}, el('a', {href: '#library', textContent: 'Shared library'}), ` · background results used by several steps (${(cov.byStep.get('shared') || []).length} files)`) : null,
    exposition.length ? el('p', {className: 'note', textContent: `Exposition link${exposition.length > 1 ? 's' : ''}: ${exposition.map(c => steps.get(c).title).join(', ')}. The compiled Lean graph has no dependency path from this step’s declaration to ${exposition.length > 1 ? 'them' : 'it'}, so ${exposition.length > 1 ? 'they are' : 'it is'} shown for reading only and ${exposition.length > 1 ? 'do' : 'does'} not count toward this step’s coverage.`}) : null,
    el('h3', {textContent: 'What must be reviewed for this step'}),
    coverageBox(node, needed, neededLines, files, lines),
    el('h3', {textContent: `Files listed under this step (${files.length} files, ${lines.toLocaleString()} lines)`}),
    files.length ? el('p', {className: 'small', textContent: 'Only the files that belong to this step alone. Files it shares with other steps are listed under the shared library or under the prerequisite step they belong to.'}) : null,
    files.length ? el('ul', {className: 'units'}, ...files.map(u => unitLink(u.id))) : el('p', {className: 'small', textContent: 'None. This step’s inputs come from its prerequisite steps and the shared library.'}),
    el('h3', {textContent: 'Reviews of this step'}),
    records(node.id),
    reviewButton(node.id));
  renderLeanEvidence(node);
}
function renderUnit(id) {
  const u = units.get(id);
  if (!u) { show(el('p', {textContent: unitList.length ? 'Unknown file.' : 'Loading…'})); return; }
  const stepId = u.primaryStep === 'shared' ? null : u.primaryStep;
  show(
    el('p', {className: 'small', textContent: `REVIEW UNIT · ${labels[cov.unitStatus.get(id)].toUpperCase()}`}),
    el('h2', {textContent: u.title || id}),
    el('p', {}, el('code', {textContent: id}), ` · ${u.lines.toLocaleString()} lines (comments included) · ${u.declarations} declarations used by the proof`),
    el('p', {}, stepId ? 'Serves the step ' : 'Part of the ', stepId ? el('a', {href: '#' + stepId, textContent: steps.get(stepId).title}) : el('a', {href: '#library/' + folderOf(id), textContent: 'shared library'}), '.'),
    el('p', {className: 'small'}, 'Needed by: ', ...u.reachedBy.flatMap((k, i) => [i ? ', ' : '', el('a', {href: '#' + k, textContent: steps.get(k).title})])),
    el('a', {href: u.source, textContent: 'Open pinned Lean source ↗'}),
    el('p', {className: 'note', textContent: 'Check that each result in this file is proved correctly from the results it uses. Results from other files may be taken as given: they are reviewed in their own units. Library inputs from Mathlib are trusted.'}),
    el('h3', {textContent: `Uses (${u.uses.length} files)`}),
    u.uses.length ? el('details', {}, el('summary', {textContent: 'Show files'}), el('ul', {className: 'units'}, ...u.uses.map(unitLink))) : el('p', {className: 'small', textContent: 'Only Mathlib and Lean.'}),
    el('h3', {textContent: `Used by (${u.usedBy.length} files)`}),
    u.usedBy.length ? el('details', {}, el('summary', {textContent: 'Show files'}), el('ul', {className: 'units'}, ...u.usedBy.map(unitLink))) : null,
    el('h3', {textContent: 'Reviews'}),
    records(id),
    reviewButton(id));
}
function renderLibrary(folder) {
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
    el('p', {textContent: `${shared.length} files, ${shared.reduce((a, u) => a + u.lines, 0).toLocaleString()} lines. These are reached from more than one proof step in the dependency graph. Most state results known in the literature that Mathlib lacks.`}),
    ...groups.map(([f, list]) => {
      const d = el('details', {open: f === folder}, el('summary', {textContent: `${f} · ${list.length} files`}),
        el('ul', {className: 'units'}, ...list.sort((a, b) => a.id.localeCompare(b.id)).map(u => unitLink(u.id))));
      return d;
    }));
}
function renderStatement() {
  if (!statement) { show(el('p', {textContent: 'Loading…'})); return; }
  const status = register.coverage?.statement || 'waiting';
  show(
    el('p', {className: 'small', textContent: `PILOT REVIEW UNIT · SIGNED NOTE · ${labels[status].toUpperCase()}`}),
    el('h2', {textContent: statement.title}),
    el('p', {className: 'note', textContent: statement.task}),
    el('p', {className: 'small', textContent: `${statement.reviewers} Quoted verbatim from Mathlib at ${statement.mathlibRevision.slice(0, 7)} and the proof at ${statement.proofRevision.slice(0, 7)}.`}),
    ...statement.quotes.flatMap(q => [
      el('h3', {textContent: q.role}),
      el('pre', {textContent: q.text}),
      el('a', {href: q.url, textContent: `${q.file}, line ${q.line} ↗`})]),
    el('h3', {textContent: 'Signed review notes'}),
    records('statement'),
    el('p', {className: 'small', textContent: 'Reviews of this unit are published as signed notes, so the form asks for your name and affiliation.'}),
    reviewButton('statement'));
}
function renderAbout() {
  const r = buildReport;
  show(el('h2', {textContent: 'How the atlas was built'}),
    r ? el('pre', {textContent: JSON.stringify(r, null, 1)}) : el('p', {textContent: 'Loading…'}));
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
function render() {
  cov = coverage();
  tree();
  dashboard();
  const r = route();
  if (r.kind === 'unit') renderUnit(r.id);
  else if (r.kind === 'library') renderLibrary(r.id);
  else if (r.kind === 'about') renderAbout();
  else if (r.kind === 'statement') renderStatement();
  else renderStep(steps.get(r.id));
}
// After a click in the tree, bring the selected content into view and move focus to its
// heading, so readers (and screen readers) see that something changed.
function focusContent() {
  const heading = view.querySelector('h2');
  if (heading) { heading.tabIndex = -1; heading.focus({preventScroll: true}); }
  view.scrollIntoView?.({behavior: 'smooth', block: 'start'});
}

const load = path => fetch(path, {cache: 'no-cache'}).then(r => r.ok ? r.json() : Promise.reject(new Error(path)));
search.addEventListener('input', tree);
window.addEventListener('hashchange', () => { render(); focusContent(); });
render();
Promise.allSettled([load('units.json'), load('reviews.json'), load('lean-evidence.json'), load('build-report.json'), load('statement.json'), load('certificate.json')]).then(([u, rv, ev, br, sj, ce]) => {
  if (u.status === 'fulfilled') { summary = u.value.summary; stepMeta = u.value.steps; unitList = u.value.units; units = new Map(unitList.map(x => [x.id, x])); }
  if (rv.status === 'fulfilled') register = rv.value;
  leanEvidence = ev.status === 'fulfilled' ? ev.value : {tasks: {}};
  if (br.status === 'fulfilled') buildReport = br.value;
  if (sj.status === 'fulfilled') statement = sj.value;
  if (ce.status === 'fulfilled') certificate = ce.value;
  render();
  if (location.hash) focusContent();
});
