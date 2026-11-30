const nodes = new Map(proof.map(n => [n.id,n]));
const step = document.querySelector('#step');
const search = document.querySelector('#search');
let state;
let leanEvidence;
const current = () => nodes.get(location.hash.slice(1)) || proof[0];

const branchLabels = {
  waiting: 'Awaiting review',
  partial: 'Review recorded',
  unmapped: 'Mapping pending',
  gap: 'Open gap',
  covered: 'Branch covered',
};

function branchStatuses(reviewState) {
  if (!reviewState) return new Map();
  const {pendingMap, pendingProof, unmapped, gaps} = reviewState.coverage;
  const waitingForProof = new Set(pendingProof);
  const waitingForMap = new Set(pendingMap);
  const unfinished = new Set(unmapped);
  const blocked = new Set(gaps.map(gap => gap.node));
  const results = new Map();
  function status(id) {
    if (results.has(id)) return results.get(id);
    const children = nodes.get(id).deps.map(status);
    let value = 'waiting';
    if (blocked.has(id) || children.includes('gap')) value = 'gap';
    else if (unfinished.has(id)) value = 'unmapped';
    else if (!waitingForProof.has(id) && !waitingForMap.has(id) && children.every(child => child === 'covered')) value = 'covered';
    else if (!waitingForProof.has(id) || (nodes.get(id).round === 1 && !waitingForMap.has(id))) value = 'partial';
    results.set(id, value);
    return value;
  }
  for (const id of nodes.keys()) status(id);
  return results;
}

function link(id) {
  const el = document.createElement('a');
  el.href = '#' + id;
  el.textContent = nodes.get(id).title;
  if (current().id === id) el.setAttribute('aria-current','page');
  return el;
}
function list(ids, nested = false, statuses = null) {
  const ul = document.createElement('ul');
  for (const id of ids) {
    const li = document.createElement('li');
    const anchor = link(id);
    if (statuses) {
      li.className = 'branch';
      const value = statuses.get(id);
      if (value) {
        li.dataset.status = value;
        const badge = document.createElement('span');
        badge.className = 'branch-status';
        badge.textContent = branchLabels[value];
        anchor.append(badge);
      }
    }
    li.append(anchor);
    if (nested && nodes.get(id).deps.length) li.append(list(nodes.get(id).deps,true,statuses));
    ul.append(li);
  }
  return ul;
}
function tree() {
  const query = search.value.toLowerCase().trim();
  const matches = proof.filter(n => [n.title,n.name,n.signature].some(value => value.toLowerCase().includes(query)));
  const statuses = branchStatuses(state);
  document.querySelector('#tree').replaceChildren(query ? matches.length ? list(matches.map(n=>n.id),false,statuses) : 'No matching steps.' : list(['rh'],true,statuses));
}
function dashboard() {
  const el = document.querySelector('#coverage');
  if (!state) return;
  const {pendingMap,pendingProof,unmapped,gaps,rounds} = state.coverage;
  el.replaceChildren();
  const groups = [
    ['1 · Map review',rounds[0],pendingMap,'Steps to review'],
    ['2 · Proof and handoff review',rounds[1],pendingProof,'Steps to review'],
    ['3 · Final coverage audit',rounds[2],unmapped,'Branches awaiting prerequisite mapping'],
  ];
  for (const [title,status,ids,label] of groups) {
    const item = document.createElement('details');
    const summary = document.createElement('summary');
    summary.textContent = title + ' · ' + status;
    item.append(summary);
    if (ids.length) item.append(label + ' (' + ids.length + ')', list(ids));
    el.append(item);
  }
  const blockers = document.createElement('p');
  blockers.textContent = gaps.length + ' open gaps · ' + unmapped.length + ' branches with unfinished mapping';
  el.append(blockers);
}

function render() {
  tree();
  dashboard();
  const node = current();
  step.innerHTML = '<p class="small">PROOF STEP · READING OUTLINE</p><h2></h2><p id="sketch"></p><p class="note" id="task"></p><h3>Lean statement</h3><pre></pre><a id="source">Open pinned Lean source ↗</a><h3>Mapped prerequisites</h3><div id="deps"></div><h3>Shared review records</h3><div id="records"></div><form><label>Reviewer name<input name="reviewer" type="text" required maxlength="100" autocomplete="name"></label><label>Task<select name="kind"></select></label><label id="target" hidden>Gap to resolve<select name="target"></select></label><label>Notes and evidence<textarea name="notes" rows="4" required maxlength="8000" placeholder="Document the argument, exact assumptions, and evidence for each handoff."></textarea></label><button type="submit">Submit review</button><p id="feedback" role="status"></p></form>';
  step.querySelector('h2').textContent = node.title;
  step.querySelector('#sketch').textContent = node.sketch;
  step.querySelector('#task').textContent = node.task;
  step.querySelector('pre').textContent = node.signature;
  step.querySelector('#source').href = node.source;
  const evidence = document.createElement('section');
  evidence.id = 'lean-evidence';
  step.querySelector('#source').after(evidence);
  renderLeanEvidence(node);
  const deps = step.querySelector('#deps');
  if (node.deps.length) deps.append(list(node.deps));
  if (node.mappingPending) deps.append('Detailed prerequisite mapping is pending.');
  const records = step.querySelector('#records');
  const related = (state?.records || []).filter(r => r.node === node.id);
  if (!related.length) records.textContent = state ? 'No shared reviews for this step.' : 'Loading shared reviews…';
  for (const record of related) {
    const entry = document.createElement('p');
    entry.className = 'review';
    entry.textContent = record.reviewer + ' · ' + record.kind + '\n' + record.notes;
    records.append(entry);
  }
  const form = step.querySelector('form');
  const select = form.elements.kind;
  const gaps = (state?.coverage.gaps || []).filter(r => r.node === node.id);
  if (node.round === 1) select.add(new Option('Round 1 · Approve this map entry','map'));
  select.add(new Option('Round 2 · Approve proof and handoffs','proof'));
  select.add(new Option('Report a gap','gap'));
  if (gaps.length) select.add(new Option('Record a gap resolution','resolution'));
  if (node.id === 'rh' && ['ready','complete'].includes(state?.coverage.rounds[2])) select.add(new Option('Round 3 · Record final audit','audit'));
  for (const gap of gaps) form.elements.target.add(new Option(gap.notes.slice(0,120),gap.id));
  select.addEventListener('change',() => { step.querySelector('#target').hidden = select.value !== 'resolution'; });
  form.addEventListener('submit',async event => {
    event.preventDefault();
    const feedback = form.querySelector('#feedback');
    const button = form.querySelector('button');
    button.disabled = true;
    try {
      const submitted = await request('/api/reviews',{method:'POST',headers:{'content-type':'application/json'}, body:JSON.stringify({node:node.id,...Object.fromEntries(new FormData(form))})});
      await refresh();
      step.querySelector('#feedback').textContent = submitted.duplicate ? 'This review is already recorded.' : 'Review saved to the shared register.';
    } catch(error) { feedback.textContent = error.message; }
    finally { button.disabled = false; }
  });
}
function renderLeanEvidence(node) {
  const panel = step.querySelector('#lean-evidence');
  if (!panel) return;
  const check = leanEvidence?.tasks?.[node.id];
  const heading = document.createElement('h3');
  heading.textContent = 'Lean 4 evidence';
  const summary = document.createElement('p');
  summary.textContent = !leanEvidence ? 'Loading evidence…'
    : leanEvidence.error ? 'Lean evidence could not be loaded.'
    : !check ? 'No run has been published for this task.'
    : check.status === 'passed' ? 'Declaration and axiom check passed.'
    : 'The declaration or axiom check failed. See the log.';
  const declaration = document.createElement('code');
  declaration.textContent = node.leanDeclaration;
  panel.replaceChildren(heading, summary, declaration);
  const details = document.createElement('details');
  const label = document.createElement('summary');
  label.textContent = check ? 'Runner input, axioms and output' : 'Lean commands for this task';
  const log = document.createElement('pre');
  log.textContent = check
    ? [leanEvidence.lean, 'Proof revision ' + leanEvidence.revision, 'Mathlib ' + leanEvidence.mathlib,
       'Checked at ' + check.checkedAt, 'Axioms: ' + (check.axioms.join(', ') || 'none listed'), check.source, check.log].join('\n\n')
    : 'import ' + node.leanModule + '\n\n#check @' + node.leanDeclaration + '\n#print axioms ' + node.leanDeclaration;
  details.append(label, log);
  panel.append(details);
}
async function request(path, options) {
  const result = await fetch(path,options);
  const data = await result.json();
  if (!result.ok) throw new Error(data.error || 'The review service is unavailable.');
  return data;
}
async function refresh() {
  state = await request('/api/reviews');
  render();
}
search.addEventListener('input',tree);
window.addEventListener('hashchange',render);
render();
refresh().catch(error => { document.querySelector('#coverage').textContent = error.message; });
request('/lean-evidence.json').then(result => {
  leanEvidence = result;
  renderLeanEvidence(current());
}, () => {
  leanEvidence = {error:true};
  renderLeanEvidence(current());
});
window.setInterval(async () => {
  if (document.hidden) return;
  try {
    const next = await request('/api/reviews');
    if (JSON.stringify(next) === JSON.stringify(state)) return;
    state = next;
    tree();
    dashboard();
  } catch {
    // Keep the last successful snapshot during a temporary connection failure.
  }
}, 30000);
