// "Can you catch it?": a short game on why a machine-checked line still needs a human reader.
// Every line of Lean below was compiled against the Mathlib revision the proof uses
// (docs/games/Catch.lean). They are textbook examples and none comes from the Riemann proof.
// The styles live here, so the game never depends on a cached copy of style.css.
const catchGame = (() => {
  const rounds = [
    {title: 'Subtracting', cards: [
      {lean: '(5 : ℕ) - 3 = 2', reading: 'Five minus three is two.', why: 'Exactly what it says.'},
      {lean: '(2 : ℕ) - 3 = 0', reading: 'Two minus three is zero.', trap: true,
        why: 'ℕ means the counting numbers 0, 1, 2, 3 and so on, where there is no −1. Lean’s subtraction on ℕ stops at 0 instead. The line is about that cut-off subtraction, not the one you learned at school.'},
      {lean: '(2 : ℤ) - 3 = -1', reading: 'Two minus three is minus one.', why: 'ℤ includes the negative numbers, so this is ordinary subtraction.'}],
      lesson: 'One small letter, ℕ or ℤ, changed what the minus sign means.'},
    {title: 'Dividing', cards: [
      {lean: '(1 : ℝ) / 2 + 1 / 2 = 1', reading: 'Two halves make one.', why: 'ℝ means the real numbers, so these are true halves.'},
      {lean: '∀ x : ℝ, x ≠ 0 → x / x = 1', reading: 'Any number except zero, divided by itself, is one.', why: 'It sets zero aside, just as the reading does.'},
      {lean: '(1 : ℝ) / 0 = 0', reading: 'One divided by zero turns out to be zero.', trap: true,
        why: 'Nobody discovered this. Lean needs every division to have some answer, so its library fills the gap with 0 by convention. The line reports the convention.'}],
      lesson: 'The convention is well known and harmless, as long as the reader knows it is there.'},
    {title: 'Famous primes', cards: [
      {lean: '∀ N : ℕ, ∃ p, p > N → p.Prime ∧ (p + 2).Prime', reading: 'There are infinitely many twin primes, like 11 and 13.', trap: true,
        why: 'That is a famous unsolved problem. Look at the arrow: the line only says “if p is bigger than N, then…”. Choose p = 0, which is never bigger than N, and nothing is left to prove.'},
      {lean: '∀ N : ℕ, ∃ p, p > N ∧ p.Prime', reading: 'There are infinitely many primes.', why: 'Here ∧ means “and”: beyond every N there really is a prime. Euclid proved it.'},
      {lean: 'Irrational √2', reading: 'The square root of 2 is not a fraction.', why: 'A classic, and it means what it says.'}],
      lesson: 'One symbol, → in place of ∧, turned an unsolved problem into a triviality.'},
    {title: 'Promises about nothing', cards: [
      {lean: '∀ n : ℕ, Even (n ^ 2) → Even n', reading: 'If n² is even, then n is even.', why: 'Exactly what it says.'},
      {lean: '∀ p : ℕ, p.Prime → p > 2 → Even p → IsSquare p', reading: 'Some primes above 2 are perfect squares: the even ones.', trap: true,
        why: 'No prime above 2 is even, so the hypothesis never holds. An implication is true whenever its hypothesis is false. Mathematicians call such a statement vacuous.'},
      {lean: '∀ p : ℕ, p.Prime → p > 2 → Odd p', reading: 'Every prime above 2 is odd.', why: 'There are plenty of primes above 2, and all of them are odd.'}],
      lesson: 'Reviewers ask of every statement: is there anything it applies to?'},
    {title: 'Adding forever', cards: [
      {lean: '∀ n : ℕ, ∑ k ∈ range (n + 1), k = n * (n + 1) / 2', reading: '0 + 1 + 2 + … + n is n(n + 1)/2.',
        why: 'A good one to suspect, because dividing in ℕ drops any remainder. But n or n + 1 is always even, so there is none to drop.'},
      {lean: "∑' n : ℕ, (1 / 2 : ℝ) ^ n = 2", reading: '1 + ½ + ¼ + ⅛ + … adds up to 2.', why: 'This sum settles down to 2, so the line means what it says.'},
      {lean: "∑' n : ℕ, (n : ℝ) = 0", reading: '0 + 1 + 2 + 3 + … adds up to 0.', trap: true,
        why: 'That sum grows without end, so it has no answer. For such sums Lean’s library writes 0 by default. The line reports the default, not a total.'}],
      lesson: 'The same notation can carry a real answer or a placeholder. Only a reader who checks can tell.'}];

  const css = `
.cg{max-width:1040px;margin:auto}
.cg h2{font:400 clamp(1.9rem,4.5vw,3rem)/1.1 Georgia,serif;margin:4px 0 10px}.cg h2:focus{outline:none}
.cg-lead{max-width:62ch;margin:0 0 20px}
.cg-bar{display:flex;justify-content:space-between;align-items:center;gap:12px;border-top:1px solid #d5d8cb;padding-top:14px;margin-bottom:12px}
.cg-bar h3{font:400 1.35rem/1.2 Georgia,serif;margin:0}
.cg-dots{display:flex;gap:6px}.cg-dots i{width:16px;height:16px;border:2px solid #a5b7aa;border-radius:3px;display:grid;place-items:center;font:700 11px/1 system-ui,sans-serif;color:#fffdf6}
.cg-dots .now{border-color:#183a30}.cg-dots .hit{background:#17634b;border-color:#17634b}.cg-dots .miss{background:#c8452b;border-color:#c8452b}
.cg-cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.cg .cg-card{display:flex;flex-direction:column;gap:10px;text-align:left;width:100%;margin:0;padding:16px;background:#fff;color:#1d2925;border:2px solid #a5b7aa;border-radius:8px;font:inherit}
.cg button.cg-card{cursor:pointer}.cg button.cg-card:hover{border-color:#183a30;background:#f3f7ee}
.cg .cg-card:focus-visible,.cg .cg-go:focus-visible{outline:3px solid #17634b;outline-offset:2px}
.cg-read{font:400 1.2rem/1.3 Georgia,serif}
.cg-card code{display:block;background:#e9eee5;border-radius:5px;padding:9px 10px;font-size:.86rem;line-height:1.5;overflow-wrap:break-word}
.cg-ok{font-size:.8rem;color:#17634b;font-weight:650}
.cg-verdict{font-weight:700}.cg-why{font-size:.94rem;margin:0}
.cg-card.good{border-color:#a9bd92}.cg-card.good .cg-verdict{color:#17634b}
.cg-card.trap{border-color:#c8452b;background:#fdf3ee}.cg-card.trap .cg-verdict{color:#a8351d}
.cg-after{margin-top:18px;border-left:3px solid #a9bd92;padding-left:14px}.cg-after p{margin:0 0 6px;max-width:66ch}
.cg .cg-go{display:inline-block;margin:10px 10px 0 0;padding:10px 18px;border:1px solid #183a30;border-radius:5px;background:#183a30;color:#fffdf6;font:inherit;font-weight:650;text-decoration:none;cursor:pointer}
.cg .cg-go.alt{background:#fffdf6;color:#183a30}
.cg-end p{max-width:62ch}.cg-score{font:400 1.35rem/1.4 Georgia,serif}
.cg-foot{font-size:.85rem;color:#4b5a53;margin-top:22px;max-width:75ch}
@media(max-width:760px){.cg-cards{grid-template-columns:minmax(0,1fr)}.cg-read{font-size:1.12rem}}`;

  const make = (tag, props = {}, ...children) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children.filter(Boolean));
    return node;
  };
  const shuffled = list => {
    const a = [...list];
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
  };
  let root = null, at, results, orders;
  const start = () => { at = 0; results = []; orders = rounds.map(r => shuffled(r.cards)); };

  const dots = () => make('div', {className: 'cg-dots', role: 'img', ariaLabel: `Round ${Math.min(at + 1, rounds.length)} of ${rounds.length}, ${results.filter(Boolean).length} caught`},
    ...rounds.map((_, i) => make('i', {className: i < results.length ? (results[i] ? 'hit' : 'miss') : i === at ? 'now' : '', textContent: i < results.length ? (results[i] ? '✓' : '×') : ''})));
  const face = c => [make('span', {className: 'cg-read', textContent: `“${c.reading}”`}), make('code', {textContent: c.lean}),
    make('span', {className: 'cg-ok', textContent: '✓ Lean accepts this line'})];

  function draw(focus) {
    const done = at >= rounds.length, round = rounds[at], picked = !done && results.length > at;
    const parts = [make('h2', {textContent: 'Can you catch it?', tabIndex: -1})];
    if (done) {
      const n = results.filter(Boolean).length;
      parts.push(make('div', {className: 'cg-end'},
        make('p', {className: 'cg-score', tabIndex: -1, textContent: n === rounds.length ? `You caught all ${n}.` : `You caught ${n} of ${rounds.length}.`}),
        dots(),
        make('p', {textContent: 'Lean’s logic was right on every card. The trap was in the reading. Lean can check that a proof proves its line, but not that the line says what people think it says.'}),
        make('p', {textContent: 'Comparing the two is a reviewer’s job, and you have just done it. The Atlas asks mathematicians to do the same, unit by unit, for a machine-checked proof of the Riemann hypothesis.'}),
        make('a', {className: 'cg-go', href: '#map', textContent: 'See the map of the proof'}),
        make('a', {className: 'cg-go alt', href: '#volunteer', textContent: 'Volunteer as a reviewer'}),
        make('button', {type: 'button', className: 'cg-go alt', textContent: 'Play again', onclick: () => { start(); draw('.cg-bar h3'); }})));
    } else {
      if (at === 0 && !picked) parts.push(make('p', {className: 'cg-lead', textContent: 'Each card has a line of Lean, the language of the proof checker, and a quick reading of it in English. The machine accepts all three lines. One reading is misleading. Which one?'}));
      parts.push(make('div', {className: 'cg-bar'}, make('h3', {tabIndex: -1, textContent: `${at + 1}. ${round.title}`}), dots()));
      parts.push(make('div', {className: 'cg-cards'}, ...orders[at].map(c => picked
        ? make('div', {className: `cg-card ${c.trap ? 'trap' : 'good'}`}, ...face(c),
          make('span', {className: 'cg-verdict', textContent: c.trap ? 'The reading is misleading' : 'The reading is right'}), make('p', {className: 'cg-why', textContent: c.why}))
        : make('button', {type: 'button', className: 'cg-card', onclick: () => { results.push(!!c.trap); draw('.cg-after p'); }}, ...face(c)))));
      if (picked) parts.push(make('div', {className: 'cg-after'},
        make('p', {tabIndex: -1}, make('strong', {textContent: results[at] ? 'You caught it. ' : 'Not that one. The misleading reading is marked in red. '}), round.lesson),
        make('button', {type: 'button', className: 'cg-go', textContent: at + 1 < rounds.length ? 'Next round' : 'See how you did', onclick: () => { at++; draw(at < rounds.length ? '.cg-bar h3' : '.cg-score'); }})));
    }
    parts.push(make('p', {className: 'cg-foot', textContent: 'These are textbook examples made for this game, each checked in Lean 4 with the same Mathlib library as the proof. None comes from the proof of the Riemann hypothesis, and they do not suggest a mistake in it.'}));
    root.replaceChildren(make('style', {textContent: css}), ...parts);
    const target = focus && root.querySelector(focus);
    if (target) {
      target.style.outline = 'none';
      target.focus({preventScroll: true});
      // A new round starts at the top; after an answer, make sure the misleading reading is in sight.
      if (focus === '.cg-after p') root.querySelector('.trap').scrollIntoView({block: 'nearest'});
      else target.scrollIntoView({block: 'center'});
    }
  }
  return {
    // The page is redrawn when its data arrives, so the game is built once and keeps its place.
    node() { if (!root) { root = make('div', {className: 'cg'}); start(); draw(); } return root; },
    rounds,
  };
})();
