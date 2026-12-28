/* browser_measure.js: read a reel or an ad frame by frame in the page that is playing it.
   Nothing is saved or downloaded: frames are drawn to small canvases and only numbers and contact sheets come back.

   How to load it: paste the file into the browser's JavaScript tool. On a site that blocks pasted code, put the text in
   localStorage, then load it with a blob: script (Instagram) or trustedTypes + eval (YouTube). Remove the key when done.

   M.scan(0.12)              walk the clip by seeking (works in a hidden tab), then M.rep() for cuts and rhythm
   M.sheet(M.mid,7,114,203)  one frame per shot on top of the page; take a screenshot (16:9: 4,196,110)
   M.crop([[t,x,y,w,h]],.5)  native pixels, in a frame that is 1080 wide (1920 for landscape)
   M.text / M.box / M.colour / M.slices   text line boxes, moving boxes over time, hex values, gradients
   Results come back as short strings on purpose. Keep each call under about 40 s. */
(() => {
  const M = (window.M = window.M || {}), wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const vid = (M.vid = () => document.querySelector('video.html5-main-video') || [...document.querySelectorAll('video')].sort((a, b) => b.videoWidth * b.videoHeight - a.videoWidth * a.videoHeight)[0]);
  const U = () => (vid().videoWidth > vid().videoHeight ? 1920 : 1080), k0 = () => vid().videoWidth / U();
  const seek = (M.seek = async (t) => { const v = vid(); v.pause(); await new Promise((r) => { let d = 0; const f = () => { if (!d) { d = 1; r(); } }; v.addEventListener('seeked', f, { once: true }); v.currentTime = t; setTimeout(f, 5000); }); for (let k = 0; v.readyState < 2 && k < 60; k++) await wait(50); });
  M.info = () => { const v = vid(); return JSON.stringify({ dur: +v.duration.toFixed(3), w: v.videoWidth, h: v.videoHeight }); };

  // ---- cuts ----
  const small = (g, v, W, H) => { g.drawImage(v, 0, 0, W, H); const d = g.getImageData(0, 0, W, H).data, o = new Uint8Array(W * H * 3); for (let i = 0, j = 0; i < d.length; i += 4) { o[j++] = d[i]; o[j++] = d[i + 1]; o[j++] = d[i + 2]; } return o; };
  const diff = (a, b, W, y0, y1) => { let s = 0; const p0 = y0 * W * 3, p1 = y1 * W * 3; for (let p = p0; p < p1; p++) s += Math.abs(a[p] - b[p]); return s / (p1 - p0); };
  M.scan = async (step = 0.12) => {
    const v = vid(); v.pause(); v.muted = true; const tall = v.videoHeight > v.videoWidth, W = tall ? 36 : 64, H = tall ? 64 : 36, c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d', { willReadFrequently: true });
    const J = (M.J = { state: 'scan', t: [], px: [] }); for (let t = 0.02; t < v.duration - 0.08; t += step) { if (J !== M.J) return; await seek(t); J.t.push(t); J.px.push(small(g, v, W, H)); }
    J.state = 'refine'; const n = J.t.length, d = new Float32Array(n), a = Math.round(H * 0.5), b = Math.round(H * 0.6); for (let i = 1; i < n; i++) d[i] = diff(J.px[i - 1], J.px[i], W, 0, H);
    J.cuts = []; for (let i = 1; i < n; i++) { const nb = []; for (let j = Math.max(1, i - 8); j < Math.min(n, i + 9); j++) if (Math.abs(j - i) > 1) nb.push(d[j]); nb.sort((p, q) => p - q); if (!(d[i] > 10 && d[i] > 1.9 * (nb[Math.floor(nb.length * 0.7)] || 0) + 3)) continue;
      let best = [0, J.t[i]], prev = J.px[i - 1]; const m = Math.max(2, Math.round(step * 30)); for (let q = 1; q <= m; q++) { const t = J.t[i - 1] + (J.t[i] - J.t[i - 1]) * q / m; let p = J.px[i]; if (q < m) { await seek(t); p = small(g, v, W, H); } const e = diff(prev, p, W, 0, H); if (e > best[0]) best = [e, t]; prev = p; }
      J.cuts.push({ t: best[1], hard: best[0] > 0.6 * d[i], top: diff(J.px[i - 1], J.px[i], W, 0, a), bot: diff(J.px[i - 1], J.px[i], W, b, H) }); }
    J.state = 'done'; };
  // s = change spread over several frames, ~ = several changes merged, T/B = only the top or bottom part changed
  M.rep = (merge = 0.42) => { const J = M.J; if (J.state !== 'done') return J.state + ' at ' + (J.t[J.t.length - 1] || 0).toFixed(1); const C = [], f = []; for (const c of J.cuts) { if (C.length && c.t - C[C.length - 1] < merge) { f[f.length - 1] += '~'; continue; } C.push(c.t); f.push(c.t.toFixed(2) + (c.hard ? '' : 's') + (c.top > 8 && c.bot < 5 ? 'T' : c.bot > 8 && c.top < 5 ? 'B' : '')); }
    const D = vid().duration, E = [0, ...C, D], L = []; M.cut = C; M.mid = []; for (let i = 1; i < E.length; i++) { L.push(E[i] - E[i - 1]); M.mid.push((E[i] + E[i - 1]) / 2); } const s = [...L].sort((x, y) => x - y), q = (p) => +s[Math.floor(p * (s.length - 1))].toFixed(2);
    return M.info() + '\n' + f.join(' ') + '\n' + JSON.stringify({ shots: L.length, mean: +(D / L.length).toFixed(2), q25: q(0.25), median: q(0.5), q75: q(0.75), longest: s.slice(-4).map((x) => +x.toFixed(2)) }); };

  // ---- look ----
  const panel = (w, h) => { let c = document.getElementById('__cs'); if (!c) { c = document.createElement('canvas'); c.id = '__cs'; document.body.appendChild(c); } c.width = w; c.height = h; c.style.cssText = `display:block;position:fixed;left:0;top:0;z-index:2147483647;background:#000;width:${w}px;height:${h}px`; const g = c.getContext('2d'); g.fillStyle = '#000'; g.fillRect(0, 0, w, h); g.imageSmoothingQuality = 'high'; return g; };
  const tag = (g, t, x, y) => { g.fillStyle = 'rgba(0,0,0,.75)'; g.fillRect(x, y, 40, 13); g.fillStyle = '#ff0'; g.font = '11px monospace'; g.fillText(t.toFixed(2), x + 2, y + 10); };
  M.sheet = async (ts, cols = 7, W = 114, H = 203) => { const g = panel(cols * W, Math.ceil(ts.length / cols) * H); for (let i = 0; i < ts.length; i++) { await seek(ts[i]); const x = (i % cols) * W, y = Math.floor(i / cols) * H; g.drawImage(vid(), x, y, W, H); tag(g, ts[i], x, y); } return 'ok ' + ts.length; };
  M.crop = async (L, s = 1, cols = 1) => { const w = Math.max(...L.map((l) => l[3])) * s, h = Math.max(...L.map((l) => l[4])) * s, g = panel(w * cols, h * Math.ceil(L.length / cols)); for (let i = 0; i < L.length; i++) { const [t, x, y, cw, ch] = L[i]; await seek(t); const k = k0(), X = (i % cols) * w, Y = Math.floor(i / cols) * h; g.drawImage(vid(), x * k, y * k, cw * k, ch * k, X, Y, cw * s, ch * s); tag(g, t, X, Y); } return 'ok'; };
  M.hide = () => { const c = document.getElementById('__cs'); if (c) c.remove(); };

  // ---- numbers ----
  const grab = (M.grab = async (t, x, y, w, h) => { await seek(t); const k = k0(), c = document.createElement('canvas'); c.width = Math.round(w * k); c.height = Math.round(h * k); const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(vid(), x * k, y * k, w * k, h * k, 0, 0, c.width, c.height); return { d: g.getImageData(0, 0, c.width, c.height).data, w: c.width, h: c.height, k }; });
  const hex = (c) => '#' + c.map((q) => Math.round(q).toString(16).padStart(2, '0')).join('').toUpperCase();
  M.colour = async (t, P, r = 6) => { const o = []; for (const [x, y] of P) { const I = await grab(t, x - r, y - r, 2 * r, 2 * r), ch = [[], [], []]; for (let i = 0; i < I.d.length; i += 4) for (let q = 0; q < 3; q++) ch[q].push(I.d[i + q]); o.push(`${x},${y} ` + hex(ch.map((a) => a.sort((p, q) => p - q)[a.length >> 1]))); } return o.join(' | '); };
  M.slices = async (t, x, y, w, h, n = 8) => { const I = await grab(t, x, y, w, h), o = []; for (let s = 0; s < n; s++) { const P = []; for (let j = 0; j < I.h; j++) for (let i = Math.floor(I.w * s / n); i < Math.floor(I.w * (s + 1) / n); i++) { const p = (j * I.w + i) * 4; P.push([I.d[p] + I.d[p + 1] + I.d[p + 2], I.d[p], I.d[p + 1], I.d[p + 2]]); } P.sort((a, b) => a[0] - b[0]); const q = P.slice(Math.floor(P.length * 0.02), Math.floor(P.length * 0.08)); o.push(hex([1, 2, 3].map((c) => q.reduce((a, b) => a + b[c], 0) / q.length))); } return o.join(' '); };
  M.text = async (t, x, y, w, h, thr = 215, min = 4, sat = 26) => { const I = await grab(t, x, y, w, h), R = []; for (let j = 0; j < I.h; j++) { let c = 0, a = 1e9, b = -1; for (let i = 0; i < I.w; i++) { const p = (j * I.w + i) * 4, r = I.d[p], g = I.d[p + 1], u = I.d[p + 2]; if (0.299 * r + 0.587 * g + 0.114 * u > thr && Math.max(r, g, u) - Math.min(r, g, u) < sat) { c++; a = Math.min(a, i); b = Math.max(b, i); } } R.push([c, a, b]); }
    const o = []; let s = -1; for (let j = 0; j <= I.h; j++) { const on = j < I.h && R[j][0] >= min; if (on && s < 0) s = j; if (!on && s >= 0) { if (j - s > 6) { const q = R.slice(s, j), a = Math.min(...q.map((r) => r[1])), b = Math.max(...q.map((r) => r[2])); o.push(`y${Math.round(y + s / I.k)}-${Math.round(y + j / I.k)} x${Math.round(x + a / I.k)}-${Math.round(x + b / I.k)}`); } s = -1; } } return t + ': ' + o.join(' | '); };
  // test = (r,g,b) => true for the pixels that belong to the moving thing; read the numbers frame by frame to get its easing
  M.box = async (t0, t1, fps, x, y, w, h, test) => { const o = []; for (let t = t0; t <= t1 + 1e-6; t += 1 / fps) { const I = await grab(t, x, y, w, h); let a = 1e9, b = 1e9, c = -1, e = -1, n = 0; for (let j = 0; j < I.h; j += 2) for (let i = 0; i < I.w; i += 2) { const p = (j * I.w + i) * 4; if (test(I.d[p], I.d[p + 1], I.d[p + 2])) { n++; a = Math.min(a, i); c = Math.max(c, i); b = Math.min(b, j); e = Math.max(e, j); } } o.push(`${t.toFixed(3)}:` + (n ? `x${Math.round(x + a / I.k)}-${Math.round(x + c / I.k)} y${Math.round(y + b / I.k)}-${Math.round(y + e / I.k)} n${n}` : '-')); } return o.join(' | '); };
})();
