import { Chess } from './chess.js';
import { LESSONS } from './lessons.js';
import { STAGES, DRILLS } from './course.js';
// Any crash is shown on the page and stored, so it can be found and fixed.
let logErr = null; const VERSION = 5, crash = (m) => { const e = document.getElementById('err'); e.hidden = false; e.querySelector('span').textContent = String(m).slice(0, 160); logErr?.(m); };
addEventListener('error', (e) => { if (e.message) crash(e.message + ' @' + (e.filename || '').split('/').pop() + ':' + e.lineno); }); addEventListener('unhandledrejection', (e) => crash(e.reason?.message || e.reason));
const $ = (i) => document.getElementById(i), esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => '&#' + c.charCodeAt(0) + ';');
const ls = { get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} } };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const today = (d = 0) => { const t = new Date(); t.setDate(t.getDate() + d); return [t.getFullYear(), String(t.getMonth() + 1).padStart(2, '0'), String(t.getDate()).padStart(2, '0')].join('-'); };

/* ---------- saved progress: this device, plus the MuLabs account when signed in ---------- */
// Accounts are the MarketPlayground ones. The sign-in panel shows only once the API answers /v4/chess/status.
const API = ((['localhost', '127.0.0.1'].includes(location.hostname) && new URLSearchParams(location.search).get('api')) || 'https://marketplayground-backend-18mm.onrender.com').replace(/\/$/, '');
const fresh = () => ({ n: 0, rating: 1000, hist: [], themes: {}, miss: {}, days: {}, seen: [], lessons: {}, bot: 3, games: [], drills: {}, solved: {}, beat: {}, skip: {}, pos: 0 });
let S = { ...fresh(), ...ls.get('chess-s') }, apiOk = false, online = false, saving = false, dirty = false, timer = null, tok = ls.get('chess-tok');
const sync = (t) => { $('sync').textContent = t; };
async function api(path, opt = {}) {
  const r = await fetch(API + path, { ...opt, headers: { 'Content-Type': 'application/json', ...(tok ? { Authorization: 'Bearer ' + tok } : {}) } });
  let j = null; try { j = await r.json(); } catch {}
  return { ok: r.ok, status: r.status, j };
}
function save() {
  S.n++; S.days[today()] = (S.days[today()] || 0) + 1; ls.set('chess-s', S);
  if (online) { dirty = true; clearTimeout(timer); timer = setTimeout(push, 1500); }
}
function refresh() { $('pr').textContent = S.rating; if (!F) learnHome(); if (tab === 'progress') progress(); }
async function push() {
  if (!online || saving) return; saving = true;
  try {
    while (dirty && online) {
      dirty = false;
      const r = await api('/v4/chess/progress', { method: 'PUT', body: JSON.stringify({ data: JSON.parse(JSON.stringify(S)) }) });
      if (r.status === 409) {
        const v = r.j?.data ?? r.j?.detail?.data;
        if (v && (v.n || 0) > S.n) { S = { ...fresh(), ...v }; ls.set('chess-s', S); refresh(); sync('Your account had newer progress from another device, so that copy is loaded.'); continue; }
        throw new Error('conflict');
      }
      if (r.status === 401) { signedOut('Your sign-in ran out. Progress is kept on this device; sign in again to save it online.'); break; }
      if (!r.ok) throw new Error('save');
      sync('Progress saved to your account.');
    }
  } catch { dirty = true; sync('Saved on this device only: saving to your account failed. It will try again after your next move.'); }
  saving = false;
}
function acct() {
  $('acct').hidden = !apiOk || tab !== 'progress';
  $('acct-out').hidden = !!tok; $('acct-in').hidden = !tok; $('aw').textContent = ls.get('chess-who') || 'your account';
}
function signedOut(msg) { tok = null; online = false; ls.set('chess-tok', null); ls.set('chess-who', null); acct(); if (msg) sync(msg); }
async function loadRemote() {
  let r; try { r = await api('/v4/chess/progress'); } catch { sync('Signed in, but your saved progress did not load. Progress is kept on this device.'); return; }
  if (r.status === 401) { signedOut('Your sign-in ran out. Progress is kept on this device.'); return; }
  if (!r.ok) { sync('Signed in, but your saved progress did not load. Progress is kept on this device.'); return; }
  online = true; const v = r.j?.data, n = r.j?.n ?? v?.n ?? 0;
  if (v && n > S.n) { S = { ...fresh(), ...v }; ls.set('chess-s', S); refresh(); sync('Progress loaded from your account.'); }
  else if (S.n > n) { dirty = true; await push(); }
  else sync('Progress saved to your account.');
}
async function connect() {
  try { const r = await fetch(API + '/v4/chess/status'); if (!r.ok || !(await r.json())?.ok) return; } catch { return; }
  apiOk = true; acct(); if (tok) await loadRemote();
}
$('af').onsubmit = async (e) => {
  e.preventDefault(); const err = $('aerr'); err.hidden = true; $('ab').disabled = true;
  try {
    const r = await api('/v4/auth/login', { method: 'POST', body: JSON.stringify({ email: $('ae').value.trim(), password: $('ap').value }) });
    if (!r.ok || !r.j?.token) { err.textContent = typeof r.j?.detail === 'string' ? r.j.detail : 'Sign-in failed. Try again.'; err.hidden = false; return; }
    tok = r.j.token; ls.set('chess-tok', tok); ls.set('chess-who', r.j.account?.email || $('ae').value.trim()); $('ap').value = ''; acct(); await loadRemote();
  } catch { err.textContent = 'Could not reach the sign-in server. Check your connection and try again.'; err.hidden = false; }
  finally { $('ab').disabled = false; }
};
$('ao').onclick = () => { const t = tok; signedOut('Signed out. Your progress stays on this device and you can keep playing.'); fetch(API + '/v4/auth/logout', { method: 'POST', headers: { Authorization: 'Bearer ' + t } }).catch(() => {}); };

/* ---------- engine ---------- */
const val = (m, n) => m === 'mate' ? (n > 0 ? 10000 - n * 10 : -10000 - n * 10) : n;
const wp = (c) => 100 / (1 + Math.exp(-.00368208 * Math.max(-1500, Math.min(1500, c))));
const engine = (() => {
  let w = null, cb = null, chain = Promise.resolve(), dead = false, fail = null;
  const boot = () => { if (w || dead) return; try { w = new Worker('./engine.js'); w.onmessage = (e) => cb?.(String(e.data)); w.onerror = () => { dead = true; fail?.(); }; w.postMessage('uci'); } catch { dead = true; } };
  return {
    boot, get dead() { return dead; },
    go(fen, { depth = 11, ms = 0, multi = 1 } = {}) {
      const run = () => new Promise((res) => {
        boot(); if (dead) return res([]);
        const g = new Chess(fen); if (g.isGameOver()) return res([]);
        const L = []; fail = () => res([]);
        cb = (l) => {
          const m = l.match(/ multipv (\d+) .*?score (cp|mate) (-?\d+).*? pv (.+)/) || (multi === 1 && l.match(/()score (cp|mate) (-?\d+).*? pv (.+)/));
          if (m && !/bound/.test(l)) L[(+m[1] || 1) - 1] = { cp: val(m[2], +m[3]), mate: m[2] === 'mate' ? +m[3] : null, pv: m[4].trim().split(' '), m: m[4].split(' ')[0] };
          if (l.startsWith('bestmove')) { cb = null; res(L.filter(Boolean)); }
        };
        w.postMessage('setoption name MultiPV value ' + multi); w.postMessage('position fen ' + fen);
        w.postMessage('go ' + (ms ? 'movetime ' + ms : 'depth ' + depth));
      });
      return (chain = chain.then(run, run));
    },
  };
})();
const san = (fen, pv, n = 1) => { const g = new Chess(fen), o = []; for (const u of pv.slice(0, n)) try { o.push(g.move({ from: u.slice(0, 2), to: u.slice(2, 4), promotion: u[4] }).san); } catch { break; } return o; };
const uci = (g, u) => g.move({ from: u.slice(0, 2), to: u.slice(2, 4), promotion: u[4] });

/* ---------- board: one state per tab, drawn in 3D or flat ---------- */
const mk = () => ({ g: new Chess(), flip: false, sel: null, last: [], good: [], bad: [], can: null, on: null });
const B = { learn: mk(), puzzles: mk(), play: mk(), review: mk() };
let tab = 'learn', three = null, flat = ls.get('chess-flat') === true;
const cur = () => B[tab] || B.play;
const flatEl = $('flat'), host = $('b3');
flatEl.innerHTML = Array.from({ length: 64 }, () => '<button type="button"></button>').join('');
flatEl.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b && !e.pointerType) pick(b.dataset.s); }); // keyboard
{ let dn = null; const sq = (e) => document.elementFromPoint(e.clientX, e.clientY)?.closest('#flat button')?.dataset.s, end = () => { if (dn?.svg) dn.svg.style.transform = ''; dn = null; };
  flatEl.addEventListener('pointerdown', (e) => { const b = e.target.closest('button'); if (!b || dn) return; dn = { id: e.pointerId, s: b.dataset.s, x: e.clientX, y: e.clientY, far: false, svg: canGrab(b.dataset.s) ? b.querySelector('svg') : null }; try { flatEl.setPointerCapture(e.pointerId); } catch {} });
  flatEl.addEventListener('pointermove', (e) => { if (!dn || e.pointerId !== dn.id) return; const x = e.clientX - dn.x, y = e.clientY - dn.y; if (Math.hypot(x, y) > 12 && !dn.far) { dn.far = true; if (dn.svg) { const s = dn.s; lift(s); dn.svg = flatEl.querySelector(`[data-s=${s}] svg`); dn.svg.style.zIndex = 4; } } if (dn.far && dn.svg) dn.svg.style.transform = `translate(${x}px,${y}px) scale(1.25)`; });
  flatEl.addEventListener('pointerup', (e) => { if (!dn || e.pointerId !== dn.id) return; const d = dn, to = sq(e); end(); if (d.far && d.svg) drop(d.s, to); else pick(d.s); });
  flatEl.addEventListener('pointercancel', end); }
const NAME = { p: 'pawn', n: 'knight', b: 'bishop', r: 'rook', q: 'queen', k: 'king' };
function show() {
  const b = cur(), pieces = {}, dots = [];
  for (const r of b.g.board()) for (const p of r) if (p) pieces[p.square] = p.color + p.type;
  if (b.sel) for (const m of b.g.moves({ square: b.sel, verbose: true })) dots.push(m.to);
  const bad = [...b.bad]; if (b.g.inCheck()) for (const s in pieces) if (pieces[s] === b.g.turn() + 'k') bad.push(s);
  if (three && !flat) three.set({ pieces, flip: b.flip, sel: b.sel, dots, last: b.last, good: b.good, bad });
  else [...flatEl.children].forEach((el, i) => {
    const f = b.flip ? 7 - i % 8 : i % 8, r = b.flip ? (i >> 3) + 1 : 8 - (i >> 3), s = 'abcdefgh'[f] + r, p = pieces[s];
    el.dataset.s = s; el.className = [(f + r) % 2 ? 'l' : 'd', b.sel === s && 'sel', b.last.includes(s) && 'last', b.good.includes(s) && 'good', bad.includes(s) && 'bad', dots.includes(s) && (p ? 'ring' : 'dot')].filter(Boolean).join(' ');
    el.innerHTML = (p ? `<svg aria-hidden="true"><use href="#${p}"/></svg>` : '') + (i % 8 ? '' : `<i>${r}</i>`) + (i > 55 ? `<b>${'abcdefgh'[f]}</b>` : '');
    el.setAttribute('aria-label', s + (p ? ', ' + (p[0] === 'w' ? 'white ' : 'black ') + NAME[p[1]] : ''));
  });
}
const canGrab = (s) => { const b = cur(); return !!b.can && b.g.turn() === b.can && b.g.get(s)?.color === b.can; };
const targets = () => { const b = cur(); return b.sel ? b.g.moves({ square: b.sel, verbose: true }).map((m) => m.to) : []; };
function lift(s) { cur().sel = s; show(); }
function drop(from, to) { const b = cur(); b.sel = from; if (to && to !== from && targets().includes(to)) return pick(to); show(); if (to && to !== from) cannot(from); }
// A tap that cannot work always gets an answer.
function cannot(s) { const p = cur().g.get(s); tip(p ? `That ${NAME[p.type]} cannot go there. Marked squares are allowed.` : 'Tap one of your pieces first.'); }
let tipT = 0; function tip(t) { const e = $('tip'); e.textContent = t; e.hidden = false; clearTimeout(tipT); tipT = setTimeout(() => { e.hidden = true; }, 2200); }
function notNow() { if (tab === 'learn' && F) { tip(`Tap “${F.scr[F.at].label}” to go on.`); const e = $('goN'); e.classList.remove('nudge'); void e.offsetWidth; e.classList.add('nudge'); } else if (tab === 'learn') tip('Tap “Continue” below to start.'); }
async function pick(s) {
  const b = cur(); if (!b.can || b.g.turn() !== b.can) return notNow(); if (!s) return;
  const m = b.sel && b.g.moves({ square: b.sel, verbose: true }).find((q) => q.to === s);
  if (m) {
    const from = b.sel; let promotion; if (m.promotion) { promotion = await promo(b.can); if (!promotion) return; }
    b.sel = null; const fen = b.g.fen(), mv = b.g.move({ from, to: s, promotion });
    b.last = [mv.from, mv.to]; b.good = []; b.bad = []; show(); b.on?.(mv, fen);
  } else if (b.g.get(s)?.color === b.can) { b.sel = b.sel === s ? null : s; show(); if (b.sel && !targets().length) tip(`That ${NAME[b.g.get(s).type]} has no move right now.`); }
  else if (b.sel) cannot(b.sel); else tip('Tap one of your own pieces first.');
}
function promo(c) {
  const p = $('promo'); p.innerHTML = [...'qrbn'].map((t) => `<button type="button" data-t="${t}" aria-label="${NAME[t]}"><svg aria-hidden="true"><use href="#${c + t}"/></svg></button>`).join(''); p.hidden = false;
  return new Promise((r) => { p.onclick = (e) => { const t = e.target.closest('button')?.dataset.t; p.hidden = true; r(t); }; });
}
const put = (b, u) => { const m = typeof u === 'string' && /^[a-h][1-8][a-h][1-8]/.test(u) ? uci(b.g, u) : b.g.move(u); b.last = [m.from, m.to]; return m; };
const undo = (b) => { b.g.undo(); const h = b.g.history({ verbose: true }).at(-1); b.last = h ? [h.from, h.to] : []; b.good = []; b.bad = []; b.sel = null; };
const say = (id, html, tone = '') => { const e = $(id); e.className = 'say ' + tone; e.innerHTML = html; };
const btn = (id, t, c = '') => `<button type="button" id="${id}" class="${c}">${t}</button>`;
const top = () => scrollTo({ top: 0, behavior: 'smooth' });

/* ---------- learn ---------- */
let les = null;
const THEME = { mateIn1: 'Mate in 1', mateIn2: 'Mate in 2', fork: 'Forks', pin: 'Pins', skewer: 'Skewers', discoveredAttack: 'Discovered attacks', hangingPiece: 'Loose pieces', backRankMate: 'Back rank', deflection: 'Deflection', sacrifice: 'Sacrifices', kingsideAttack: 'Kingside attack', rookEndgame: 'Rook endings', pawnEndgame: 'Pawn endings', queenEndgame: 'Queen endings', promotion: 'Promotion', smotheredMate: 'Smothered mate' };
const TIP = { mateIn1: 'Check every check first.', mateIn2: 'Look for the check that leaves one reply.', fork: 'One piece, two targets.', pin: 'The pinned piece cannot really defend.', skewer: 'Hit the big piece, take what is behind it.', discoveredAttack: 'Moving one piece opened the line for another.', hangingPiece: 'Something was undefended. Count the defenders of every piece.', backRankMate: 'The king had no air behind its pawns.', deflection: 'A defender was dragged away from its job.', sacrifice: 'Material was given for something bigger.', kingsideAttack: 'More attackers than defenders near the king.', rookEndgame: 'Active rook first, pawns second.', pawnEndgame: 'The king is a fighting piece here.', queenEndgame: 'Checks decide queen endings.', promotion: 'The far pawn was the real threat.', smotheredMate: 'The king was boxed in by its own pieces.' };
const weak = () => Object.entries(S.themes).filter(([t, v]) => THEME[t] && v[1] >= 3).map(([t, v]) => [t, v[0] / v[1]]).sort((a, b) => a[1] - b[1]).filter((x) => x[1] < .7);
function nextUp() {
  const due = Object.entries(S.miss).filter(([, v]) => v[0] <= today()).length, w = weak(), solved = S.hist.length;
  const forW = w.map(([t]) => LESSONS.find((l) => l.themes.includes(t) && !S.lessons[l.id])).find(Boolean);
  const open = LESSONS.find((l) => l.part !== 'Basics' && !S.lessons[l.id]), lately = S.games.at(-1)?.day === today();
  if (!solved) return ['Start with five puzzles', 'They set your level. Everything after that adapts to you.', () => go('puzzles')];
  if (due) return [`Retry ${due} missed puzzle${due > 1 ? 's' : ''}`, 'Seeing a missed pattern again a day later is what makes it stick.', () => { go('puzzles'); nextPuzzle(); }];
  if (forW) return ['Lesson: ' + forW.title, `Picked because ${THEME[w[0][0]].toLowerCase()} cost you the most points lately.`, () => openLesson(forW.id)];
  if (!lately && S.games.length < Object.keys(S.lessons).length + 1) return ['Play one game', 'Use what you learned. Your opponent matches your recent results.', () => go('play')];
  if (open) return ['Lesson: ' + open.title, 'The next one in the library.', () => openLesson(open.id)];
  return ['Sharpen up with puzzles', 'The library is finished. Keep the patterns warm.', () => go('puzzles')];
}
/* Zero to Hero: what is done, what comes next */
const FLAT = STAGES.flatMap((s, i) => s[2].map((x, j) => ({ ...x, stage: i, first: !j })));
const itemDone = (x) => x.k === 'drill' ? !!S.drills[x.id] : x.k === 'lesson' ? !!S.lessons[x.id] : x.k === 'puzzles' ? (S.solved[x.t] || 0) >= x.n : x.k === 'beat' ? !!S.beat[x.n] : S.rating >= x.n;
const itemName = (x) => x.k === 'drill' ? DRILLS.find((d) => d.id === x.id).title : x.k === 'lesson' ? LESSONS.find((l) => l.id === x.id).title : x.k === 'puzzles' ? `Solve ${x.n} puzzles: ${THEME[x.t].toLowerCase()}` : x.k === 'beat' ? `Beat ${BOTS[x.n - 1][0]} without hints` : `Reach puzzle rating ${x.n}`;
const itemNote = (x) => itemDone(x) ? 'Done' : x.k === 'puzzles' ? `${S.solved[x.t] || 0}/${x.n}` : x.k === 'rating' ? S.rating : x.k === 'beat' ? 'Game' : x.k === 'drill' ? 'Drill' : 'Lesson';
const cleared = (i) => itemDone(FLAT[i]) || !!S.skip[FLAT[i].stage];
const after = (i) => { const all = FLAT.map((_, j) => j).filter((j) => !cleared(j)); return all.find((j) => j >= i) ?? all[0] ?? -1; };
const stageDone = (i) => !!S.skip[i] || STAGES[i][2].every(itemDone), stageAt = () => { const i = after(S.pos); return i < 0 ? -1 : FLAT[i].stage; };

function learnHome() {
  F = null; C = -1; ftok++; les = null; Object.assign(B.learn, mk());
  const n = FLAT.filter((_, i) => cleared(i)).length, i = after(S.pos), x = FLAT[i], at = stageAt(), [t, , f] = nextUp();
  $('s-learn').innerHTML = `<div class="next"><small>Zero to Hero${x ? `: stage ${at + 1} of ${STAGES.length}, ${STAGES[at][0]}` : ''}</small><h2>${x ? esc(itemName(x)) : 'You made it: Hero'}</h2><div class="pbar"><i style="width:${n / FLAT.length * 100}%"></i></div><p>${x ? `Step ${i + 1} of ${FLAT.length}. The coach explains it, shows it, then you try it.` : 'Every step is done.'}</p>${x ? btn('nx', n ? 'Continue' : 'Start from zero', 'main') : ''}</div>
  <div class="row">${btn('nt', 'Today’s pick: ' + esc(t), 'thin')}</div><h3>Your road to Hero</h3>` +
    STAGES.map(([name, d, items], i) => `<details class="stage" ${i === at ? 'open' : ''}><summary><b>${i + 1}. ${name}</b><em>${S.skip[i] && !items.every(itemDone) ? 'Skipped' : items.filter(itemDone).length + '/' + items.length}</em></summary><p class="mut">${d}</p><div class="list">${items.map((y) => `<button type="button" data-c="${FLAT.findIndex((q) => q.id === y.id)}"><span>${esc(itemName(y))}</span><em>${itemNote(y)}</em></button>`).join('')}</div>${stageDone(i) ? '' : `<button type="button" class="thin sk" data-k="${i}">I know this, skip the stage</button>`}</details>`).join('') +
    `<h3>Lesson library</h3><p class="mut">${LESSONS.filter((l) => S.lessons[l.id]).length} of ${LESSONS.length} lessons done.</p>` +
    ['Basics', 'Opening', 'Middlegame', 'Endgame'].map((p) => `<details class="stage"><summary><b>${p}</b><em>${LESSONS.filter((l) => l.part === p).length} lessons</em></summary><div class="list">` + LESSONS.filter((l) => l.part === p).map((l) => `<button type="button" data-l="${l.id}"><span>${l.title}</span><em>${S.lessons[l.id] === 2 ? 'Mastered' : S.lessons[l.id] ? 'Done' : l.steps.length + ' moves'}</em></button>`).join('') + '</div></details>').join('');
  if (x) $('nx').onclick = () => open(i, true); $('nt').onclick = f;
  const on = (q, fn) => $('s-learn').querySelectorAll(q).forEach((e) => { e.onclick = () => fn(e.dataset); });
  on('[data-l]', (d) => openLesson(d.l)); on('[data-c]', (d) => open(+d.c)); on('[data-k]', (d) => { S.skip[d.k] = 1; save(); learnHome(); top(); });
  courseBar(); if (tab === 'learn') show();
}

/* ---------- the guided player ----------
   Every step is a list of screens: Idea, Watch, Try, Recap. A screen has a phase, a text and an enter() that sets the board.
   The bar above the menu always holds the one thing to do next. */
let F = null, C = -1, ftok = 0;
const PH = ['Idea', 'Watch', 'Try', 'Recap'], side = (c) => c === 'w' ? 'White' : 'Black';
const openLesson = (id) => open(FLAT.findIndex((x) => x.id === id));
function open(i, intro = false) {
  const x = FLAT[i]; if (!x) return learnHome();
  if (S.pos !== i) { S.pos = i; ls.set('chess-s', S); }
  go('learn'); C = i; les = x.k === 'lesson' ? LESSONS.find((l) => l.id === x.id) : null;
  F = { x, i, scr: [], at: 0, helped: false };
  if (intro && x.first) F.scr.push(stageScreen(x.stage));
  if (x.k === 'lesson') lessonScreens(les); else if (x.k === 'drill') drillScreens(DRILLS.find((d) => d.id === x.id)); else taskScreen(x);
  $('s-learn').innerHTML = `<ol class="steps" id="lp"></ol><h2 id="lt"></h2><div id="ls" class="say" aria-live="polite"></div><div class="row" id="lr"></div>`;
  screen(0);
}
function screen(n) {
  const s = F.scr[n]; if (!s) return; F.at = n; ftok++;
  $('lp').hidden = !s.ph; $('lp').innerHTML = PH.map((p) => `<li ${p === s.ph ? 'aria-current="step"' : ''} class="${PH.indexOf(p) < PH.indexOf(s.ph) ? 'was' : ''}">${p}</li>`).join('');
  $('lt').textContent = s.title || itemName(F.x); $('lr').innerHTML = ''; s.label = 'Next'; s.act = null;
  Object.assign(B.learn, mk(), { flip: les?.side === 'b' }); if (s.text) say('ls', s.text); s.enter?.(ftok); courseBar(); show(); top();
}
const next = () => { const s = F.scr[F.at]; if (s.act) return s.act(); if (F.at < F.scr.length - 1) screen(F.at + 1); else forward(); };
function forward() { const i = after(C + 1); if (i < 0) return learnHome(); open(i, true); }
const extra = (id, t, fn) => { $('lr').insertAdjacentHTML('beforeend', btn(id, t, 'thin')); $(id).onclick = fn; };
const bn = (t, act) => { const s = F.scr[F.at]; s.label = t; s.act = act; courseBar(); };

function stageScreen(i) {
  const [name, d, items] = STAGES[i], prev = STAGES[i - 1];
  return { title: `Stage ${i + 1}: ${name}`, text: `${prev && stageDone(i - 1) ? `<b>Stage ${i} complete.</b> ${prev[3]}<br><br>` : ''}${i ? '' : 'Welcome. Each step works the same way: the coach explains an idea, shows it on the board, then you try it. Tap <b>Next</b> to move on.<br><br>'}${d} ${items.length} steps:<br>${items.map((x, j) => `${j + 1}. ${esc(itemName(x))}`).join('<br>')}`, enter() { bn('Start stage ' + (i + 1), () => screen(F.at + 1)); } };
}
function recap(html, how) {
  return { ph: 'Recap', enter() { const j = after(C + 1), y = FLAT[j]; say('ls', `${html()}${y ? `<br><br><b>Up next:</b> ${esc(itemName(y))}` : ''}`, 'ok'); bn(y ? 'Next step' : 'Finish', forward); extra('la', 'Practise again', () => { F.helped = false; screen(F.scr.findIndex((s) => s.ph === 'Try')); }); how?.(); } };
}

/* Lessons: the coach plays the moves first, then you do. */
function lessonScreens(L) {
  const start = L.fen || new Chess().fen(), n = L.steps.length, me = L.side, they = side(other(me)), P0 = [], c = new Chess(start);
  if (c.turn() !== me) { P0[0] = { from: c.fen(), reply: c.move(L.id === 'qgd' ? 'd4' : 'e4').lan }; }
  let g = c; L.steps.forEach(([m, , rep, nx], k) => { P0[k] = { ...P0[k], fen: g.fen() }; P0[k].mv = g.move(m); if (nx) { g = new Chess(nx); P0[k + 1] = { fresh: true }; } else if (rep) { const f = g.fen(), q = g.move(rep); if (k + 1 < n) P0[k + 1] = { from: f, reply: q.lan }; else P0[k].last = q.lan; } });
  P0.forEach((p) => { if (p.reply) { const q = new Chess(p.from); p.san = uci(q, p.reply).san; } });
  const b = B.learn, lead = (p) => p.san ? `${they} plays <b class="mv">${esc(p.san)}</b>. ` : p.fresh ? 'New position. ' : '';
  // Sets the position before step k; the opponent's reply is played on the board first.
  const setup = async (k, tk) => { const p = P0[k]; b.can = null; b.good = []; b.bad = []; b.last = []; b.sel = null; b.g = new Chess(p.reply ? p.from : p.fen); show(); if (p.reply) { await wait(450); if (tk !== ftok) return false; put(b, p.reply); show(); } await wait(p.reply ? 750 : 350); return tk === ftok; };
  F.scr.push({ ph: 'Idea', text: L.idea, enter() { b.g = new Chess(start); extra('lj', 'Skip to my turn', () => screen(F.scr.findIndex((s) => s.ph === 'Try'))); } });
  L.steps.forEach(([, why], k) => F.scr.push({ ph: 'Watch', async enter(tk) {
    say('ls', `<span class="mut">Move ${k + 1} of ${n}.</span> ${lead(P0[k])}You play <b>${esc(P0[k].mv.san)}</b>. ${why}`);
    if (!await setup(k, tk)) return; put(b, P0[k].mv.lan); b.good = [P0[k].mv.from, P0[k].mv.to]; show();
  } }));
  F.scr.push({ ph: 'Try', enter(tk) { attempt(0, tk); } });
  async function attempt(k, tk, note = '') {
    const [want, why, rep] = L.steps[k], w = P0[k].mv; let wrong = 0;
    const ask = (t) => say('ls', `<span class="mut">Move ${k + 1} of ${n}.</span> ${t}<b>Your turn.</b> ${want.startsWith('O-') ? 'Castle: move your king two squares.' : `Move your ${NAME[w.piece]}.`} Tap it, then a marked square, or drag it.`);
    const reveal = () => { F.helped = true; b.sel = null; b.good = [w.from, w.to]; show(); say('ls', `Play <b>${esc(w.san)}</b>: from ${w.from} to ${w.to}, both marked. ${why}`); };
    bn('Show me', reveal); say('ls', note + lead(P0[k])); if (!await setup(k, tk)) return; b.can = me; show(); ask(note + lead(P0[k]));
    b.on = async (mv, fen) => {
      b.can = null; const ok = mv.lan === w.lan || (w.san.endsWith('#') && b.g.isCheckmate());
      if (ok) {
        b.good = [mv.to]; b.bad = []; show(); say('ls', `<b>Right, ${esc(mv.san)}.</b> ${why}`, 'ok');
        if (k + 1 < n) { const nx = () => { if (tk === ftok) attempt(k + 1, tk); }; bn('Next move', nx); return; }
        if (rep) { await wait(700); if (tk !== ftok) return; put(b, P0[k].last); show(); }
        S.lessons[L.id] = Math.max(S.lessons[L.id] || 0, F.helped ? 1 : 2); save(); bn('Next', () => screen(F.at + 1)); return;
      }
      wrong++; F.helped = true; bn('Show me', reveal); say('ls', 'Let me check that move…');
      const aft = b.g.fen(), stale = b.g.isStalemate(), mate = b.g.isCheckmate(), [best] = await engine.go(fen, { depth: 11 }), [r] = await engine.go(aft, { depth: 11 }); if (tk !== ftok) return;
      const loss = best ? wp(best.cp) - (mate ? 100 : r ? 100 - wp(r.cp) : 50) : 99, rp = r ? san(aft, r.pv)[0] : '';
      const msg = stale ? `<b>${esc(mv.san)}</b> is stalemate: no legal move, no check, so it is a draw. ` : loss < 4 ? `<b>${esc(mv.san)}</b> is a decent move, but this lesson teaches another one. ` : `<b>${esc(mv.san)}</b> ${loss > 20 ? 'loses too much' : 'is weaker'}${rp ? `: ${they} answers <b>${esc(rp)}</b>` : ''}. `;
      if (loss >= 4 || stale) { b.bad = [mv.to]; show(); } await wait(700); if (tk !== ftok) return; undo(b); b.can = me; if (wrong > 1) b.good = [w.from]; show(); ask(msg);
    };
  }
  const th = L.themes.find((t) => THEME[t] && themeN(t) > 5);
  F.scr.push(recap(() => `<b>${F.helped ? 'Lesson done.' : 'Mastered: every move without help.'}</b> ${L.end}`, () => {
    b.g = new Chess(P0[n - 1].fen); put(b, P0[n - 1].mv.lan); const f = b.g.fen();
    if (L.play) extra('lf', 'Finish it against the engine', () => { go('play'); newGame({ fen: b.g.isGameOver() ? L.fen : f, side: me, level: 8 }); });
    else if (th) extra('ld', `More puzzles: ${THEME[th]}`, () => { $('pt').value = th; C = -1; go('puzzles'); nextPuzzle(); });
  }));
}

/* Piece drills: White moves every time, pawns stay put. */
const lone = (pl) => new Chess(pl + ' w - - 0 1', { skipValidation: true });
function solve(pl) { // shortest way to collect every pawn
  let q = [[pl, []]]; const seen = new Set([pl]);
  for (let d = 0; q.length && d < 9; d++) { const nq = []; for (const [p, path] of q) for (const m of lone(p).moves({ verbose: true })) { const a = m.after.split(' ')[0], w = [...path, m]; if (!/p/.test(a)) return w; if (!seen.has(a)) { seen.add(a); nq.push([a, w]); } } q = nq; }
  return null;
}
function drillScreens(dr) {
  const b = B.learn, pl0 = dr.fen.split(' ')[0], path = solve(pl0), name = dr.title.replace('The ', ''), total = pl0.match(/p/g).length, home = path[0].from; let n = 0;
  const step2 = path.findIndex((m) => m.captured);
  F.scr.push({ ph: 'Idea', text: dr.idea, enter() { b.g = lone(pl0); } },
    { ph: 'Watch', text: `The marked squares are everywhere this ${name} can go right now. A ring means it can capture there.`, enter() { b.g = lone(pl0); b.sel = home; } },
    { ph: 'Watch', text: `To capture, the ${name} lands on the enemy piece and takes its place. Watch it take a pawn.`, async enter(tk) { b.g = lone(pl0); for (let i = 0; i <= step2; i++) { await wait(900); if (tk !== ftok) return; b.g = lone(b.g.fen().split(' ')[0]); put(b, path[i].lan); b.good = [path[i].to]; show(); } } },
    { ph: 'Try', enter(tk) {
      n = 0; b.g = lone(pl0); b.can = 'w'; say('ls', `<b>Your turn.</b> Capture all ${total} black pawns. They do not move. Tap your ${name}, then a marked square, or drag it.`);
      const help = () => { const w = solve(b.g.fen().split(' ')[0]); if (!w) return screen(F.at); b.sel = null; b.good = [w[0].from, w[0].to]; show(); say('ls', `Move from <b>${w[0].from}</b> to <b>${w[0].to}</b>. Both squares are marked.`); };
      bn('Show me', help); extra('lo', 'Start over', () => screen(F.at));
      b.on = (mv) => {
        n++; const pl = b.g.fen().split(' ')[0], left = (pl.match(/p/g) || []).length; b.g = lone(pl); b.good = mv.captured ? [mv.to] : []; show();
        if (!left) { b.can = null; S.drills[dr.id] = Math.min(S.drills[dr.id] || 99, n); save(); $('lr').innerHTML = ''; say('ls', `<b>All ${total} captured</b> in ${n} moves.`, 'ok'); return bn('Next', () => screen(F.at + 1)); }
        if (!solve(pl)) { b.can = null; say('ls', `<b>Stuck.</b> The ${name} can no longer reach every pawn${name === 'pawn' ? ', because pawns never go back' : ''}.`, 'no'); return bn('Try again', () => screen(F.at)); }
        say('ls', `${mv.captured ? '<b>Got it.</b>' : 'Good.'} ${left} to go.`, mv.captured ? 'ok' : ''); bn('Show me', help);
      };
    } },
    recap(() => `<b>You know the ${name}.</b> ${n > path.length ? `You needed ${n} moves; ${path.length} is possible.` : 'That was the fewest moves possible.'}`, () => { b.g = lone(pl0.replace(/p/g, '1').replace(/\d+/g, (d) => { let t = [...d].reduce((a, q) => a + +q, 0); return t; })); }));
}
/* Puzzle goals and games get a short briefing, then hand over to their own tab. */
function taskScreen(x) {
  const game = x.k === 'beat', bot = game && BOTS[x.n - 1];
  F.scr.push({ title: itemName(x), text: game ? `<b>Time for a real game.</b> ${bot[0]}: ${bot[1].toLowerCase()}. You play White.<br><br>1. Put a pawn in the centre.<br>2. Bring out knights and bishops, then castle.<br>3. Before every move, ask what your opponent is attacking.<br><br>Using a hint means the win does not count. Taking a move back is fine.` : x.k === 'puzzles' ? `<b>Now use it.</b> Solve ${x.n} puzzles of this type without a hint. ${S.solved[x.t] ? `You have ${S.solved[x.t]} already. ` : ''}<br><br>What to look for: ${TIP[x.t]}` : `Your puzzle rating is <b>${S.rating}</b>. Solve mixed puzzles until it reaches <b>${x.n}</b>. This takes a while, so you can skip ahead and come back.`,
    enter() { bn(game ? 'Start the game' : 'Start puzzles', () => { if (game) { go('play'); newGame({ side: 'w', level: x.n }); } else { $('pt').value = x.t || ''; go('puzzles'); nextPuzzle(); top(); } }); extra('lk', 'Skip for now', forward); } });
}
/* The bar: one button for the next thing to do, on every course screen. */
function courseBar() {
  const x = FLAT[C], el = $('bar'); let label = '', act = null, note = x ? `Step ${C + 1} of ${FLAT.length}` : '';
  if (tab === 'learn' && F) { const s = F.scr[F.at]; label = s.label; act = next; }
  else if (tab === 'puzzles' && x && (x.k === 'puzzles' || x.k === 'rating')) {
    note = x.k === 'puzzles' ? `${Math.min(x.n, S.solved[x.t] || 0)} of ${x.n} solved` : `Rating ${S.rating} of ${x.n}`;
    if (itemDone(x)) { label = 'Next step'; act = forward; } else if (pdone) { label = 'Next puzzle'; act = () => { nextPuzzle(); top(); }; } else { label = 'Hint'; act = () => $('ph')?.click(); }
  } else if (tab === 'play' && x?.k === 'beat' && G && G.level === x.n) { if (G.over) { const won = itemDone(x); label = won ? 'Next step' : 'Play again'; act = won ? forward : () => newGame({ side: 'w', level: x.n }); } else { label = 'Skip'; act = forward; } }
  el.hidden = !act; document.body.classList.toggle('hasbar', !!act); if (!act) return;
  $('goT').textContent = itemName(x); $('goS').textContent = note; $('goN').textContent = label; $('goN').classList.toggle('thin', ['Show me', 'Hint', 'Skip'].includes(label)); $('goN').onclick = act;
  $('goB').onclick = () => { if (tab !== 'learn') { go('learn'); if (F) screen(0); else learnHome(); } else if (F && F.at) screen(F.at - 1); else { learnHome(); top(); } };
}

/* ---------- puzzles ---------- */
let P = null, pz = null, pi = 0, scored = false, hint = 0, ptok = 0;
const themeN = (t) => P ? P.filter((p) => p.t.split(' ').includes(t)).length : 99;
$('pt').innerHTML = '<option value="">Adaptive mix</option>' + Object.keys(TIP).map((t) => `<option value="${t}">${THEME[t]}</option>`).join('');
$('pt').onchange = () => nextPuzzle();
async function loadPuzzles() { try { P = await (await fetch('./puzzles.json')).json(); if (tab === 'puzzles' && !pz) nextPuzzle(); } catch { say('ps', 'The puzzles did not load. Reload the page to try again.', 'no'); } }
function choose() {
  const t = $('pt').value, due = !t && Object.entries(S.miss).filter(([, v]) => v[0] <= today()).map(([i]) => P.find((p) => p.id === i)).filter(Boolean);
  if (due && due.length) return [due[0], 'Second chance: you missed this one before.'];
  let pool = P.filter((p) => !S.seen.includes(p.id) && p.id !== pz?.id && (!t || p.t.split(' ').includes(t))), why = '';
  if (!pool.length) pool = P.filter((p) => !t || p.t.split(' ').includes(t));
  const w = weak().slice(0, 3); if (!t && w.length && Math.random() < .4) { const k = w[Math.random() * w.length | 0][0], q = pool.filter((p) => p.t.split(' ').includes(k) && Math.abs(p.r - S.rating) < 250); if (q.length) { pool = q; why = 'Chosen for you: this type has been costing you points.'; } }
  pool.sort((a, b) => Math.abs(a.r - S.rating) - Math.abs(b.r - S.rating)); return [pool[Math.random() * Math.min(12, pool.length) | 0], why];
}
async function nextPuzzle() {
  if (!P) return say('ps', 'Loading puzzles…');
  const k = ++ptok, [p, why] = choose(); pz = p; pi = 1; scored = false; hint = 0;
  const g = new Chess(p.f), me = g.turn() === 'w' ? 'b' : 'w'; Object.assign(B.puzzles, mk(), { g, flip: me === 'b', on: puzzleMove });
  $('pr').textContent = S.rating; say('ps', why || 'Watch the last move.'); pbtn(); if (tab === 'puzzles') show();
  await wait(800); if (k !== ptok) return;
  put(B.puzzles, p.m.split(' ')[0]); B.puzzles.can = me; if (tab === 'puzzles') show();
  say('ps', `${why ? why + ' ' : ''}<b>${me === 'w' ? 'White' : 'Black'} to move.</b> Find the best move.`);
}
let pdone = false;
function pbtn(done) {
  pdone = !!done; courseBar();
  $('pb').innerHTML = done ? btn('pn', 'Next puzzle', 'main') + btn('pg', 'Replay', 'thin') : btn('ph', 'Hint', 'thin') + btn('px', 'Show solution', 'thin');
  if (done) { $('pn').onclick = () => { nextPuzzle(); top(); }; $('pg').onclick = async () => { const k = ++ptok, b = B.puzzles; b.g = new Chess(pz.f); b.good = b.bad = b.last = []; show(); for (const m of pz.m.split(' ')) { await wait(900); if (k !== ptok) return; put(b, m); show(); } }; return; }
  $('ph').onclick = () => { if (!B.puzzles.can) return; score(0); const m = pz.m.split(' ')[pi]; hint++; B.puzzles.good = hint > 1 ? [m.slice(0, 2), m.slice(2, 4)] : [m.slice(0, 2)]; show(); say('ps', hint > 1 ? 'Move it to the marked square.' : 'This piece makes the move. Where does it go?'); };
  $('px').onclick = async () => { const b = B.puzzles; if (!b.can) return; score(0); b.can = null; b.sel = null; const k = ++ptok, ms = pz.m.split(' '); for (; pi < ms.length; pi++) { put(b, ms[pi]); show(); await wait(850); if (k !== ptok) return; } finish(false); };
}
function score(ok) {
  if (scored) return; scored = true;
  const K = S.hist.length < 15 ? 90 : S.hist.length < 50 ? 45 : 24, e = 1 / (1 + 10 ** ((pz.r - S.rating) / 400));
  const was = S.miss[pz.id]; if (!was) S.rating = Math.max(400, Math.round(S.rating + K * (ok - e)));
  S.hist.push(S.rating); S.hist = S.hist.slice(-400); if (!S.seen.includes(pz.id)) S.seen.push(pz.id); S.seen = S.seen.slice(-2500);
  for (const t of pz.t.split(' ')) if (THEME[t]) { if (ok) S.solved[t] = (S.solved[t] || 0) + 1; const v = S.themes[t] ||= [0, 0]; v[0] += ok; v[1]++; if (v[1] > 30) { v[0] *= .5; v[1] *= .5; } }
  if (!ok) S.miss[pz.id] = [today(1), 0]; else if (was) { if (was[1] >= 2) delete S.miss[pz.id]; else S.miss[pz.id] = [today(was[1] ? 7 : 3), was[1] + 1]; }
  $('pr').textContent = S.rating; save();
}
function finish(ok) {
  B.puzzles.can = null; const t = pz.t.split(' ').find((x) => TIP[x]);
  say('ps', `<b>${ok ? 'Solved.' : 'That is the solution.'}</b> ${t ? THEME[t] + ': ' + TIP[t] : ''} <span class="mut">Puzzle rating ${pz.r}.</span>${S.miss[pz.id] ? ' It will come back so you can try again.' : ''}`, ok ? 'ok' : ''); pbtn(true);
}
async function puzzleMove(mv) {
  const b = B.puzzles, ms = pz.m.split(' '), k = ptok;
  if (mv.lan === ms[pi] || b.g.isCheckmate()) {
    pi++; b.good = [mv.to]; show(); if (pi >= ms.length || b.g.isCheckmate()) { score(1); return finish(true); }
    b.can = null; say('ps', '<b>Yes.</b> Keep going.', 'ok'); await wait(600); if (k !== ptok) return;
    put(b, ms[pi++]); b.good = []; b.can = b.g.turn(); hint = 0; show(); return;
  }
  score(0); b.can = null; b.bad = [mv.to]; show(); say('ps', `<b>${esc(mv.san)}</b> is not it. Checking why…`, 'no');
  const f = b.g.fen(), [r] = await engine.go(f, { depth: 10 }); if (k !== ptok) return; await wait(400); if (k !== ptok) return;
  undo(b); b.can = b.g.turn(); show(); say('ps', `<b>${esc(mv.san)}</b> is not it${r ? ': the answer is <b>' + esc(san(f, r.pv)[0]) + '</b>' : ''}. Look at checks, captures, then threats.`, 'no');
}

/* ---------- play ---------- */
const BOTS = [['Pip', 'Just learned the rules', 260], ['Olive', 'Grabs everything she can', 170, 'grab'], ['Bruno', 'Attacks before he is ready', 115, 'attack'], ['Marta', 'Solid, misses tactics', 75], ['Theo', 'Punishes loose pieces', 45, 'grab'], ['Ines', 'Sharp and patient', 22], ['Viktor', 'Rarely slips', 8], ['The Engine', 'Full strength', 0]];
let newGame, G = null, gtok = 0, prev = null, clk = null;
$('gl').innerHTML = '<option value="0">Adaptive: matches your results</option>' + BOTS.map((b, i) => `<option value="${i + 1}">${i + 1}. ${b[0]}: ${b[1]}</option>`).join('');
function other(c) { return c === 'w' ? 'b' : 'w'; }
const fmt = (s) => (s = Math.max(0, Math.ceil(s)), (s / 60 | 0) + ':' + String(s % 60).padStart(2, '0'));
$('gs').onclick = () => newGame({ side: $('gc').value === 'r' ? (Math.random() < .5 ? 'w' : 'b') : $('gc').value, level: +$('gl').value || Math.round(S.bot), adapt: $('gl').value === '0', mins: +$('gt').value, coach: $('ga').checked });
newGame = function ({ fen, side, level, adapt = false, mins = 0, coach = true, moves = [], left }) {
  gtok++; prev = null; G = { side, level, adapt, mins, coach, fen, left: left || { w: mins * 60, b: mins * 60 }, over: null };
  const b = B.play; Object.assign(b, mk(), { g: fen ? new Chess(fen) : new Chess(), flip: side === 'b', on: gameMove }); for (const m of moves) put(b, m);
  $('gsetup').hidden = true; $('glive').hidden = false; say('gx', `You are ${side === 'w' ? 'White' : 'Black'} against <b>${BOTS[level - 1][0]}</b>.`); bar(null); top(); clearInterval(clk); let t0 = performance.now();
  clk = setInterval(() => { const t = performance.now(), d = (t - t0) / 1000; t0 = t; if (!G || G.over || !G.mins || G.hold || b.g.history().length < 1) return; const c = b.g.turn(); G.left[c] -= d; clocks(); if (G.left[c] <= 0) end(c === G.side ? 'loss' : 'win', 'on time'); }, 250);
  turn();
};
const clocks = () => { $('ct').textContent = G.mins ? fmt(G.left[other(G.side)]) : ''; $('cb').textContent = G.mins ? fmt(G.left[G.side]) : ''; };
function bar(cp) { $('ev').hidden = tab !== 'play' || !G || !G.coach; if (cp != null) { $('evf').style.width = wp(cp) + '%'; $('evt').textContent = Math.abs(cp) > 9000 ? 'Mate' : (cp > 0 ? '+' : '') + (cp / 100).toFixed(1); } }
function sheet() {
  const b = B.play, n = { p: 8, n: 2, b: 2, r: 2, q: 1 }, V = { p: 1, n: 3, b: 3, r: 5, q: 9 }, have = { w: {}, b: {} }; let bal = 0;
  for (const r of b.g.board()) for (const p of r) if (p && p.type !== 'k') { have[p.color][p.type] = (have[p.color][p.type] || 0) + 1; bal += (p.color === G.side ? 1 : -1) * V[p.type]; }
  const lost = (c) => G.fen ? '' : Object.keys(n).map((t) => `<svg aria-hidden="true"><use href="#${c + t}"/></svg>`.repeat(Math.max(0, n[t] - (have[c][t] || 0)))).join('');
  $('pt1').innerHTML = `<b>${BOTS[G.level - 1][0]}</b>${lost(G.side)}${bal < 0 ? '+' + -bal : ''}`; $('pt2').innerHTML = `<b>You</b>${lost(other(G.side))}${bal > 0 ? '+' + bal : ''}`; clocks();
  const h = b.g.history(); $('gm').textContent = h.map((m, i) => (i % 2 ? '' : (i / 2 + 1) + '. ') + m).join(' ') || 'No moves yet.'; $('gm').scrollLeft = 1e6;
  ls.set('chess-game', G.over ? null : { ...G, hold: false, moves: h });
}
function gbtn() {
  courseBar();
  $('gb').innerHTML = G.over ? btn('gr', 'Review this game', 'main') + btn('gn', 'New game', 'thin') : btn('gh', 'Hint', 'thin') + btn('gu', 'Take back', 'thin') + btn('gq', 'Resign', 'thin');
  if (G.over) { $('gn').onclick = () => { G = null; $('gsetup').hidden = false; $('glive').hidden = true; $('ev').hidden = true; Object.assign(B.play, mk()); show(); }; $('gr').onclick = () => { const pgn = B.play.g.pgn(), s = G.side; go('review'); review(pgn, s); }; return; }
  const b = B.play;
  $('gh').onclick = async () => { if (!b.can) return; const k = gtok, f = b.g.fen(), [r] = await engine.go(f, { depth: 12 }); if (k !== gtok || !r || b.g.fen() !== f) return; G.adapt = false; G.hint = true; b.good = [r.m.slice(0, 2), r.m.slice(2, 4)]; show(); say('gx', `Try <b>${esc(san(f, r.pv)[0])}</b>. The idea: ${esc(san(f, r.pv, 4).join(' '))}.`); };
  $('gu').onclick = back; let sure = false; $('gq').onclick = () => { if (!sure) { sure = true; $('gq').textContent = 'Tap again to resign'; return; } end('loss', 'by resignation'); };
}
function back() { const b = B.play; if (!G || G.over || !b.g.history().length) return; gtok++; G.hold = false; G.adapt = false; undo(b); if (b.g.turn() !== G.side && b.g.history().length) undo(b); say('gx', 'Taken back. What does your opponent want here?'); turn(); }
async function turn() {
  const b = B.play, k = ++gtok; sheet(); gbtn(); if (tab === 'play') show(); if (check()) return;
  if (b.g.turn() === G.side) { b.can = G.side; if (tab === 'play') show(); prev = null; const f = b.g.fen(), [r] = await engine.go(f, { depth: 11 }); if (k === gtok && r) { prev = r; if (G.coach) bar(G.side === 'w' ? r.cp : -r.cp); } return; }
  b.can = null; const f = b.g.fen(), t0 = performance.now(), L = G.level, l = await engine.go(f, L === 8 ? { ms: 1200 } : { depth: L > 5 ? 10 : 8, multi: L === 7 ? 4 : 10 });
  if (k !== gtok) return; if (!l.length) { say('gx', 'The chess engine did not start on this device. Lessons and puzzles still work.', 'no'); return; }
  if (G.coach && prev && !G.waived) {
    const loss = wp(prev.cp) - (100 - wp(l[0].cp)); bar(G.side === 'w' ? -l[0].cp : l[0].cp);
    if (loss > 20) { G.hold = true; const m = b.g.history().at(-1); say('gx', `Careful: <b>${esc(m)}</b> runs into <b>${esc(san(f, l[0].pv)[0])}</b>. Want to rethink it?`, 'no'); $('gb').innerHTML = btn('g1', 'Take it back', 'main') + btn('g2', 'Play on', 'thin'); $('g1').onclick = back; $('g2').onclick = () => { G.hold = false; G.waived = true; turn(); }; return; }
  }
  G.waived = false; const T = BOTS[L - 1][2], st = BOTS[L - 1][3]; let c = l[0];
  if (T) { const w = l.map((x) => { const s = san(f, x.pv)[0] || ''; return Math.exp((Math.max(-900, Math.min(900, x.cp)) - Math.max(-900, Math.min(900, l[0].cp)) + (st === 'grab' && s.includes('x') ? T * .7 : 0) + (st === 'attack' && /\+|^Q/.test(s) ? T * .8 : 0)) / T); }); let r = Math.random() * w.reduce((a, x) => a + x, 0); c = l[w.findIndex((x) => (r -= x) <= 0)] || l[0]; }
  await wait(Math.max(0, 650 - (performance.now() - t0))); if (k !== gtok || G.over) return;
  const m = put(b, c.m); say('gx', `${BOTS[L - 1][0]} played <b>${esc(m.san)}</b>.${b.g.inCheck() ? ' You are in check.' : ''}`); turn();
}
function gameMove() { B.play.can = null; turn(); }
function check() {
  const g = B.play.g; if (!g.isGameOver()) return false;
  if (g.isCheckmate()) end(g.turn() === G.side ? 'loss' : 'win', 'by checkmate'); else end('draw', g.isStalemate() ? 'by stalemate' : g.isInsufficientMaterial() ? 'not enough pieces to mate' : 'by repetition or the 50-move rule'); return true;
}
function end(r, how) {
  if (!G || G.over) return; gtok++; G.over = r; B.play.can = null; clearInterval(clk);
  if (G.adapt) S.bot = Math.max(1, Math.min(8, S.bot + (r === 'win' ? .6 : r === 'loss' ? -.5 : .1)));
  const first = r === 'win' && !G.fen && !G.hint && !S.beat[G.level]; if (first) S.beat[G.level] = 1;
  if (!G.fen && B.play.g.history().length > 5) { S.games.push({ day: today(), pgn: B.play.g.pgn(), side: G.side, bot: BOTS[G.level - 1][0], result: r }); S.games = S.games.slice(-25); } save();
  sheet(); gbtn(); say('gx', `<b>${r === 'win' ? 'You won' : r === 'loss' ? 'You lost' : 'Draw'}</b> ${how}.${G.adapt ? ` Next adaptive opponent: ${BOTS[Math.round(S.bot) - 1][0]}.` : ''}${first ? ' That counts in Zero to Hero.' : ''}`, r === 'win' ? 'ok' : ''); if (tab === 'play') show();
}

/* ---------- review ---------- */
let R = null, rtok = 0;
const LAB = [[25, 'Blunder', 'no'], [12, 'Mistake', 'no'], [6, 'Inaccuracy', ''], [-999, 'Good', 'ok']];
function reviewHome() {
  $('rh').innerHTML = S.games.length ? '<h3>Your games</h3><div class="list">' + S.games.map((g, i) => `<button type="button" data-i="${i}"><span>${g.result === 'win' ? 'Won' : g.result === 'loss' ? 'Lost' : 'Drew'} against ${esc(g.bot)}</span><em>${esc(g.day)}</em></button>`).reverse().join('') + '</div>' : '<p class="mut">Games you finish here will be listed for review.</p>';
  $('rh').querySelectorAll('button').forEach((b) => { b.onclick = () => { const g = S.games[b.dataset.i]; review(g.pgn, g.side); top(); }; });
}
$('rg').onclick = () => { review($('rp').value.trim(), $('rc').value); };
async function review(pgn, side) {
  const k = ++rtok, g = new Chess(); try { g.loadPgn(pgn); } catch { return say('rs', 'I could not read that game. Copy the full PGN, including the move numbers.', 'no'); }
  const mv = g.history({ verbose: true }); if (!mv.length) return say('rs', 'There are no moves in that game.', 'no');
  $('rl').hidden = true; const fens = [mv[0].before, ...mv.map((m) => m.after)], ev = []; Object.assign(B.review, mk(), { g: new Chess(fens[0]), flip: side === 'b' }); show();
  for (let i = 0; i < fens.length; i++) { say('rs', `Studying move ${Math.ceil(i / 2)} of ${Math.ceil(mv.length / 2)}…`); const c = new Chess(fens[i]), [r] = await engine.go(fens[i], { depth: 10 }); if (k !== rtok) return; if (!r && !c.isGameOver()) return say('rs', 'The chess engine did not start on this device.', 'no'); ev.push(r || { cp: c.isCheckmate() ? -10000 : 0, pv: [] }); }
  let sum = 0, n = 0; const M = mv.map((m, i) => { const loss = Math.max(0, wp(ev[i].cp) - (100 - wp(ev[i + 1].cp))), best = san(fens[i], ev[i].pv)[0], lab = best === m.san ? ['', 'Best', 'ok'] : LAB.find((x) => loss >= x[0]); if (m.color === side) { sum += Math.max(0, Math.min(100, 103.17 * Math.exp(-.04354 * loss) - 3.17)); n++; } return { m, loss, best, lab, fen: fens[i], pv: ev[i].pv, w: wp(m.color === 'w' ? -ev[i + 1].cp : ev[i + 1].cp) * -1 + 100 }; });
  M.forEach((x, i) => { x.w = wp((x.m.color === 'w' ? -1 : 1) * ev[i + 1].cp); });
  R = { M, side, i: -1, acc: n ? Math.round(sum / n) : 0 }; const bad = M.filter((x) => x.m.color === side && x.loss >= 12);
  say('rs', `Accuracy <b>${R.acc}%</b>. ${bad.length ? `${bad.length} key moment${bad.length > 1 ? 's' : ''} to fix. Start with the worst one.` : 'No serious mistakes. Well played.'}`, 'ok');
  $('rl').hidden = false; $('rm').innerHTML = M.map((x, i) => `<button type="button" data-i="${i}" class="${x.m.color === side ? x.lab[2] : ''}">${i % 2 ? '' : (i / 2 + 1) + '. '}${esc(x.m.san)}</button>`).join('');
  $('rgraph').innerHTML = `<polygon points="0,100 ${M.map((x, i) => (M.length > 1 ? i / (M.length - 1) * 300 : 0).toFixed(1) + ',' + (100 - x.w).toFixed(1)).join(' ')} 300,100"/><line x1="0" y1="50" x2="300" y2="50"/>`;
  $('rm').querySelectorAll('button').forEach((b) => { b.onclick = () => at(+b.dataset.i); }); at(bad.length ? M.indexOf(bad.reduce((a, x) => x.loss > a.loss ? x : a)) : 0, true);
}
function at(i, keep) {
  if (!R) return; i = Math.max(0, Math.min(R.M.length - 1, i)); R.i = i; const x = R.M[i], b = B.review, mine = x.m.color === R.side;
  Object.assign(b, { g: new Chess(x.m.after), last: [x.m.from, x.m.to], good: [], bad: mine && x.loss >= 12 ? [x.m.to] : [], can: null, sel: null }); show();
  say('rd', `<b>${esc(x.m.san)}</b>: ${x.lab[1]}.${x.best && x.best !== x.m.san && x.loss >= 6 ? ` Best was <b>${esc(x.best)}</b> (${esc(san(x.fen, x.pv, 5).join(' '))}).` : ''}`, x.lab[2]);
  $('rm').querySelectorAll('button').forEach((e, j) => { e.toggleAttribute('aria-current', j === i); if (j === i) $('rm').scrollTo({ left: e.offsetLeft - 120 }); });
  $('rx').hidden = !(mine && x.loss >= 6); if (keep && !$('rx').hidden) say('rd', `<b>${esc(x.m.san)}</b> was your biggest slip. Can you find something better?`, 'no');
}
$('r1').onclick = () => at(R.i - 1); $('r2').onclick = () => at(R.i + 1);
$('r3').onclick = () => { const b = B.review; let j = R.M.findIndex((x, i) => i > R.i && x.m.color === R.side && x.loss >= 12); if (j < 0) j = R.M.findIndex((x) => x.m.color === R.side && x.loss >= 12); if (j < 0) return say('rd', 'No mistakes to visit.', 'ok'); at(j); };
$('rx').onclick = () => {
  const x = R.M[R.i], b = B.review; const set = () => { Object.assign(b, { g: new Chess(x.fen), last: [], good: [], bad: [], sel: null, can: R.side }); show(); }; set(); top(); say('rd', '<b>Your move.</b> Play something better.');
  b.on = async (mv) => { b.can = null; const i = R.i, f = b.g.fen(), [r] = await engine.go(f, { depth: 11 }), [o] = await engine.go(x.fen, { depth: 11 }); if (R.i !== i) return; const loss = wp(o.cp) - (b.g.isCheckmate() ? 100 : r ? 100 - wp(r.cp) : 50); if (loss < 5) { b.good = [mv.to]; show(); say('rd', `<b>${esc(mv.san)}</b> is much better. Remember what you looked at this time.`, 'ok'); } else { say('rd', `<b>${esc(mv.san)}</b> still has a problem${r ? ': <b>' + esc(san(f, r.pv)[0]) + '</b>' : ''}. Try again.`, 'no'); await wait(900); if (R.i === i) set(); } };
};

/* ---------- progress ---------- */
function progress() {
  let run = 0; for (let d = S.days[today()] ? 0 : -1; S.days[today(d)]; d--) run++;
  const t = Object.entries(S.themes).filter(([k, v]) => THEME[k] && v[1] >= 1).map(([k, v]) => [k, Math.round(v[0] / v[1] * 100), v[1]]).sort((a, b) => a[1] - b[1]), h = S.hist.slice(-80), lo = Math.min(...h) - 20, hi = Math.max(...h) + 20;
  const w = S.games.filter((g) => g.result === 'win').length;
  $('s-progress').innerHTML = `<h2>Your progress</h2><div class="fig"><p><b>${S.rating}</b>puzzle rating</p><p><b>${run}</b>day streak</p><p><b>${Object.keys(S.lessons).length}/${LESSONS.length}</b>lessons</p><p><b>${stageAt() < 0 ? 'Hero' : stageAt() + 1 + '/' + STAGES.length}</b>Zero to Hero stage</p><p><b>${w}/${S.games.length}</b>games won</p></div>` +
    (h.length > 1 ? `<svg class="graph" viewBox="0 0 300 100" preserveAspectRatio="none" role="img" aria-label="Puzzle rating from ${h[0]} to ${h.at(-1)}"><polyline points="${h.map((v, i) => (i / (h.length - 1) * 300).toFixed(1) + ',' + (100 - (v - lo) / (hi - lo) * 100).toFixed(1)).join(' ')}"/></svg>` : '<p>Solve a few puzzles and your rating line starts here.</p>') +
    `<h3>By pattern, weakest first</h3>` + (t.length ? t.map(([k, p, n]) => `<button type="button" class="tb" data-t="${k}"><span>${THEME[k]}</span><i><u style="width:${p}%"></u></i><em>${p}%</em></button>`).join('') + '<p class="mut">Tap a pattern to drill it. The adaptive mix already leans towards the weak ones.</p>' : '<p class="mut">This fills in as you solve puzzles.</p>') +
    '<p class="mut credit">Version ${VERSION}. This rating is for this trainer only and will differ from other sites. Puzzles: Lichess open database (CC0). Engine: <a href="https://github.com/nmrugg/stockfish.js">Stockfish.js</a> (GPL v3). Flat pieces: Colin M.L. Burnett.</p>';
  $('s-progress').querySelectorAll('[data-t]').forEach((b) => { b.onclick = () => { $('pt').value = b.dataset.t; go('puzzles'); nextPuzzle(); }; });
}

/* ---------- navigation ---------- */
function go(t) {
  if (!['learn', 'puzzles', 'play', 'review', 'progress'].includes(t)) t = 'learn'; tab = t;
  for (const x of ['learn', 'puzzles', 'play', 'review', 'progress']) $('s-' + x).hidden = x !== t;
  document.querySelectorAll('nav a').forEach((a) => a.toggleAttribute('aria-current', a.hash === '#' + t));
  document.body.classList.toggle('noboard', t === 'progress'); $('promo').hidden = true;
  $('p1').hidden = $('p2').hidden = !(t === 'play' && G); bar(null);
  if (location.hash.slice(1) !== t) history.replaceState(null, '', '#' + t);
  acct(); if (t === 'progress') progress(); else { three?.size(); show(); }
  if (t === 'puzzles' && !pz) nextPuzzle(); if (t === 'review') reviewHome(); if (t === 'learn' && !F) learnHome(); courseBar();
}
const oldNew = newGame; newGame = function (o) { oldNew(o); $('p1').hidden = $('p2').hidden = tab !== 'play'; bar(null); };
addEventListener('hashchange', () => { if (location.hash.slice(1) !== tab) { go(location.hash.slice(1)); scrollTo(0, 0); } });
document.querySelectorAll('nav a').forEach((a) => { a.onclick = (e) => { e.preventDefault(); if (a.hash === '#learn' && tab === 'learn') learnHome(); else go(a.hash.slice(1)); scrollTo(0, 0); }; });
const view = () => { host.hidden = flat; flatEl.hidden = !flat; $('v1').textContent = flat ? '3D board' : 'Flat board'; $('v2').hidden = flat; if (!flat) three?.size(); show(); };
$('v1').onclick = () => { if (!three) return; flat = !flat; ls.set('chess-flat', flat); view(); };
$('v2').onclick = () => three?.tilt(); $('v3').onclick = () => { cur().flip = !cur().flip; show(); };

const want = flat; flat = true; view(); const saved = ls.get('chess-game');
const begin = () => { if (saved?.side && saved.level) { try { newGame(saved); } catch { G = null; } } go(location.hash.slice(1) || 'learn'); };
begin();
connect().catch(() => {}); loadPuzzles();
import('./board3d.js').then((m) => { three = m.board3d(host, { canGrab, targets, lift, drop, tap: pick }); window.chessBoard = three; window.chessState = () => ({ tab, sel: cur().sel, can: cur().can, good: cur().good, fen: cur().g.fen() }); flat = want; view(); }).catch(() => { $('v1').hidden = true; }).finally(() => setTimeout(engine.boot, 1200));
