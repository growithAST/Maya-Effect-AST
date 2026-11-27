/* Shadow-box folk puppet stage engine (skill: maya-effects-reels).
 * Pure function of time: draw(t) paints the whole frame (9:16 1080x1920 or 16:9 1920x1080) from window.SCENE.
 * No Math.random, no clock, no network. All randomness = hash(seed, index).
 * Numbers marked [M] are measured from the 20 reference Shorts (references/STYLE_BIBLE.md).
 */
(function () {
  'use strict';
  const S = window.SCENE;
  const W = S.width || 1080, H = S.height || 1920, CX = W / 2, CY = H / 2;
  const K = Math.hypot(W, H) / Math.hypot(1080, 1920);   // size factor for radial things
  const WIDE = W > H;
  const STYLE = Object.assign({
    // [M] caption: Cinzel 700, 49 px, +3 px tracking, white / cyan / grey word states
    capFont: 'Cinzel', capSize: 49, capTrack: 3, capWeight: 700,
    capPast: '#FAFBFB', capActive: '#A0F4E1', capFuture: '#A3A09C',
    capOutline: 'rgba(22,16,10,0.95)', capOutlineW: 5, capShadow: 'rgba(0,0,0,0.55)',
    // [M] lighting: corner/centre luma 0.23, glow centre ~ (540, 1100)
    vignette: 0.42, glowX: W / 2, glowY: H * 0.57,
    // [M] rim glow: +39 luma at 0-8 px, +18 at 32-64 px outside light cut-outs
    rimColor: 'rgba(255,222,150,0.50)', rimBlur1: 16, rimBlur2: 54,
    // back-wall cast shadow (see bible §2.3)
    shadowDX: 34, shadowDY: -26, shadowScale: 1.10, shadowBlur: 26, shadowAlpha: 0.20,
    // atmosphere: the reference frames are hazy and low-contrast (mean L* 21-31, sat 0.32-0.55)
    fog: 0.05,
    // [M] contour widths at 1080 wide: outer 5.5 px (p90), inner 2 px (p25-p50)
    lineOuter: 5.5, lineInner: 2, ink: '#2A2018',
    // [M] pin joints r = 5 px
    pinR: 4.2, pinFill: '#E3C356', pinRing: '#2A2018',
    rod: '#9C8A66', rodW: 4, string: 'rgba(28,22,16,0.85)', stringW: 2,
    dust: 46,
  }, S.style || {});

  /* ---------------- helpers ---------------- */
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, k) => a + (b - a) * k;
  const ease = {
    linear: k => k,
    sine: k => 0.5 - 0.5 * Math.cos(Math.PI * k),
    out: k => 1 - Math.pow(1 - k, 3),
    in: k => k * k * k,
    back: k => { const c = 1.70158; return 1 + (c + 1) * Math.pow(k - 1, 3) + c * Math.pow(k - 1, 2); },
  };
  function hash(a, b) { let h = (a * 374761393 + b * 668265263) | 0; h = (h ^ (h >>> 13)) * 1274126177; h ^= h >>> 16; return (h >>> 0) / 4294967295; }
  function hexA(hex, a) { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; }
  function shade(hex, f) { const n = parseInt(hex.slice(1), 16); const c = [n >> 16, (n >> 8) & 255, n & 255].map(v => clamp(Math.round(f < 1 ? v * f : v + (255 - v) * (f - 1)), 0, 255)); return '#' + c.map(v => v.toString(16).padStart(2, '0')).join(''); }

  /** keyframe track: [{t, ...props, ease}] -> value of prop at time t (held outside range) */
  function track(keys, prop, t, def) {
    if (!keys || !keys.length) return def;
    let prev = null, next = null;
    for (const k of keys) {
      if (k[prop] === undefined) continue;
      if (k.t <= t) prev = k; else { next = k; break; }
    }
    if (!prev && !next) return def;
    if (!prev) return next[prop];
    if (!next) return prev[prop];
    const e = ease[next.ease || 'sine'];
    const k = e(clamp((t - prev.t) / Math.max(1e-6, next.t - prev.t), 0, 1));
    const a = prev[prop], b = next[prop];
    if (Array.isArray(a)) return a.map((v, i) => lerp(v, b[i], k));
    if (typeof a === 'number') return lerp(a, b, k);
    return k < 0.5 ? a : b;
  }

  const imgs = {};
  function img(src) {
    if (!imgs[src]) { const im = new Image(); im.src = src; imgs[src] = im; }
    return imgs[src];
  }

  /* ---------------- drawing primitives (folk cut-out look) ---------------- */
  function poly(c, pts, fill, lw, stroke) {
    c.beginPath(); c.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) c.lineTo(pts[i][0], pts[i][1]);
    c.closePath();
    if (fill) { c.fillStyle = fill; c.fill(); }
    if (lw) { c.lineWidth = lw; c.strokeStyle = stroke || STYLE.ink; c.lineJoin = 'round'; c.stroke(); }
  }
  function rrect(c, x, y, w, h, r, fill, lw) {
    c.beginPath(); c.roundRect(x, y, w, h, r);
    if (fill) { c.fillStyle = fill; c.fill(); }
    if (lw) { c.lineWidth = lw; c.strokeStyle = STYLE.ink; c.stroke(); }
  }
  function circ(c, x, y, r, fill, lw, stroke) {
    c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2);
    if (fill) { c.fillStyle = fill; c.fill(); }
    if (lw) { c.lineWidth = lw; c.strokeStyle = stroke || STYLE.ink; c.stroke(); }
  }
  function dots(c, x0, y0, x1, y1, n, r, col) {
    c.fillStyle = col || '#F4E9C8';
    for (let i = 0; i < n; i++) { const k = (i + 0.5) / n; c.beginPath(); c.arc(lerp(x0, x1, k), lerp(y0, y1, k), r, 0, 7); c.fill(); }
  }
  function pin(c, x, y, s) {
    circ(c, x, y, STYLE.pinR / s + 1.6 / s, STYLE.pinRing);
    circ(c, x, y, STYLE.pinR / s, STYLE.pinFill);
  }
  /** limb segment: rounded capsule from (0,0) to (0,len), width w, with a band near the end */
  function limb(c, len, w, fill, band, s) {
    rrect(c, -w / 2, -w / 2, w, len + w, w / 2, fill, STYLE.lineOuter / s);
    if (band) { c.fillStyle = band; c.fillRect(-w / 2 + 1, len * 0.78, w - 2, w * 0.28); c.lineWidth = STYLE.lineInner / s; c.strokeStyle = STYLE.ink; c.strokeRect(-w / 2 + 1, len * 0.78, w - 2, w * 0.28); }
  }

  /* ---------------- puppet: side-profile folk figure ---------------- */
  const HUMAN_DEF = {
    skin: '#C9CDC8', cloth: '#C98A2E', cloth2: '#7C4A8A', band: '#E3C356', hair: '#2E2A26',
    crown: 'mukut', female: false, beard: false, sash: '#6E86B8', jewel: '#C9452C',
  };
  // pose angles in degrees (0 = hanging straight down)
  const REST = { torso: 0, head: 0, shF: 18, elF: -30, shB: -12, elB: -20, hipF: 6, knF: -4, hipB: -6, knB: 4 };

  function human(c, it, t, s) {
    const p = Object.assign({}, HUMAN_DEF, it.params || {});
    const pose = Object.assign({}, REST);
    for (const k in REST) pose[k] = track(it.anim, k, t, REST[k]);
    // idle life: breathing bob + tiny arm sway (puppets are never fully still)
    const ph = hash(it.seed || 1, 7) * 6.28;
    const idle = Math.sin(t * 2.6 + ph);
    pose.shF += 3 * idle; pose.shB -= 2 * idle; pose.head += 1.2 * Math.sin(t * 1.7 + ph);
    const R = d => d * Math.PI / 180;
    const ink = STYLE.lineOuter / s, inn = STYLE.lineInner / s;
    const hipY = -300, neckY = -480;
    const hands = [];
    function arm(sh, el, fill, back) {
      c.save(); c.translate(8, neckY + 22); c.rotate(R(sh));
      limb(c, 112, 34, fill, p.band, s);
      c.translate(0, 112); c.rotate(R(el));
      limb(c, 100, 30, fill, p.band, s);
      // hand
      c.beginPath(); c.ellipse(0, 112, 17, 21, 0, 0, 7); c.fillStyle = fill; c.fill(); c.lineWidth = ink; c.strokeStyle = STYLE.ink; c.stroke();
      const m = c.getTransform(); hands.push({ x: m.e + m.c * 112, y: m.f + m.d * 112, back });
      pin(c, 0, 0, s);
      c.restore();
      c.save(); c.translate(8, neckY + 22); pin(c, 0, 0, s); c.restore();
    }
    function leg(hip, kn, fill, back) {
      c.save(); c.translate(0, hipY + 10); c.rotate(R(hip));
      limb(c, 140, 44, fill, null, s);
      c.translate(0, 140); c.rotate(R(kn));
      limb(c, 130, 38, fill, p.band, s);
      // foot pointing forward (+x)
      poly(c, [[-18, 126], [40, 132], [44, 148], [-20, 150]], fill, ink);
      pin(c, 0, 0, s);
      c.restore();
    }
    const back = shade(p.skin, 0.78);
    c.save(); c.rotate(R(pose.torso) * 0.3);
    leg(pose.hipB, pose.knB, shade(p.cloth, 0.75), true);
    arm(pose.shB, pose.elB, back, true);
    leg(pose.hipF, pose.knF, p.cloth, false);
    // torso
    c.save(); c.translate(0, hipY); c.rotate(R(pose.torso));
    poly(c, [[-48, 20], [52, 20], [62, -150], [40, -185], [-30, -185], [-52, -150]], p.skin, ink);
    if (p.female) { poly(c, [[-40, -160], [58, -150], [52, -110], [-44, -118]], p.cloth2, inn); }
    else { c.beginPath(); c.moveTo(10, -120); c.quadraticCurveTo(30, -100, 50, -118); c.lineWidth = inn; c.strokeStyle = STYLE.ink; c.stroke(); }
    if (p.sash && !p.female) poly(c, [[-40, -182], [-22, -184], [56, 0], [36, 4]], p.sash, inn);
    // waist cloth / dhoti / skirt
    if (p.female) poly(c, [[-50, -10], [56, -10], [86, 280], [-70, 280]], p.cloth, ink);
    else poly(c, [[-52, -14], [56, -14], [62, 70], [12, 60], [-56, 72]], p.cloth, ink);
    c.fillStyle = p.band; c.fillRect(-52, -18, 108, 14); c.lineWidth = inn; c.strokeStyle = STYLE.ink; c.strokeRect(-52, -18, 108, 14);
    dots(c, -44, -11, 48, -11, 9, 2.2, '#FFF3D0');
    // necklace
    c.beginPath(); c.arc(8, -182, 36, 0.15 * Math.PI, 0.85 * Math.PI); c.lineWidth = 7; c.strokeStyle = p.band; c.stroke();
    // head
    c.save(); c.translate(6, -185); c.rotate(R(pose.head));
    head(c, p, s);
    c.restore();
    pin(c, 6, -188, s);
    c.restore();
    pin(c, 0, hipY + 10, s);
    arm(pose.shF, pose.elF, p.skin, false);
    c.restore();
    return hands;
  }

  function head(c, p, s) {
    const ink = STYLE.lineOuter / s, inn = STYLE.lineInner / s;
    // neck
    rrect(c, -14, -34, 30, 40, 8, p.skin, ink);
    // hair behind
    if (p.female) poly(c, [[-40, -120], [-6, -128], [-20, 40], [-46, 200], [-60, 190], [-56, -20]], p.hair, inn);
    else poly(c, [[-40, -118], [-4, -128], [-10, -30], [-30, 40], [-52, 30], [-50, -60]], p.hair, inn);
    // face (profile facing +x): forehead, nose, lips, chin
    poly(c, [[-38, -120], [26, -126], [34, -96], [52, -66], [36, -60], [40, -46], [32, -40], [34, -30], [12, -16], [-30, -20], [-42, -70]], p.skin, ink);
    // almond eye + brow
    c.beginPath(); c.moveTo(8, -82); c.quadraticCurveTo(22, -94, 34, -82); c.quadraticCurveTo(22, -76, 8, -82); c.fillStyle = '#F6F1E6'; c.fill(); c.lineWidth = inn; c.strokeStyle = STYLE.ink; c.stroke();
    circ(c, 24, -83, 4, STYLE.ink);
    c.beginPath(); c.moveTo(4, -96); c.quadraticCurveTo(22, -106, 38, -94); c.lineWidth = inn * 1.8; c.stroke();
    if (p.beard) { c.beginPath(); c.moveTo(20, -50); c.quadraticCurveTo(34, -40, 46, -54); c.lineWidth = inn * 2.5; c.stroke(); }
    // ear ornament disc (signature)
    circ(c, -14, -64, 14, p.band, inn); circ(c, -14, -64, 6, p.jewel, inn);
    poly(c, [[-18, -46], [-10, -46], [-14, -36]], p.band, inn);
    // tilak
    poly(c, [[24, -118], [30, -118], [27, -104]], p.jewel);
    // crown
    if (p.crown === 'mukut') {
      const tiers = [[-44, -120, 92, 26], [-36, -146, 76, 26], [-28, -172, 60, 26], [-20, -198, 44, 26]];
      for (const [x, y, w, h] of tiers) { rrect(c, x, y, w, h, 3, p.band, inn); dots(c, x + 6, y + h - 6, x + w - 6, y + h - 6, Math.round(w / 12), 2, '#FFF3D0'); circ(c, x + w / 2, y + h / 2 - 2, 5, p.jewel, inn); }
      poly(c, [[-10, -198], [12, -198], [1, -236]], p.band, inn);
      if (p.feather) poly(c, [[-44, -130], [-90, -170], [-70, -128]], '#C9452C', inn);
    } else if (p.crown === 'jata') {
      poly(c, [[-40, -118], [26, -124], [16, -200], [-8, -226], [-34, -196]], p.hair, inn);
      c.beginPath(); c.arc(4, -150, 16, 0, 7); c.lineWidth = inn; c.strokeStyle = '#8D7A5A'; c.stroke();
      if (p.moon) { c.beginPath(); c.arc(-4, -214, 12, 0.3, 3.4); c.lineWidth = 5; c.strokeStyle = '#F4EBD0'; c.stroke(); }
    } else if (p.crown === 'tiara') {
      poly(c, [[-38, -120], [30, -126], [24, -144], [12, -134], [0, -156], [-12, -134], [-26, -146]], p.band, inn);
    }
  }

  /* ---------------- props ---------------- */
  const PROPS = {
    sun(c, it, t, s) {
      const n = 14, r0 = 70, r1 = 112;
      const rot = t * 0.15;
      for (let i = 0; i < n; i++) {
        const a = rot + i * Math.PI * 2 / n;
        poly(c, [[Math.cos(a - 0.16) * r0, Math.sin(a - 0.16) * r0], [Math.cos(a) * r1, Math.sin(a) * r1], [Math.cos(a + 0.16) * r0, Math.sin(a + 0.16) * r0]], '#B4782E', STYLE.lineInner * 1.5 / s);
      }
      circ(c, 0, 0, 74, '#C98F38', STYLE.lineOuter / s);
      circ(c, 0, 0, 54, '#8E5A2A', STYLE.lineInner / s);
      for (let i = 0; i < 24; i++) { const a = i * Math.PI / 12; circ(c, Math.cos(a) * 44, Math.sin(a) * 44, 3, '#F0C56A'); }
      circ(c, 0, 0, 22, '#D9A54A', STYLE.lineInner / s);
    },
    moon(c) {
      c.beginPath(); c.arc(0, 0, 60, 0.5 * Math.PI, 1.5 * Math.PI, false); c.arc(-18, 0, 50, 1.45 * Math.PI, 0.55 * Math.PI, true); c.closePath();
      c.fillStyle = '#EFE3C2'; c.fill(); c.lineWidth = 4; c.strokeStyle = STYLE.ink; c.stroke();
    },
    star(c) {
      const p = []; for (let i = 0; i < 10; i++) { const r = i % 2 ? 9 : 22, a = -Math.PI / 2 + i * Math.PI / 5; p.push([Math.cos(a) * r, Math.sin(a) * r]); }
      poly(c, p, '#E8B640', 2);
    },
    cloud(c, it, t, s) {
      const col = (it.params && it.params.color) || '#4A4945';
      const bumps = [[-90, 10, 46], [-40, -24, 58], [26, -30, 62], [86, 4, 46], [0, 20, 60]];
      c.beginPath(); for (const [x, y, r] of bumps) { c.moveTo(x + r, y); c.arc(x, y, r, 0, 7); }
      c.fillStyle = col; c.fill();
      c.lineWidth = STYLE.lineOuter / s; c.strokeStyle = STYLE.ink;
      for (const [x, y, r] of bumps) { c.beginPath(); c.arc(x, y, r, Math.PI * 1.05, Math.PI * 1.95); c.stroke(); }
      c.beginPath(); c.moveTo(-136, 40); c.lineTo(132, 40); c.stroke();
      c.lineWidth = STYLE.lineInner / s; c.strokeStyle = shade(col, 1.5);
      for (const [x, y, r] of bumps.slice(1, 4)) { c.beginPath(); c.arc(x, y + 8, r * 0.45, Math.PI, Math.PI * 2); c.stroke(); }
      c.setLineDash([3, 7]); c.beginPath(); c.moveTo(-110, 28); c.lineTo(110, 28); c.stroke(); c.setLineDash([]);
    },
    diya(c, it, t) {
      poly(c, [[-40, 0], [40, 0], [26, 24], [-26, 24]], '#B4782E', 3);
      const f = 1 + 0.08 * Math.sin(t * 19 + (it.seed || 0)) + 0.05 * Math.sin(t * 31);
      c.save(); c.scale(1, f);
      c.shadowColor = 'rgba(255,180,60,0.9)'; c.shadowBlur = 30;
      c.beginPath(); c.moveTo(0, -46); c.quadraticCurveTo(16, -14, 0, 0); c.quadraticCurveTo(-16, -14, 0, -46); c.fillStyle = '#FFC24A'; c.fill();
      c.restore();
    },
    palm(c, it, t, s) {
      const sway = Math.sin(t * 0.9 + (it.seed || 0)) * 0.03;
      c.save(); c.rotate(sway);
      for (let i = 0; i < 9; i++) rrect(c, -14 + i * 1.5, -60 - i * 56, 28, 60, 6, '#7A5A3A', STYLE.lineInner * 1.5 / s);
      c.translate(12, -560);
      for (let i = 0; i < 7; i++) {
        const a = -Math.PI * 0.95 + i * Math.PI * 0.32;
        c.save(); c.rotate(a);
        c.beginPath(); c.moveTo(0, 0); c.quadraticCurveTo(90, -46, 210, 0); c.quadraticCurveTo(90, 30, 0, 0);
        c.fillStyle = i % 2 ? '#6E9A5A' : '#5E8A4E'; c.fill(); c.lineWidth = STYLE.lineInner * 1.4 / s; c.strokeStyle = STYLE.ink; c.stroke();
        dots(c, 30, -4, 190, -4, 7, 3.2, '#F2E7C4');
        c.restore();
      }
      for (let i = 0; i < 4; i++) circ(c, -20 + i * 14, 18 + (i % 2) * 10, 11, '#E08A2E', 2.5);
      c.restore();
    },
    hut(c, it, t, s) {
      poly(c, [[-120, 0], [120, 0], [110, -120], [-110, -120]], '#C9A46A', STYLE.lineOuter / s);
      rrect(c, -30, -90, 60, 90, 28, '#2E2318', 3);
      poly(c, [[-170, -110], [0, -250], [170, -110]], '#D7B356', STYLE.lineOuter / s);
      c.lineWidth = 2; c.strokeStyle = '#8D6E2E';
      for (let i = -6; i <= 6; i++) { c.beginPath(); c.moveTo(i * 26, -112); c.lineTo(i * 4, -240); c.stroke(); }
    },
    mountain(c, it, t, s) {
      const col = (it.params && it.params.color) || '#BFC3C6';
      poly(c, [[-330, 0], [-150, -380], [-60, -250], [40, -470], [330, 0]], col, STYLE.lineOuter / s);
      c.lineWidth = STYLE.lineInner / s; c.strokeStyle = shade(col, 0.7);
      c.beginPath(); c.moveTo(40, -470); c.lineTo(10, -300); c.lineTo(60, -180); c.stroke();
    },
    arch(c, it, t, s) {
      const w = 360, h = 560;
      c.save();
      c.beginPath(); c.moveTo(-w / 2, 0); c.lineTo(-w / 2, -h + w / 2); c.quadraticCurveTo(-w / 2, -h, 0, -h - 40); c.quadraticCurveTo(w / 2, -h, w / 2, -h + w / 2); c.lineTo(w / 2, 0); c.closePath();
      const g = c.createLinearGradient(0, -h, 0, 0); g.addColorStop(0, '#1D2A5A'); g.addColorStop(1, '#3B4C86');
      c.fillStyle = g; c.fill(); c.lineWidth = 16; c.strokeStyle = '#B98A3A'; c.stroke(); c.lineWidth = 4; c.strokeStyle = STYLE.ink; c.stroke();
      c.restore();
    },
    waves(c, it, t, s) {
      const rows = 4, col = (it.params && it.params.color) || '#2F6B6E';
      for (let r = rows - 1; r >= 0; r--) {
        const y = r * 46, off = Math.sin(t * 1.3 + r) * 16 + r * 30;
        const crest = () => { c.moveTo(-2800, y); for (let x = -2800; x <= 2800; x += 70) c.quadraticCurveTo(x + 35, y - 34, x + 70, y); };
        c.beginPath(); crest(); c.lineTo(2800, y + 400); c.lineTo(-2800, y + 400); c.closePath();
        c.fillStyle = shade(col, 0.8 + r * 0.12); c.fill();
        c.beginPath(); crest(); c.lineWidth = STYLE.lineInner * 1.5 / s; c.strokeStyle = STYLE.ink; c.stroke();
        dots(c, -2760 + off, y + 18, 2760 + off, y + 18, 104, 2.6, '#CFE7DF');
      }
    },
    lotus(c, it, t, s) {
      const col = (it.params && it.params.color) || '#E59AA8';
      const open = track(it.anim, 'open', t, 1);
      for (let layer = 0; layer < 2; layer++) for (let i = -3; i <= 3; i++) {
        c.save(); c.rotate(i * 0.32 * open * (layer ? 0.7 : 1));
        c.beginPath(); c.moveTo(0, 0); c.quadraticCurveTo(-44, -90, 0, -170 + layer * 40); c.quadraticCurveTo(44, -90, 0, 0);
        c.fillStyle = shade(col, layer ? 1.15 : 0.92); c.fill(); c.lineWidth = STYLE.lineInner * 1.5 / s; c.strokeStyle = STYLE.ink; c.stroke();
        c.restore();
      }
    },
    egg(c, it, t, s) {
      c.save(); c.shadowColor = 'rgba(255,220,120,0.8)'; c.shadowBlur = 80;
      c.beginPath(); c.ellipse(0, -150, 120, 150, 0, 0, 7); c.fillStyle = '#E2B444'; c.fill(); c.restore();
      c.beginPath(); c.ellipse(0, -150, 120, 150, 0, 0, 7); c.lineWidth = STYLE.lineOuter / s; c.strokeStyle = STYLE.ink; c.stroke();
      for (let i = 1; i < 6; i++) { const y = -300 + i * 50; c.beginPath(); c.moveTo(-Math.sqrt(Math.max(0, 1 - ((y + 150) / 150) ** 2)) * 120, y); c.lineTo(Math.sqrt(Math.max(0, 1 - ((y + 150) / 150) ** 2)) * 120, y); c.lineWidth = 3; c.stroke(); dots(c, -90, y + 22, 90, y + 22, 9, 4, '#C9452C'); }
    },
    fire(c, it, t) {
      for (let i = 0; i < 5; i++) {
        const h = 120 + 50 * Math.sin(t * 9 + i * 1.7), x = -80 + i * 40;
        poly(c, [[x - 30, 0], [x, -h], [x + 30, 0]], i % 2 ? '#E8552E' : '#F2A33A', 3);
      }
    },
    naga(c, it, t, s) {
      // segmented serpent standing on its tail coil, hood of 5-7 heads, pins on every segment
      const col = (it.params && it.params.color) || '#E9E2CF', heads = (it.params && it.params.heads) || 5;
      const segs = 9, sway = track(it.anim, 'sway', t, 1);
      let x = 0, y = 0, a = -Math.PI / 2;
      const pts = [[x, y]];
      for (let i = 0; i < segs; i++) { a += Math.sin(t * 1.6 + i * 0.7) * 0.10 * sway + (i < 3 ? 0.12 : -0.04); x += Math.cos(a) * 62; y += Math.sin(a) * 62; pts.push([x, y]); }
      for (let i = 0; i < segs; i++) {
        const [x0, y0] = pts[i], [x1, y1] = pts[i + 1];
        c.save(); c.translate(x0, y0); c.rotate(Math.atan2(y1 - y0, x1 - x0) - Math.PI / 2);
        rrect(c, -30 + i * 0.8, -6, 60 - i * 1.6, 76, 22, col, STYLE.lineOuter / s);
        pin(c, 0, 0, s); c.restore();
      }
      const [hx, hy] = pts[segs];
      const hood = (it.params && it.params.hood) || shade(col, 0.9), dot = (it.params && it.params.dot) || '#C9A440';
      c.save(); c.translate(hx, hy);
      // fan-shaped hood backing
      c.beginPath(); c.moveTo(-34, 10);
      for (let i = 0; i <= 12; i++) { const a = Math.PI * (1.05 + 0.9 * i / 12); c.lineTo(Math.cos(a) * 140, -40 + Math.sin(a) * 150); }
      c.lineTo(34, 10); c.closePath(); c.fillStyle = hood; c.fill(); c.lineWidth = STYLE.lineOuter / s; c.strokeStyle = STYLE.ink; c.stroke();
      // cobra heads on an arc, each a rounded spoon with eyes + dotted spine
      for (let i = 0; i < heads; i++) {
        const k = heads === 1 ? 0 : i / (heads - 1) - 0.5, a = -Math.PI / 2 + k * 2.0;
        c.save(); c.translate(Math.cos(a) * 92, -40 + Math.sin(a) * 100); c.rotate(a + Math.PI / 2);
        c.beginPath(); c.ellipse(0, -14, 26, 42, 0, 0, 7); c.fillStyle = col; c.fill(); c.lineWidth = STYLE.lineOuter / s; c.strokeStyle = STYLE.ink; c.stroke();
        circ(c, -9, -30, 4.5, STYLE.ink); circ(c, 9, -30, 4.5, STYLE.ink);
        dots(c, 0, -14, 0, 20, 3, 3, dot);
        c.restore();
      }
      // central (main) head + chest plate
      c.beginPath(); c.ellipse(0, -40, 38, 70, 0, 0, 7); c.fillStyle = shade(col, 1.08); c.fill(); c.lineWidth = STYLE.lineOuter / s; c.strokeStyle = STYLE.ink; c.stroke();
      c.lineWidth = STYLE.lineInner / s;
      for (let j = 0; j < 4; j++) { c.beginPath(); c.moveTo(-22 + j * 3, -10 - j * 22); c.lineTo(0, -24 - j * 22); c.lineTo(22 - j * 3, -10 - j * 22); c.stroke(); }
      circ(c, -12, -88, 5, STYLE.ink); circ(c, 12, -88, 5, STYLE.ink);
      poly(c, [[-6, -112], [6, -112], [0, -100]], '#C9452C');
      c.restore();
    },
    bow(c) {
      c.beginPath(); c.arc(0, 0, 150, -1.1, 1.1); c.lineWidth = 12; c.strokeStyle = '#7A4E2A'; c.stroke(); c.lineWidth = 3; c.strokeStyle = STYLE.ink; c.stroke();
      c.beginPath(); c.moveTo(Math.cos(-1.1) * 150, Math.sin(-1.1) * 150); c.lineTo(Math.cos(1.1) * 150, Math.sin(1.1) * 150); c.lineWidth = 2; c.strokeStyle = '#EDE3C8'; c.stroke();
    },
    trishul(c) {
      rrect(c, -6, -40, 12, 460, 4, '#9C8A66', 3);
      poly(c, [[-60, -40], [60, -40], [6, -16], [-6, -16]], '#C9CDC8', 3);
      for (const x of [-56, 0, 56]) poly(c, [[x - 10, -40], [x, -120 + Math.abs(x) * 0.6], [x + 10, -40]], '#C9CDC8', 3);
      circ(c, 0, 120, 26, '#C9452C', 3); poly(c, [[-26, 120], [26, 120], [0, 150]], '#C9452C', 3);
    },
    tree(c, it, t, s) {
      // round folk tree: trunk + lobed crown of dotted leaves + orange fruit nodes
      const col = (it.params && it.params.color) || '#5E7E4A';
      poly(c, [[-16, 0], [16, 0], [10, -260], [-10, -260]], '#6A4A2E', STYLE.lineOuter / s);
      const sw = Math.sin(t * 0.8 + (it.seed || 0)) * 0.02; c.save(); c.translate(0, -300); c.rotate(sw);
      for (let i = 0; i < 9; i++) {
        const a = i / 9 * Math.PI * 2;
        c.save(); c.translate(Math.cos(a) * 95, Math.sin(a) * 80); c.rotate(a + Math.PI / 2);
        c.beginPath(); c.ellipse(0, 0, 48, 78, 0, 0, 7); c.fillStyle = i % 2 ? col : shade(col, 1.15); c.fill();
        c.lineWidth = STYLE.lineInner * 1.4 / s; c.strokeStyle = STYLE.ink; c.stroke();
        dots(c, 0, -56, 0, 56, 5, 3, '#F2E7C4'); c.restore();
      }
      c.beginPath(); c.ellipse(0, 0, 90, 76, 0, 0, 7); c.fillStyle = shade(col, 0.85); c.fill(); c.lineWidth = STYLE.lineInner * 1.4 / s; c.strokeStyle = STYLE.ink; c.stroke();
      for (let i = 0; i < 7; i++) circ(c, Math.cos(i * 0.9) * 110, Math.sin(i * 0.9) * 90, 10, '#E08A2E', 2.5);
      c.restore();
    },
    palace(c, it, t, s) {
      // row of blue folk towers with gold domes, dotted windows (back layer set piece)
      const col = (it.params && it.params.color) || '#2E3E7A', n = (it.params && it.params.towers) || 4;
      for (let i = 0; i < n; i++) {
        const x = (i - (n - 1) / 2) * 150, h = 300 + ((i * 97) % 3) * 90;
        rrect(c, x - 52, -h, 104, h, 4, col, STYLE.lineOuter / s);
        for (let r = 0; r < Math.floor(h / 70); r++) rrect(c, x - 18, -h + 30 + r * 70, 36, 44, 18, '#F0C56A', STYLE.lineInner / s);
        c.beginPath(); c.arc(x, -h, 52, Math.PI, 0); c.closePath(); c.fillStyle = '#D9A93A'; c.fill(); c.lineWidth = STYLE.lineOuter / s; c.strokeStyle = STYLE.ink; c.stroke();
        poly(c, [[x - 4, -h - 52], [x + 4, -h - 52], [x, -h - 84]], '#D9A93A', STYLE.lineInner / s);
        dots(c, x - 44, -12, x + 44, -12, 7, 2.4, '#F4E9C8');
      }
    },
    floorstrip(c, it) {
      const col = (it.params && it.params.color) || '#6E8B3D', h = (it.params && it.params.h) || 230;
      const g = c.createLinearGradient(0, -30, 0, h); g.addColorStop(0, shade(col, 1.1)); g.addColorStop(1, shade(col, 0.72));
      c.beginPath(); c.moveTo(-3000, h);
      for (let x = -3000; x <= 3000; x += 60) c.lineTo(x, -18 * Math.sin(x * 0.011 + (it.seed || 0)) - 10 * Math.sin(x * 0.031));
      c.lineTo(3000, h); c.closePath(); c.fillStyle = g; c.fill();
    },
  };

  /* ---------------- image cut-outs (puppetize.py output) ---------------- */
  function cutout(c, it, t, s) {
    const parts = it.parts || [{ src: it.src, pivot: it.pivot || [0.5, 1], at: [0, 0] }];
    function drawPart(pi) {
      const p = parts[pi], im = img(p.src);
      if (!im.complete || !im.naturalWidth) return;
      c.save(); c.translate(p.at[0], p.at[1]);
      c.rotate((track(it.anim, 'r' + pi, t, p.rot || 0) + (p.idle ? p.idle * Math.sin(t * 2.4 + pi) : 0)) * Math.PI / 180);
      const w = im.naturalWidth * (p.scale || 1), h = im.naturalHeight * (p.scale || 1);
      c.drawImage(im, -p.pivot[0] * w, -p.pivot[1] * h, w, h);
      parts.forEach((q, qi) => { if (q.parent === pi) drawPart(qi); });
      if (pi !== 0 || p.pin) pin(c, 0, 0, s);
      c.restore();
    }
    parts.forEach((p, pi) => { if (p.parent === undefined || p.parent === null) drawPart(pi); });
    return it.hands ? it.hands.map(h => { const m = c.getTransform(); return { x: m.e + m.a * h[0] + m.c * h[1], y: m.f + m.b * h[0] + m.d * h[1] }; }) : [];
  }

  /* ---------------- one item with rods / strings / glow / cast shadow ---------------- */
  function itemAlpha(it, t) {
    const fin = it.fadeIn === undefined ? 0.33 : it.fadeIn, fout = it.fadeOut === undefined ? 0.33 : it.fadeOut;
    const a = it.in === undefined ? 1 : clamp((t - it.in) / Math.max(fin, 1e-3), 0, 1);
    const b = it.out === undefined ? 1 : clamp((it.out - t) / Math.max(fout, 1e-3), 0, 1);
    return Math.min(a, b) * track(it.anim, 'alpha', t, 1);
  }

  function place(c, it, t) {
    let x = track(it.anim, 'x', t, it.x || CX), y = track(it.anim, 'y', t, it.y || H * 0.78);
    const sc = track(it.anim, 'scale', t, it.scale || 1), rot = track(it.anim, 'rot', t, it.rot || 0);
    // pop-in: hop up 0 -> 1 (puppeteer lifts the figure into view)
    if (it.in !== undefined && it.enter === 'rise') y += (1 - ease.out(clamp((t - it.in) / 0.5, 0, 1))) * 260;
    if (it.in !== undefined && it.enter === 'drop') y -= (1 - ease.back(clamp((t - it.in) / 0.6, 0, 1))) * 400;
    // hanging pieces: pendulum sway about the string top
    let sway = 0;
    if (it.hang) sway = (it.swayDeg === undefined ? 2.2 : it.swayDeg) * Math.sin(t * 2 * Math.PI / (it.swayT || 3.2) + hash(it.seed || 3, 1) * 6.28);
    else if (it.type !== 'puppet') y += (it.bob === undefined ? 4 : it.bob) * Math.sin(t * 2.2 + hash(it.seed || 5, 2) * 6.28);
    c.translate(x, y);
    if (it.hang) { const L = y + 200; c.translate(0, -L); c.rotate(sway * Math.PI / 180); c.translate(0, L); }
    c.rotate(rot * Math.PI / 180);
    c.scale(sc * (it.flip ? -1 : 1), sc);
    return { x, y, sc };
  }

  function drawBody(c, it, t, s) {
    if (it.type === 'puppet') return human(c, it, t, s) || [];
    if (it.type === 'cutout') return cutout(c, it, t, s) || [];
    const f = PROPS[it.type]; if (f) f(c, it, t, s);
    return [];
  }

  function drawItem(c, it, t, cam, layerPass) {
    const a = itemAlpha(it, t); if (a <= 0.003) return;
    // 1. cast shadow on the back cloth (only the back-wall pass)
    if (layerPass === 'shadow') {
      // silhouette into the shadow buffer; blurred + darkened when composited (drawShot)
      if (it.noShadow) return;
      c.save(); c.globalAlpha = a;
      c.translate(STYLE.shadowDX, STYLE.shadowDY);
      const P = place(c, it, t);
      c.scale(STYLE.shadowScale, STYLE.shadowScale);
      drawBody(c, it, t, P.sc * STYLE.shadowScale);
      c.restore(); return;
    }
    // 2. strings (hanging) drawn first, rods after
    c.save(); c.globalAlpha = a;
    if (it.hang) {
      const x = track(it.anim, 'x', t, it.x), y = track(it.anim, 'y', t, it.y);
      c.save(); c.lineWidth = STYLE.stringW; c.strokeStyle = STYLE.string; c.beginPath();
      const top = -400;
      for (const dx of (it.strings || [0])) { c.moveTo(x + dx * (it.scale || 1), top); c.lineTo(x + dx * (it.scale || 1), y - (it.stringGap || 60) * (it.scale || 1)); }
      c.stroke(); c.restore();
    }
    const P = place(c, it, t);
    // 3. rim glow (warm halo of the backlight around the cut-out): two blurred passes
    c.save();
    c.shadowColor = STYLE.rimColor; c.shadowBlur = STYLE.rimBlur2 * P.sc;
    const hands = drawBody(c, it, t, P.sc);
    c.restore();
    c.save(); c.shadowColor = STYLE.rimColor; c.shadowBlur = STYLE.rimBlur1 * P.sc; drawBody(c, it, t, P.sc); c.restore();
    c.restore();
    // 4. control rods from hands to below the frame
    if (it.type === 'puppet' || it.rods) {
      c.save(); c.globalAlpha = a * 0.9; c.lineCap = 'round';
      for (const h of hands) {
        const m = c.getTransform().inverse();
        const hx = m.a * h.x + m.c * h.y + m.e, hy = m.b * h.x + m.d * h.y + m.f;
        c.lineWidth = STYLE.rodW + 2; c.strokeStyle = 'rgba(30,22,14,0.6)';
        c.beginPath(); c.moveTo(hx, hy); c.lineTo(hx + (h.back ? -40 : 60), H + 400); c.stroke();
        c.lineWidth = STYLE.rodW; c.strokeStyle = STYLE.rod; c.stroke();
      }
      c.restore();
    }
  }

  /* ---------------- backdrop, floor, light, dust, vignette ---------------- */
  const SKIES = {
    // [M] band colours from mean frames (bible §1.2)
    amber: ['#1E1B15', '#3F382B', '#625840', '#4C4534'],
    night: ['#10152A', '#1F2A4C', '#4A5878', '#2E3240'],
    sea: ['#16262A', '#24474A', '#3D6A66', '#22332F'],
    dusk: ['#2A1E1A', '#6A3E26', '#B07A3E', '#5A3E2A'],
    ember: ['#2A1A12', '#6E3A1E', '#C2733A', '#4A2A1A'],
    void: ['#0E0E10', '#1A1C20', '#2C3036', '#121214'],
  };
  function backdrop(c, shot, t) {
    const sky = SKIES[shot.sky || 'amber'] || SKIES.amber;
    const g = c.createLinearGradient(0, -200, 0, H + 200);
    g.addColorStop(0, sky[0]); g.addColorStop(0.35, sky[1]); g.addColorStop(0.62, sky[2]); g.addColorStop(1, sky[3]);
    c.fillStyle = g; c.fillRect(-600, -600, W + 1200, H + 1200);
    // stars in night sky (static, seeded)
    if (shot.sky === 'night' || shot.stars) {
      for (let i = 0; i < 70; i++) {
        const x = hash(i, 11) * W, y = hash(i, 12) * H * (WIDE ? 0.6 : 0.5), tw = 0.5 + 0.5 * Math.sin(t * (1 + hash(i, 13) * 2) + i);
        c.fillStyle = `rgba(250,236,190,${0.25 + 0.5 * tw})`; c.beginPath(); c.arc(x, y, 1 + hash(i, 14) * 1.8, 0, 7); c.fill();
      }
    }
    // stage floor: flat darker plane below floorY [M median 1490 px]
    const fy = shot.floorY || H * 0.81;
    const fg = c.createLinearGradient(0, fy, 0, H + 200);
    fg.addColorStop(0, shade(sky[3], 0.62)); fg.addColorStop(1, shade(sky[3], 0.52));
    c.fillStyle = fg; c.fillRect(-600, fy, W + 1200, H - fy + 800);
    c.fillStyle = 'rgba(0,0,0,0.25)'; c.fillRect(-600, fy, W + 1200, 3);
  }

  function lampGlow(c, shot, t) {
    // warm oil-lamp backlight, static [M flicker < 0.05 L*], centred on the action
    const gx = shot.glowX || STYLE.glowX, gy = shot.glowY || STYLE.glowY;
    const r = shot.glowR || 820 * K;
    const col = shot.glowColor || '#FFD99A';
    const g = c.createRadialGradient(gx, gy, 0, gx, gy, r);
    g.addColorStop(0, hexA(col, shot.glowA || 0.26)); g.addColorStop(0.45, hexA(col, (shot.glowA || 0.26) * 0.38)); g.addColorStop(1, hexA(col, 0));
    c.globalCompositeOperation = 'screen'; c.fillStyle = g; c.fillRect(0, 0, W, H); c.globalCompositeOperation = 'source-over';
  }

  function haze(c, t) {
    // drifting soft fog band (screen) – gives the "light through cloth" look
    for (let i = 0; i < 3; i++) {
      const y = H * (0.36 + i * 0.2) + Math.sin(t * 0.2 + i) * 40, x = CX + Math.sin(t * 0.13 + i * 2) * 160;
      const g = c.createRadialGradient(x, y, 0, x, y, 520);
      g.addColorStop(0, 'rgba(255,236,200,0.07)'); g.addColorStop(1, 'rgba(255,236,200,0)');
      c.globalCompositeOperation = 'screen'; c.fillStyle = g; c.fillRect(0, 0, W, H);
    }
    c.globalCompositeOperation = 'source-over';
  }

  function dust(c, t) {
    for (let i = 0; i < STYLE.dust; i++) {
      const sp = 8 + hash(i, 21) * 22;                       // px per second upward drift
      const x = (hash(i, 22) * W + Math.sin(t * 0.4 + i) * 30 + W) % W;
      const y = ((hash(i, 23) * H - t * sp) % H + H) % H;
      const r = 1.2 + hash(i, 24) * 2.6;
      const a = (0.25 + 0.45 * hash(i, 25)) * (0.6 + 0.4 * Math.sin(t * (1.5 + hash(i, 26) * 2) + i));
      c.fillStyle = `rgba(255,232,170,${a})`; c.shadowColor = 'rgba(255,220,140,0.8)'; c.shadowBlur = 6;
      c.beginPath(); c.arc(x, y, r, 0, 7); c.fill();
    }
    c.shadowBlur = 0;
  }

  function vignette(c) {
    const g = c.createRadialGradient(CX, H * 0.51, 260 * K, CX, H * 0.51, 1150 * K);
    g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(0.55, `rgba(8,5,2,${STYLE.vignette * 0.35})`); g.addColorStop(1, `rgba(8,5,2,${STYLE.vignette})`);
    c.fillStyle = g; c.fillRect(0, 0, W, H);
  }

  /* ---------------- curtain (intro / outro) ---------------- */
  function curtain(c, open) {
    // open: 0 = closed, 1 = fully open. Red velvet with folds + gold pelmet.
    const half = W / 2, gap = open * (half + 40);
    for (const side of [-1, 1]) {
      c.save();
      const x0 = side < 0 ? -gap : half + gap;
      const g = c.createLinearGradient(x0, 0, x0 + half, 0);
      for (let k = 0; k <= 12; k++) g.addColorStop(k / 12, k % 2 ? '#7E1414' : '#B32222');
      c.fillStyle = g; c.fillRect(x0, 0, half, H);
      c.restore();
    }
    const pg = c.createLinearGradient(0, 0, 0, 110); pg.addColorStop(0, '#5A0E0E'); pg.addColorStop(1, '#9E1C1C');
    c.fillStyle = pg; c.fillRect(0, 0, W, 96);
    for (let i = 0; i * 108 < W; i++) { c.beginPath(); c.arc(54 + i * 108, 96, 54, 0, Math.PI); c.fillStyle = '#9E1C1C'; c.fill(); }
    c.fillStyle = '#D9A93A'; c.fillRect(0, 90, W, 6);
  }

  /* ---------------- captions (word-by-word karaoke) ---------------- */
  let fontReady = false;
  function captions(c, t) {
    const caps = S.captions || [], words = S.words || [];
    for (const cp of caps) {
      if (t < cp.s - 0.001 || t >= cp.e) continue;
      const fade = Math.min(clamp((t - cp.s) / 0.12, 0, 1), clamp((cp.e - t) / 0.1, 0, 1));
      c.save(); c.globalAlpha = fade;
      c.font = `${STYLE.capWeight} ${STYLE.capSize}px "${STYLE.capFont}"`;
      if ('letterSpacing' in c) c.letterSpacing = `${STYLE.capTrack}px`;
      c.textBaseline = 'alphabetic'; c.lineJoin = 'round';
      const ws = cp.words.map(i => words[i]);
      const space = c.measureText(' ').width + STYLE.capTrack;
      const widths = ws.map(w => c.measureText(w.w).width);
      const total = widths.reduce((a, b) => a + b, 0) + space * (ws.length - 1);
      let x = CX - total / 2; const y = (cp.y || 560) + 13;   // cp.y = caption centre [M], +13 = Cinzel 49 px baseline
      ws.forEach((w, k) => {
        const state = t >= w.e ? 'past' : (t >= w.s ? 'active' : 'future');
        const col = state === 'active' ? STYLE.capActive : state === 'past' ? STYLE.capPast : STYLE.capFuture;   // [M] only the spoken word is cyan
        // shadow (down-right), outline, fill
        c.fillStyle = STYLE.capShadow; c.fillText(w.w, x + 3, y + 4);
        c.lineWidth = STYLE.capOutlineW; c.strokeStyle = STYLE.capOutline; c.strokeText(w.w, x, y);
        c.fillStyle = col; c.fillText(w.w, x, y);
        x += widths[k] + space;
      });
      c.restore();
    }
  }

  /* ---------------- shots, camera, transitions ---------------- */
  const shots = S.shots || [];
  function camAt(shot, t) {
    const k = ease.sine(clamp((t - shot.s) / Math.max(0.01, shot.e - shot.s), 0, 1));
    const a = (shot.cam && shot.cam.from) || [CX, CY, 1], b = (shot.cam && shot.cam.to) || a;
    return { x: lerp(a[0], b[0], k), y: lerp(a[1], b[1], k), z: lerp(a[2], b[2], k) };
  }
  // parallax [D, not measured]: back layers (z 0) move 12 % less than the camera, front (z 5) 6 % more
  function para(c, it, cam) {
    const z = it.z || 2, f = (z - 2) * 0.04;
    c.translate((cam.x - CX) * -f, (cam.y - CY) * -f);
  }
  function drawShot(c, shot, t) {
    const cam = camAt(shot, t);
    c.save();
    c.translate(CX, CY); c.scale(cam.z, cam.z); c.translate(-cam.x, -cam.y);
    backdrop(c, shot, t);
    const items = (shot.items || []).slice().sort((p, q) => (p.z || 0) - (q.z || 0));
    c.restore();
    // back-wall cast shadows: silhouettes -> buffer -> one soft dark blur (shadowBlur, no canvas filter)
    sc.setTransform(1, 0, 0, 1, 0, 0); sc.clearRect(0, 0, W, H);
    sc.translate(CX, CY); sc.scale(cam.z, cam.z); sc.translate(-cam.x, -cam.y);
    for (const it of items) if (!it.front) { sc.save(); para(sc, it, cam); drawItem(sc, it, t, cam, 'shadow'); sc.restore(); }
    c.save(); c.setTransform(1, 0, 0, 1, 0, 0);
    c.shadowColor = `rgba(0,0,0,${STYLE.shadowAlpha})`; c.shadowBlur = STYLE.shadowBlur; c.shadowOffsetX = -3 * W;
    c.globalAlpha = 1; c.drawImage(sbuf, 3 * W, 0);
    c.restore();
    lampGlow(c, shot, t);
    c.save(); c.translate(CX, CY); c.scale(cam.z, cam.z); c.translate(-cam.x, -cam.y);
    for (const it of items) { c.save(); para(c, it, cam); drawItem(c, it, t, cam, 'main'); c.restore(); }
    c.restore();
    // atmospheric fog: a veil of the scene's mid-sky colour over everything (lowers contrast like the refs)
    const sky = SKIES[shot.sky || 'amber'] || SKIES.amber;
    c.fillStyle = hexA(sky[2], shot.fog === undefined ? STYLE.fog : shot.fog); c.fillRect(0, 0, W, H);
    haze(c, t);
  }

  const buf = document.createElement('canvas'); buf.width = W; buf.height = H; const bc = buf.getContext('2d');
  const sbuf = document.createElement('canvas'); sbuf.width = W; sbuf.height = H; const sc = sbuf.getContext('2d');

  function draw(t) {
    const cv = document.getElementById('stage'); const c = cv.getContext('2d');
    c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1;
    c.fillStyle = '#000'; c.fillRect(0, 0, W, H);
    const i = shots.findIndex(s => t >= s.s && t < s.e);
    const cur = shots[i >= 0 ? i : shots.length - 1];
    if (!cur) return;
    drawShot(c, cur, t);
    // incoming transition of the CURRENT shot: blend the previous shot over it
    const prev = shots[(i >= 0 ? i : shots.length - 1) - 1];
    const tr = cur.in || 'cut', d = cur.inDur || 0.4, k = (t - cur.s) / d;
    if (prev && k < 1 && tr !== 'cut') {
      if (tr === 'dissolve') {
        bc.setTransform(1, 0, 0, 1, 0, 0); bc.clearRect(0, 0, W, H); drawShot(bc, prev, t);
        c.save(); c.globalAlpha = 1 - ease.sine(clamp(k, 0, 1)); c.drawImage(buf, 0, 0); c.restore();
      } else if (tr === 'slit') {
        // black stage, a vertical light slit opens to reveal the next scene (signature move)
        const kk = ease.in(clamp(k, 0, 1)), wdt = lerp(6, W, kk);
        c.save(); c.fillStyle = '#0B0A09';
        c.fillRect(0, 0, CX - wdt / 2, H); c.fillRect(CX + wdt / 2, 0, CX - wdt / 2 + 1, H);
        c.fillStyle = 'rgba(255,236,190,0.85)'; c.fillRect(CX - wdt / 2 - 2, 0, 3, H); c.fillRect(CX + wdt / 2 - 1, 0, 3, H);
        c.restore();
      } else if (tr === 'fade') {
        c.save(); c.fillStyle = `rgba(0,0,0,${1 - ease.sine(clamp(k, 0, 1))})`; c.fillRect(0, 0, W, H); c.restore();
      }
    }
    dust(c, t);
    vignette(c);
    // curtains
    if (S.curtainIn) { const k2 = clamp((t - S.curtainIn.s) / S.curtainIn.d, 0, 1); if (k2 < 1) curtain(c, ease.sine(k2)); }
    if (S.curtainOut && t >= S.curtainOut.s) curtain(c, 1 - ease.sine(clamp((t - S.curtainOut.s) / S.curtainOut.d, 0, 1)));
    captions(c, t);
  }

  window.MayaStage = { draw };
  window.addEventListener('hf-seek', e => {
    const p = document.fonts ? document.fonts.load(`700 49px "${STYLE.capFont}"`) : null;
    const imgsReady = Promise.all(Object.values(imgs).map(im => im.complete ? 1 : new Promise(r => { im.onload = im.onerror = r; })));
    if (e.detail && e.detail.waitUntil) e.detail.waitUntil(Promise.all([p, imgsReady]).then(() => draw(e.detail.time)));
    draw(e.detail.time);
  });
  // preload every image used
  for (const sh of shots) for (const it of (sh.items || [])) { if (it.src) img(it.src); for (const p of (it.parts || [])) img(p.src); }
  const go = () => draw(window.__hfStartT || 0);
  if (document.fonts) document.fonts.load(`700 49px "${STYLE.capFont}"`).then(go); else go();
})();
