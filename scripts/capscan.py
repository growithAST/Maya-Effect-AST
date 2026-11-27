#!/usr/bin/env python3
"""Caption scanner for the puppet-stage style (moving single-line small-caps captions).

Samples a frame every --every s at full resolution, finds the caption line (a short
horizontal band of bright white / cyan glyphs with dark outlines), and records per sample:
  t, found, x0, x1, y0, y1 (glyph box), cap_px (tallest glyph run), centre_y,
  n_white, n_cyan, n_grey (word-state pixel counts), mean colours of each state,
  outline/shadow darkness below-right of glyphs.

  capscan.py VIDEO --out DIR [--every 0.5]
Writes DIR/captions.csv and DIR/captions_summary.json
"""
import argparse, csv, json
from pathlib import Path
import numpy as np
import cv2


def masks(rgb):
    r, g, b = [rgb[..., i].astype(np.int16) for i in range(3)]
    mn = np.minimum(np.minimum(r, g), b)
    mx = np.maximum(np.maximum(r, g), b)
    white = (mn > 205) & (mx - mn < 30)
    cyan = (g > 150) & (b > 140) & (r < g - 45) & (np.abs(g - b) < 45)
    grey = (mn > 120) & (mx < 205) & (mx - mn < 22)
    dark = (mx < 70)
    return white, cyan, grey, dark


def find_band(rgb):
    white, cyan, grey, dark = masks(rgb)
    bright = (white | cyan).astype(np.uint8)
    # glyph pixels must have a dark outline pixel within 3 px (text has a thin dark stroke)
    dk = cv2.dilate(dark.astype(np.uint8), np.ones((7, 7), np.uint8))
    cand = bright & dk
    closed = cv2.morphologyEx(cand, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (31, 9)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(closed)
    best = None
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if not (14 <= h <= 90 and w >= 60 and w / h >= 2.2):
            continue
        fill = cand[y:y + h, x:x + w].mean()
        if fill < 0.06 or fill > 0.6:
            continue
        score = w * fill
        if best is None or score > best[0]:
            best = (score, x, y, w, h)
    if best is None:
        return None
    _, x, y, w, h = best
    # extend horizontally to include grey (upcoming) words on the same band
    row = slice(y, y + h)
    gcols = (grey[row] & (cv2.dilate(dark.astype(np.uint8), np.ones((7, 7), np.uint8))[row] > 0)).sum(0)
    xs = np.where((white[row] | cyan[row]).sum(0) + (gcols > 2) * 1 > 0)[0]
    x0, x1 = x, x + w
    if len(xs):
        # grow to contiguous text-ish columns with gaps < 40 px
        cols = set(xs.tolist())
        while any(c in cols for c in range(x0 - 40, x0)):
            x0 = min(c for c in range(x0 - 40, x0) if c in cols)
        while any(c in cols for c in range(x1, x1 + 40)):
            x1 = max(c for c in range(x1, x1 + 40) if c in cols) + 1
    box = (slice(y, y + h), slice(x0, x1))
    ws, cs = white[box], cyan[box]
    gs = grey[box] & (cv2.dilate(dark.astype(np.uint8), np.ones((5, 5), np.uint8))[box] > 0)
    rows = np.where((ws | cs).sum(1) > 0)[0]
    cap = int(rows.max() - rows.min() + 1) if len(rows) else 0
    sub = rgb[box]
    mc = lambda m: [int(v) for v in sub[m].mean(0)] if m.sum() > 20 else None
    return dict(x0=int(x0), x1=int(x1), y0=int(y + rows.min()) if len(rows) else int(y),
                y1=int(y + rows.max()) if len(rows) else int(y + h), cap_px=cap,
                n_white=int(ws.sum()), n_cyan=int(cs.sum()), n_grey=int(gs.sum()),
                c_white=mc(ws), c_cyan=mc(cs), c_grey=mc(gs))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('--out', required=True)
    ap.add_argument('--every', type=float, default=0.5)
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(a.video); fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); step = max(1, round(a.every * fps))
    rows = []
    for i in range(0, n, step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, i); ok, f = cap.read()
        if not ok:
            break
        rgb = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
        b = find_band(rgb)
        r = dict(t=round(i / fps, 2), found=int(b is not None))
        if b:
            r.update({k: (json.dumps(v) if isinstance(v, list) else v) for k, v in b.items()})
            r['cy'] = (b['y0'] + b['y1']) // 2
        rows.append(r)
    keys = ['t', 'found', 'x0', 'x1', 'y0', 'y1', 'cy', 'cap_px', 'n_white', 'n_cyan', 'n_grey', 'c_white', 'c_cyan', 'c_grey']
    with open(out / 'captions.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, keys); w.writeheader(); [w.writerow({k: r.get(k, '') for k in keys}) for r in rows]
    f = [r for r in rows if r['found']]
    def pct(v, q): return float(np.percentile(v, q)) if len(v) else None
    cys = [r['cy'] for r in f]; caps = [r['cap_px'] for r in f]
    summ = dict(samples=len(rows), coverage=round(len(f) / max(1, len(rows)), 3),
                cy_p10=pct(cys, 10), cy_med=pct(cys, 50), cy_p90=pct(cys, 90),
                cap_med=pct(caps, 50), width_med=pct([r['x1'] - r['x0'] for r in f], 50),
                xc_med=pct([(r['x0'] + r['x1']) / 2 for r in f], 50),
                share_with_cyan=round(sum(1 for r in f if r['n_cyan'] > 60) / max(1, len(f)), 3),
                share_with_grey=round(sum(1 for r in f if r['n_grey'] > 120) / max(1, len(f)), 3))
    for k in ('white', 'cyan', 'grey'):
        cs = [json.loads(r['c_' + k]) for r in f if r.get('c_' + k) and r['c_' + k] != 'null' and r['n_' + k] > 80]
        summ['col_' + k] = '#%02X%02X%02X' % tuple(int(np.median([c[j] for c in cs])) for j in range(3)) if cs else None
    json.dump(summ, open(out / 'captions_summary.json', 'w'), indent=1)
    print(a.video, json.dumps(summ))


if __name__ == '__main__':
    main()
