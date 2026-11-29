const byId = new Map(proof.map(node => [node.id, node]));
const revision = '72fead102f663d5c7a407964a13dc0cf9d977207';
const storageKey = 'riemann-proof-atlas-' + revision;
const statuses = ['Argument and interfaces checked','Gap found','Review in progress'];
const step = document.querySelector('#step');
const tree = document.querySelector('#tree');
const search = document.querySelector('#search');
let reviews = JSON.parse(localStorage.getItem(storageKey) || '[]');
const active = () => byId.get(location.hash.slice(1)) || proof[0];

function renderTree() {
  const query = search.value.trim().toLowerCase();
  function link(node) {
    return '<a href="#' + node.id + '"' + (active().id === node.id ? ' aria-current="page"' : '') + '>' + node.title + '</a>';
  }
  function branch(id) {
    const node = byId.get(id);
    return '<li>' + link(node) + (node.deps.length ? '<ul>' + node.deps.map(branch).join('') + '</ul>' : '') + '</li>';
  }
  const matches = proof.filter(n => [n.title,n.name,n.signature].some(s => s.toLowerCase().includes(query)));
  tree.innerHTML = query ? (matches.length ? '<ul>' + matches.map(n => '<li>' + link(n) + '</li>').join('') + '</ul>' : '<p>No matching steps.</p>') : '<ul>' + branch('rh') + '</ul>';
  const covered = new Set(reviews.filter(r => r.status === statuses[0]).map(r => r.node));
  document.querySelector('#coverage').textContent = covered.size + ' of ' + proof.length + ' mapped steps have a completed review record. The map covers the top-level argument.';
}

function render() {
  const node = active();
  renderTree();
  step.innerHTML = '<p class="small">PROOF STEP · READING OUTLINE</p><h2></h2><p id="sketch"></p><p class="note" id="task"></p><h3>Lean statement</h3><pre></pre><a id="source">Open pinned Lean source ↗</a><h3>Review dependencies</h3><ul id="deps"></ul><h3>Review records</h3><div id="records"></div><form id="review"><label>Reviewer<input name="reviewer" type="text" required maxlength="100"></label><label>Finding<select name="status">' + statuses.map(s => '<option>' + s + '</option>').join('') + '</select></label><label>Notes and evidence<textarea name="notes" rows="4" required maxlength="8000" placeholder="What did you check? Which lemmas did you assume?"></textarea></label><button type="submit">Save review locally</button></form>';
  step.querySelector('h2').textContent = node.title;
  step.querySelector('#sketch').textContent = node.sketch;
  step.querySelector('#task').textContent = node.task;
  step.querySelector('pre').textContent = node.signature;
  step.querySelector('#source').href = node.source;
  step.querySelector('#deps').innerHTML = node.deps.length ? node.deps.map(id => '<li><a href="#' + id + '">' + byId.get(id).title + '</a></li>').join('') : '<li>Detailed prerequisite mapping is pending. Follow the Lean source for this branch.</li>';
  const records = step.querySelector('#records');
  const relevant = reviews.filter(r => r.node === node.id);
  if (!relevant.length) records.textContent = 'No review records for this step.';
  for (const record of relevant) {
    const entry = document.createElement('p');
    entry.className = 'review';
    entry.textContent = record.reviewer + ' · ' + record.status + '\n' + record.notes;
    records.append(entry);
  }
  step.querySelector('form').addEventListener('submit', event => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const reviewer = data.get('reviewer').trim();
    const notes = data.get('notes').trim();
    if (!reviewer || !notes) return;
    reviews.push({id: Date.now().toString(36) + '-' + Math.random().toString(36).slice(2),node:node.id,reviewer,status:data.get('status'),notes});
    save();
  });
}
function save() {
  localStorage.setItem(storageKey, JSON.stringify(reviews));
  render();
}
search.addEventListener('input', renderTree);
window.addEventListener('hashchange', render);
document.querySelector('#export').addEventListener('click', () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify({revision,reviews},null,2)], {type:'application/json'}));
  const link = Object.assign(document.createElement('a'),{href:url,download:'riemann-proof-reviews.json'});
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
document.querySelector('#import').addEventListener('change', async event => {
  const file = event.currentTarget.files[0];
  if (!file) return;
  const input = event.currentTarget;
  try {
    const data = JSON.parse(await file.text());
    if (data.revision !== revision || !Array.isArray(data.reviews) || !data.reviews.every(r => r && [r.id,r.reviewer,r.notes].every(value => typeof value === 'string' && value.trim()) && byId.has(r.node) && statuses.includes(r.status))) throw new Error('Invalid review export or proof revision.');
    const merged = new Map(reviews.map(r => [r.id,r]));
    for (const record of data.reviews) if (!merged.has(record.id)) merged.set(record.id,record);
    reviews = [...merged.values()];
    save();
  } catch (error) {
    alert(error.message);
  } finally {
    input.value = '';
  }
});
render();
