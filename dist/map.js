// The map of the proof: one tile per review unit, stacked by dependency.
// A unit's row is the length of its longest chain of prerequisites, so every unit rests only on
// units in lower rows. Statuses come from app.js (reviews.json and out-for-review.json), so the
// map changes whenever the register or the out-for-review counts do. Counts only, no names.
// The styles live here, so the map never depends on a cached copy of style.css.
const proofMap = (() => {
  const kinds = {
    open: ['No reviewer yet', 'Nobody has taken this unit yet.'],
    out: ['Out for review, result pending', 'With reviewers now. It is not approved.'],
    half: ['One approval received, second review pending', 'One reviewer has approved it. The threshold is not met yet.'],
    partial: ['Review recorded, no approval yet', 'A review is in the register, but it is not an approval.'],
    gap: ['Open gap reported', 'A reviewer reported a gap that is not resolved.'],
    covered: ['Review threshold met', 'The register’s threshold was reached.'],
  };
  const css = `
.pm h2{font:400 clamp(1.9rem,4.5vw,3rem)/1.1 Georgia,serif;margin:4px 0 10px}.pm h2:focus{outline:none}
.pm-lead{max-width:68ch;margin:0 0 14px}
.pm-key{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 18px}
.pm .pm-key button{display:flex;align-items:center;gap:8px;margin:0;padding:6px 11px;border:1px solid #a5b7aa;border-radius:5px;background:#fffdf6;color:#1d2925;font:inherit;font-size:.88rem;cursor:pointer;text-align:left}
.pm .pm-key button[aria-pressed=true]{border-color:#183a30;box-shadow:0 0 0 1px #183a30;background:#eef3e8}
.pm-key .pm-t{position:static;flex:none;width:15px;height:15px}
.pm-body{display:grid;grid-template-columns:minmax(0,1fr) minmax(240px,300px);gap:28px;align-items:start}
.pm-top{text-align:center;font:400 1.35rem/1.2 Georgia,serif;margin:0 0 8px}
.pm-field{position:relative;margin:auto;touch-action:manipulation}
.pm-field a{scroll-margin:60px 0 230px}
.pm-t{position:absolute;display:block;border-radius:2px;box-sizing:border-box;border:1px solid #aab4a8;background:#f4f2ea;background-size:100% 100%}
.pm-t.out{border-color:#205d9a;background:repeating-linear-gradient(45deg,#205d9a 0 2.5px,#b9cfe5 2.5px 5px)}
.pm-t.half{border-color:#17634b;background:linear-gradient(90deg,#17634b 50%,#e3f0d8 50%)}
.pm-t.partial{border-color:#205d9a;background:#205d9a}
.pm-t.gap{border-color:#a62532;background:#a62532}
.pm-t.covered{border-color:#17634b;background:#17634b url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M3.5 8.5 7 12l5.5-7.5' fill='none' stroke='%23fffdf6' stroke-width='2.4'/%3E%3C/svg%3E") center/100% 100%}
.pm-field a:hover{box-shadow:0 0 0 2px #1d2925;z-index:1}
.pm-field a.on,.pm-field a:focus-visible{outline:none;box-shadow:0 0 0 2px #fffdf6,0 0 0 4.5px #c8452b;z-index:2}
.pm-field.filtered a:not(.keep){opacity:.16}
.pm-base{text-align:center;font-size:.85rem;color:#4b5a53;margin:10px 0 0}
.pm-card{position:sticky;top:16px;background:#f4f2ea;border:1px solid #d5d8cb;border-radius:8px;padding:16px;overflow-wrap:anywhere}
.pm-card h3{font:400 1.3rem/1.25 Georgia,serif;margin:4px 0 8px}.pm-card p{margin:0 0 8px;font-size:.92rem}
.pm-card .pm-state{display:flex;gap:8px;align-items:center;font-weight:650}.pm-card .pm-t{position:static;flex:none;width:15px;height:15px}
.pm-card code{font-size:.78rem}
.pm .pm-go{display:inline-block;margin:4px 8px 0 0;padding:9px 16px;border:1px solid #183a30;border-radius:5px;background:#183a30;color:#fffdf6;font:inherit;font-weight:650;text-decoration:none;cursor:pointer}
.pm .pm-go.alt{background:#fffdf6;color:#183a30}
@media(max-width:860px){.pm-body{grid-template-columns:minmax(0,1fr);gap:14px}.pm-field{margin-inline:auto}.pm-card{top:auto;bottom:8px;z-index:3;box-shadow:0 4px 18px rgba(24,58,48,.22);padding:12px 14px}.pm-card h3{font-size:1.05rem;margin:2px 0 4px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.pm-id,.pm-card .pm-more{display:none}.pm-card .pm-state{margin:0 0 4px}.pm .pm-go{padding:8px 11px;font-size:.88rem;margin-right:6px}.pm .pm-key button{font-size:.82rem;padding:5px 9px}}`;

  let selected = null, only = null, watcher = null, touch = false;
  const kindOf = id => {
    const key = unitState(id).key;
    return key === 'covered' || key === 'gap' ? key : approvalsOf(id) > 0 ? 'half' : outForReview(id) ? 'out' : key === 'partial' ? 'partial' : 'open';
  };
  const hrefOf = id => id === 'statement' ? '#statement' : '#unit/' + encodeURIComponent(id);
  const titleOf = id => id === 'statement' ? 'Does the formal statement say RH?' : units.get(id).title || id;

  // Rows from the top: the pilot unit on the statement, then the files by height.
  function rows() {
    const height = new Map();
    const measure = id => {
      if (!height.has(id)) height.set(id, 1 + Math.max(-1, ...units.get(id).uses.filter(u => units.has(u)).map(measure)));
      return height.get(id);
    };
    const levels = [];
    for (const u of unitList) (levels[measure(u.id)] ||= []).push(u.id);
    return [['statement'], ...levels.reverse()];
  }

  function draw() {
    const layout = rows(), widest = Math.max(...layout.map(r => r.length));
    const all = layout.flat(), kind = new Map(all.map(id => [id, kindOf(id)]));
    const count = k => all.filter(id => kind.get(id) === k).length;
    const swatch = k => el('span', {className: `pm-t ${k}`});
    const tiles = new Map(), field = el('div', {className: 'pm-field'}), card = el('div', {className: 'pm-card'});
    card.setAttribute('aria-live', 'polite');

    const inspect = id => {
      const k = kind.get(id), n = reviewersOf(id), need = register.requiredApprovals;
      const places = k === 'covered' || k === 'gap' || !outFile ? '' : k === 'half' && outForReview(id) ? 'Another reviewer has it now.' : n === 0 ? `${need} reviewers are needed.`
        : n < need ? `${n} of ${need} reviewers so far: one place is left.` : `${plural(n, 'reviewer')} so far.`;
      card.replaceChildren(
        el('p', {className: 'pm-state'}, swatch(k), kinds[k][0]),
        el('h3', {textContent: titleOf(id)}),
        id === 'statement' ? '' : el('p', {className: 'pm-id'}, el('code', {textContent: id})),
        el('p', {className: 'pm-more', textContent: [kinds[k][1], places, `${approvalText(id)}.`, NOTES.has(id) ? 'A plain-mathematics note is available.' : ''].filter(Boolean).join(' ')}),
        el('a', {className: 'pm-go', href: hrefOf(id), textContent: 'Go to this unit'}),
        another());
    };
    const another = () => el('button', {type: 'button', className: 'pm-go alt', textContent: 'Find an open unit', onclick: () => {
      const open = all.filter(id => kind.get(id) === 'open');
      if (!open.length) return;
      select(open[Math.floor(Math.random() * open.length)]);
      tiles.get(selected).scrollIntoView({block: 'nearest'});
    }});
    const select = (id, focus) => {
      tiles.get(selected)?.classList.remove('on');
      for (const t of tiles.values()) t.tabIndex = -1;
      selected = id;
      tiles.get(id).classList.add('on');
      tiles.get(id).tabIndex = 0;
      if (focus) tiles.get(id).focus();
      inspect(id);
    };

    for (const id of all) {
      const a = el('a', {className: `pm-t ${kind.get(id)}`, href: hrefOf(id), tabIndex: -1, ariaLabel: `${titleOf(id)}. ${kinds[kind.get(id)][0]}.`});
      a.dataset.id = id;
      tiles.set(id, a);
      field.append(a);
    }
    tiles.get(selected && tiles.has(selected) ? selected : 'statement').tabIndex = 0;

    let place = [];
    const arrange = () => {
      const pitch = Math.max(9, Math.min(17, Math.floor(field.parentNode.clientWidth / widest))), size = pitch - (pitch > 12 ? 3 : 2);
      place = [];
      layout.forEach((row, y) => row.forEach((id, x) => {
        const left = (widest - row.length) / 2 * pitch + x * pitch;
        place.push({id, x: left + size / 2, y: y * pitch + size / 2});
        Object.assign(tiles.get(id).style, {left: left + 'px', top: y * pitch + 'px', width: size + 'px', height: size + 'px'});
      }));
      Object.assign(field.style, {width: widest * pitch + 'px', height: layout.length * pitch + 'px'});
    };

    // With a mouse, pointing shows the unit and a click opens it. Tiles are too small for a
    // fingertip, so a tap picks the nearest tile and the card's button opens it.
    field.addEventListener('pointerdown', e => { touch = e.pointerType !== 'mouse'; });
    field.addEventListener('pointerover', e => { if (e.pointerType === 'mouse' && e.target.dataset.id) inspect(e.target.dataset.id); });
    field.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') selected ? inspect(selected) : intro(); });
    field.addEventListener('click', e => {
      if (!touch || e.detail === 0) return;
      e.preventDefault();
      const box = field.getBoundingClientRect(), x = e.clientX - box.left, y = e.clientY - box.top;
      const from = only ? place.filter(p => kind.get(p.id) === only) : place;
      select(from.reduce((a, b) => Math.hypot(b.x - x, b.y - y) < Math.hypot(a.x - x, a.y - y) ? b : a).id);
    });
    field.addEventListener('focusin', e => { if (e.target.dataset.id && e.target.matches(':focus-visible')) select(e.target.dataset.id); });
    field.addEventListener('keydown', e => {
      const here = place.find(p => p.id === e.target.dataset.id);
      const move = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[e.key];
      if (!here || !move) return;
      e.preventDefault();
      const ahead = place.filter(p => move[0] ? p.y === here.y && (p.x - here.x) * move[0] > 0 : (p.y - here.y) * move[1] > 0);
      if (ahead.length) select(ahead.reduce((a, b) => {
        const cost = p => Math.abs(p.y - here.y) * 1000 + Math.abs(p.x - here.x);
        return cost(b) < cost(a) ? b : a;
      }).id, true);
    });

    const intro = () => card.replaceChildren(el('h3', {textContent: 'Pick a tile'}),
      el('p', {textContent: 'Each tile is one unit of the proof. Pale tiles have no reviewer yet, and you need no Lean to take one.'}), another());
    const filterBy = k => {
      only = k;
      field.classList.toggle('filtered', !!k);
      for (const [id, t] of tiles) t.classList.toggle('keep', kind.get(id) === k);
      for (const b of key.children) b.setAttribute('aria-pressed', String(b.dataset.kind === k));
    };
    const key = el('div', {className: 'pm-key'}, ...Object.keys(kinds)
      .filter(k => count(k) || k === 'covered' || k === 'open' || (k === 'out' && outFile))
      .map(k => { const b = el('button', {type: 'button', title: 'Show only these', onclick: () => filterBy(only === k ? null : k)}, swatch(k),
        el('span', {}, el('strong', {textContent: count(k).toLocaleString()}), ' ' + (k === 'open' && !outFile ? 'Awaiting first review' : kinds[k][0].toLowerCase()))); b.dataset.kind = k; return b; }));

    // The progress bar counts these as out for review too, so say how the two counts fit together.
    const both = all.filter(id => kind.get(id) === 'half' && outForReview(id)).length;
    const asOf = outFile && new Date(outFile.asOf + 'T12:00:00Z').toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
    const holder = el('div', {}, el('p', {className: 'pm-top', textContent: 'The Riemann hypothesis'}), field,
      el('p', {className: 'pm-base', textContent: 'Foundations'}));
    watcher?.disconnect();
    watcher = new ResizeObserver(arrange);
    watcher.observe(holder);
    if (selected && tiles.has(selected)) select(selected); else intro();
    filterBy(only && count(only) ? only : null);
    return [
      el('p', {className: 'pm-lead', textContent: `The proof is split into ${all.length} units, one tile each. Every unit rests only on units in lower rows, and the chain ends at the top with the Riemann hypothesis. The top tile is the pilot unit: does the formal statement say what mathematicians mean?`}),
      key,
      el('div', {className: 'pm-body'}, holder, card),
      el('p', {className: 'small', textContent: `Lean has checked the logic of the whole proof. The colours show only the human audit, which is pending. “Review threshold met” means approvals from ${register.requiredApprovals} different reviewers and no open gap; it does not mean the mathematical community has accepted the proof.` +
        (asOf ? ` Out-for-review counts are as of ${asOf}.` + (both ? ` ${plural(both, 'unit')} with one approval ${both === 1 ? 'is' : 'are'} also with another reviewer, so the progress bar counts ${both === 1 ? 'it' : 'them'} as out for review too.` : '') : ' The out-for-review counts could not be loaded, so units already with reviewers are not marked.')}),
    ];
  }
  return {
    node() {
      const ready = unitList.length && registerReady();
      const body = ready ? draw() : [el('p', {textContent: loaded ? 'The map could not be loaded. Reload the page to try again.' : 'Loading the map…'})];
      return el('div', {className: 'pm'}, el('style', {textContent: css}), el('h2', {textContent: 'The proof, unit by unit'}), ...body);
    },
  };
})();
