// 3D board: carved pieces built from lathe profiles, drawn only when something changes.
import * as T from './three.js';

const V = (a) => a.map(([x, y]) => new T.Vector2(x, y));
const BASE = [[0, 0], [.37, 0], [.385, .03], [.385, .08], [.35, .11], [.335, .13], [.34, .16], [.31, .2], [.24, .24]];
const PROFILE = {
  p: [...BASE, [.17, .31], [.125, .42], [.115, .52], [.2, .55], [.205, .575], [.13, .6], [.15, .63], [.19, .69], [.205, .76], [.19, .83], [.14, .89], [.07, .925], [0, .935]],
  r: [...BASE, [.225, .32], [.2, .5], [.195, .66], [.27, .7], [.28, .73], [.28, .9], [.2, .9], [.2, .83], [0, .83]],
  b: [...BASE, [.17, .34], [.125, .5], [.11, .7], [.21, .74], [.215, .77], [.13, .8], [.15, .84], [.195, .92], [.2, 1], [.165, 1.1], [.1, 1.19], [.045, 1.24], [.06, 1.27], [.055, 1.31], [0, 1.335]],
  q: [...BASE, [.2, .33], [.145, .55], [.125, .85], [.22, .89], [.23, .92], [.14, .95], [.16, 1.02], [.215, 1.15], [.255, 1.26], [.235, 1.275], [.16, 1.24], [.1, 1.3], [.05, 1.33], [.075, 1.36], [.07, 1.41], [0, 1.435]],
  k: [...BASE, [.21, .33], [.155, .55], [.135, .9], [.235, .94], [.245, .97], [.15, 1], [.165, 1.08], [.215, 1.24], [.225, 1.3], [.2, 1.33], [.1, 1.38], [.05, 1.4], [0, 1.41]],
  n: [...BASE, [.27, .25], [.27, .29], [0, .3]],
};

function parts() {
  const g = {};
  for (const k in PROFILE) g[k] = [new T.LatheGeometry(V(PROFILE[k]), 44)];
  const at = (geo, x, y, z) => (geo.translate(x, y, z), geo);
  for (let i = 0; i < 6; i++) {
    const a = i * Math.PI / 3, m = new T.BoxGeometry(.13, .1, .085);
    m.translate(0, .94, .236); m.rotateY(a); g.r.push(m);
  }
  for (let i = 0; i < 8; i++) {
    const a = i * Math.PI / 4;
    g.q.push(at(new T.SphereGeometry(.036, 12, 10), Math.sin(a) * .235, 1.295, Math.cos(a) * .235));
  }
  g.k.push(at(new T.BoxGeometry(.065, .24, .055), 0, 1.51, 0), at(new T.BoxGeometry(.18, .062, .055), 0, 1.535, 0));
  const s = new T.Shape();
  s.moveTo(-.23, 0);
  s.bezierCurveTo(-.3, .28, -.27, .56, -.08, .71);
  s.lineTo(-.045, .83); s.lineTo(.02, .73);
  s.bezierCurveTo(.12, .69, .17, .6, .31, .44);
  s.bezierCurveTo(.35, .39, .33, .31, .27, .3);
  s.bezierCurveTo(.21, .29, .18, .36, .06, .36);
  s.bezierCurveTo(.02, .26, .2, .18, .22, 0);
  s.lineTo(-.23, 0);
  const h = new T.ExtrudeGeometry(s, { depth: .15, bevelEnabled: true, bevelThickness: .055, bevelSize: .035, bevelSegments: 5, curveSegments: 18 });
  h.translate(0, .3, -.075); h.rotateY(Math.PI / 2);
  g.n.push(h);
  for (const x of [-.13, .13]) g.n.push(at(new T.SphereGeometry(.026, 10, 8), x, .87, -.09));
  return g;
}

function boardTexture(flip) {
  const N = 1360, B = 40, Q = 160, c = document.createElement('canvas');
  c.width = c.height = N;
  const x = c.getContext('2d');
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const wood = (X, Y, W, H, base, line) => {
    x.save(); x.beginPath(); x.rect(X, Y, W, H); x.clip();
    x.fillStyle = base; x.fillRect(X, Y, W, H); x.strokeStyle = line;
    for (let i = 0; i < W / 7; i++) {
      x.globalAlpha = .05 + rnd() * .13; x.lineWidth = .6 + rnd() * 2.2;
      const a = X + rnd() * W, d = (rnd() - .5) * 22;
      x.beginPath(); x.moveTo(a, Y); x.bezierCurveTo(a + d, Y + H / 3, a - d, Y + H * .66, a + d / 2, Y + H); x.stroke();
    }
    x.restore();
  };
  wood(0, 0, N, N, '#35130f', '#000');
  for (let r = 0; r < 8; r++) for (let f = 0; f < 8; f++)
    (r + f) % 2 ? wood(B + f * Q, B + r * Q, Q, Q, '#6d3322', '#2a0d06') : wood(B + f * Q, B + r * Q, Q, Q, '#dcb988', '#8a5a2c');
  x.strokeStyle = '#d8b56a'; x.lineWidth = 4; x.strokeRect(B - 3, B - 3, Q * 8 + 6, Q * 8 + 6);
  x.fillStyle = '#ecd6a2'; x.font = '600 27px Georgia,serif'; x.textAlign = 'center'; x.textBaseline = 'middle';
  const put = (t, X, Y) => { x.save(); x.translate(X, Y); if (flip) x.rotate(Math.PI); x.fillText(t, 0, 1); x.restore(); };
  for (let i = 0; i < 8; i++) {
    const m = B + Q * (i + .5);
    put('abcdefgh'[i], m, flip ? B / 2 - 2 : N - B / 2 + 2);
    put(8 - i, flip ? N - B / 2 + 2 : B / 2 - 2, m);
  }
  const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8;
  return t;
}

// ctl: canGrab(square) says whether that piece may be moved now; targets() lists the squares it may go to;
// tap(square) and drop(from, to) report what the finger did.
export function board3d(host, ctl) {
  const R = new T.WebGLRenderer({ antialias: true, alpha: true });
  R.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  R.shadowMap.enabled = true; R.shadowMap.type = T.PCFSoftShadowMap;
  R.toneMapping = T.ACESFilmicToneMapping; R.toneMappingExposure = 1.05;
  host.append(R.domElement);
  const cv = R.domElement; cv.style.cssText = 'display:block;width:100%;height:100%;touch-action:none;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none;cursor:pointer';
  const S = new T.Scene(), cam = new T.PerspectiveCamera(30, 1, .1, 100);

  // A small softbox studio gives the lacquer its reflections.
  const st = new T.Scene(); st.background = new T.Color(0x2a1614);
  const box = (c, i, x, y, z, w, h, d) => { const m = new T.Mesh(new T.BoxGeometry(w, h, d), new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(i) })); m.position.set(x, y, z); st.add(m); };
  box(0xfff1dc, 9, -4, 7, 3, 5, .2, 3); box(0xffe2bd, 5, 7, 3, 1, .2, 4, 3); box(0xdfe6ff, 3, -7, 3, -3, .2, 4, 4); box(0x7a3a2a, 1, 0, -4, 0, 20, .2, 20);
  const pm = new T.PMREMGenerator(R); S.environment = pm.fromScene(st, .03).texture; S.environmentIntensity = .75;

  const sun = new T.DirectionalLight(0xffecd0, 2.6); sun.position.set(-5, 10, 4); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 5; sun.shadow.bias = -.0004; sun.shadow.normalBias = .02;
  Object.assign(sun.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6, near: 1, far: 24 }); S.add(sun);

  const top = new T.MeshPhysicalMaterial({ map: boardTexture(false), roughness: .42, clearcoat: .35, clearcoatRoughness: .25 });
  const side = new T.MeshPhysicalMaterial({ color: 0x35130f, roughness: .35, clearcoat: .6 });
  const slab = new T.Mesh(new T.BoxGeometry(8.5, .34, 8.5), [side, side, top, side, side, side]);
  slab.position.y = -.17; slab.receiveShadow = true; S.add(slab);
  const brass = new T.MeshStandardMaterial({ color: 0xcaa050, metalness: 1, roughness: .28 });
  const foot = new T.Mesh(new T.BoxGeometry(8.62, .07, 8.62), brass); foot.position.y = -.33; S.add(foot);

  const mat = {
    w: new T.MeshPhysicalMaterial({ color: 0xefdcb8, roughness: .32, clearcoat: .55, clearcoatRoughness: .2 }),
    b: new T.MeshPhysicalMaterial({ color: 0x2b1512, roughness: .26, clearcoat: .9, clearcoatRoughness: .14 }),
  };
  const G = parts(), collar = new T.TorusGeometry(.345, .018, 8, 44); collar.rotateX(Math.PI / 2); collar.translate(0, .125, 0);
  const make = (c, t) => {
    const g = new T.Group();
    for (const geo of G[t]) { const m = new T.Mesh(geo, mat[c]); m.castShadow = m.receiveShadow = true; g.add(m); }
    g.add(new T.Mesh(collar, brass));
    // Knights stand at an angle so their profile shows from the player's seat.
    g.rotation.y = (c === 'b' ? Math.PI : 0) + (t === 'n' ? (c === 'b' ? -1 : 1) * 1.05 : 0);
    g.userData.k = c + t; S.add(g); return g;
  };

  const pos = (s) => [s.charCodeAt(0) - 97 - 3.5, 4.5 - +s[1]];
  const tile = new T.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), dot = new T.CircleGeometry(.15, 28).rotateX(-Math.PI / 2), ring = new T.RingGeometry(.4, .48, 40).rotateX(-Math.PI / 2);
  let marks = [], on = {}, tweens = [], raf = 0, flip = false, yaw = 0, pitch = innerWidth < 900 ? 1.06 : .86, last = 0;
  const still = matchMedia('(prefers-reduced-motion:reduce)');

  const draw = () => {
    const up = Math.sin(pitch), out = Math.cos(pitch), a = yaw + (flip ? Math.PI : 0);
    const D = Math.max(17.8, 19.4 / Math.min(1.15, cam.aspect));
    cam.position.set(Math.sin(a) * out * D, up * D, Math.cos(a) * out * D); const k = .45 * out; cam.lookAt(-Math.sin(a) * k * -.6, .35, -Math.cos(a) * k * -.6);
    R.render(S, cam);
  };
  const tick = (t) => {
    raf = 0;
    const dt = Math.min(50, last ? t - last : 16); last = t;
    tweens = tweens.filter((w) => {
      w.t = Math.min(1, w.t + dt / 330);
      const e = w.t * w.t * (3 - 2 * w.t);
      w.g.position.set(w.x0 + (w.x1 - w.x0) * e, Math.sin(Math.PI * e) * w.h, w.z0 + (w.z1 - w.z0) * e);
      return w.t < 1;
    });
    draw();
    if (tweens.length) ask(); else last = 0;
  };
  const ask = () => { if (!raf) raf = requestAnimationFrame(tick); };

  const size = () => { const w = host.clientWidth, h = host.clientHeight; if (!w || !h) return; R.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); ask(); };
  const ro = new ResizeObserver(size); ro.observe(host);

  // Fingers are imprecise, so everything is measured on screen: the nearest sensible square wins.
  // Tap a piece then a square, or drag the piece there. Dragging from anywhere else turns the board.
  const v3 = new T.Vector3(); let dn = null, held = null;
  const at = (s, h = 0) => { const r = cv.getBoundingClientRect(), [x, z] = pos(s); v3.set(x, h, z).project(cam); return [r.left + (v3.x + 1) / 2 * r.width, r.top + (1 - v3.y) / 2 * r.height]; };
  const cell = () => { const a = at('d4'), b = at('e4'); return Math.hypot(a[0] - b[0], a[1] - b[1]); };
  const near = (list, X, Y, max, hs = [0]) => { let best = null, bd = max; for (const s of list) for (const h of hs) { const [x, y] = at(s, h), d = Math.hypot(x - X, y - Y); if (d < bd) { bd = d; best = s; } } return best; };
  const ray = new T.Raycaster(), p2 = new T.Vector2(), aim = (X, Y) => { const r = cv.getBoundingClientRect(); p2.set((X - r.left) / r.width * 2 - 1, 1 - (Y - r.top) / r.height * 2); ray.setFromCamera(p2, cam); };
  const floor = new T.Plane(new T.Vector3(0, 1, 0), -.35);
  const square = (X, Y) => { aim(X, Y); const h = ray.intersectObject(slab)[0]; if (!h) return null; const f = Math.floor(h.point.x + 4), k = 8 - Math.floor(h.point.z + 4); return f < 0 || f > 7 || k < 1 || k > 8 ? null : 'abcdefgh'[f] + k; };
  const mine = () => Object.keys(on).filter((s) => ctl.canGrab(s));
  const settle = () => { if (!held) return; const [x, z] = pos(held); on[held]?.position.set(x, 0, z); held = null; ask(); };
  cv.addEventListener('pointerdown', (e) => {
    if (dn) return; e.preventDefault(); try { cv.setPointerCapture(e.pointerId); } catch {}
    dn = { id: e.pointerId, x: e.clientX, y: e.clientY, yaw, pitch, far: false, grab: near(mine(), e.clientX, e.clientY, cell() * .62, [0, .4, .8]) };
  });
  cv.addEventListener('pointermove', (e) => {
    if (!dn || e.pointerId !== dn.id) return;
    const dx = e.clientX - dn.x, dy = e.clientY - dn.y;
    if (!dn.far && Math.hypot(dx, dy) > (dn.grab ? 14 : 24)) { dn.far = true; if (dn.grab) { held = dn.grab; ctl.lift(held); } }
    if (!dn.far) return;
    if (held) { aim(e.clientX, e.clientY); if (ray.ray.intersectPlane(floor, v3)) { on[held]?.position.set(v3.x, .35, v3.z); ask(); } }
    else { yaw = dn.yaw - dx * .007; if (e.pointerType === 'mouse') pitch = Math.max(.35, Math.min(1.5, dn.pitch + dy * .005)); ask(); }
  });
  cv.addEventListener('pointercancel', () => { dn = null; settle(); });
  cv.addEventListener('pointerup', (e) => {
    const d = dn; if (!d || e.pointerId !== d.id) return; dn = null; const X = e.clientX, Y = e.clientY, c = cell();
    if (d.far) { if (!held) return; const from = held, to = near(ctl.targets(), X, Y, c * .8) || square(X, Y); settle(); return ctl.drop(from, to); }
    ctl.tap(near(ctl.targets(), X, Y, c * .7, [0, .3]) || d.grab || square(X, Y));
  });

  return {
    set(o) {
      if (!!o.flip !== flip) { flip = !!o.flip; yaw = 0; top.map.dispose(); top.map = boardTexture(flip); }
      const next = {}, spare = {}, need = [];
      for (const s in on) { const k = o.pieces[s]; if (k && on[s].userData.k === k) next[s] = on[s]; else (spare[on[s].userData.k] ||= []).push([s, on[s]]); }
      for (const s in o.pieces) if (!next[s]) need.push(s);
      const far = need.length > 4;
      for (const s of need) {
        const k = o.pieces[s], [x, z] = pos(s), old = spare[k]?.shift(), g = old ? old[1] : make(k[0], k[1]);
        tweens = tweens.filter((w) => w.g !== g);
        if (old && !still.matches) tweens.push({ g, t: 0, x0: g.position.x, z0: g.position.z, x1: x, z1: z, h: far ? .1 : k[1] === 'n' ? 1.1 : .28 });
        else g.position.set(x, 0, z);
        next[s] = g;
      }
      for (const k in spare) for (const [, g] of spare[k]) { S.remove(g); tweens = tweens.filter((w) => w.g !== g); }
      on = next;
      for (const m of marks) { S.remove(m); m.material.dispose(); } marks = [];
      const add = (geo, s, c, a, y) => { const m = new T.Mesh(geo, new T.MeshBasicMaterial({ color: c, transparent: true, opacity: a, depthWrite: false, toneMapped: false })), [x, z] = pos(s); m.position.set(x, y, z); S.add(m); marks.push(m); };
      for (const s of o.last || []) add(tile, s, 0xf2c14e, .42, .004);
      for (const s of o.good || []) add(tile, s, 0x58c987, .62, .006);
      for (const s of o.bad || []) add(tile, s, 0xef4a3c, .6, .006);
      if (o.sel) add(tile, o.sel, 0xffe08a, .7, .008);
      for (const s of o.dots || []) add(o.pieces[s] ? ring : dot, s, 0x1f8a5b, .9, .012);
      ask();
    },
    tilt() { pitch = pitch > 1.2 ? .5 : pitch < .7 ? .86 : 1.45; yaw = 0; ask(); },
    size, at,
  };
}
