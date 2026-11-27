#!/usr/bin/env python3
"""Line-weight, pin-joint and rim-glow measurements on full-res stills (1080x1920).

  artmeasure.py VIDEO --out DIR [--at 0.2,0.35,0.5,0.65,0.8]   (fractions of runtime)
For each still:
  stroke widths: dark contour mask (max channel < 75) -> skeleton -> 2 x distance-transform
                 on the skeleton = local stroke width in px. Reports p25 (inner lines), p50, p90 (outer contour).
  pins:          HoughCircles r 3..16 px whose ring is dark and centre is a warm light fill.
  rim glow:      for big light cut-outs, mean luma excess vs background in rings 0-8, 8-16, 16-32, 32-64 px
                 outside the dark contour.
Writes DIR/art.json and DIR/still_<k>.png.
"""
import argparse, json
from pathlib import Path
import numpy as np
import cv2


def skeleton(m):
    m = m.copy(); sk = np.zeros_like(m); el = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))
    while m.any():
        er = cv2.erode(m, el); op = cv2.dilate(er, el)
        sk |= (m & ~op); m = er
    return sk


def strokes(bgr):
    mx = bgr.max(2)
    dark = (mx < 75).astype(np.uint8)
    # keep thin structures only: open-removal of big dark areas (night sky, floor) by width cap
    dt = cv2.distanceTransform(dark, cv2.DIST_L2, 3)
    thick = cv2.dilate((dt > 9).astype(np.uint8), np.ones((21, 21), np.uint8))
    thin = dark & (1 - thick)
    # a contour must border a light fill on at least one side
    light = (bgr.min(2) > 120).astype(np.uint8)
    near_light = cv2.dilate(light, np.ones((9, 9), np.uint8))
    thin = thin & near_light
    sk = skeleton(thin * 255) > 0
    w = 2 * dt[sk]
    w = w[(w >= 1) & (w <= 18)]
    return w


def pins(bgr):
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    cs = cv2.HoughCircles(cv2.medianBlur(g, 3), cv2.HOUGH_GRADIENT, dp=1, minDist=10, param1=120, param2=14,
                          minRadius=3, maxRadius=16)
    out = []
    if cs is None:
        return out
    H, W = g.shape
    for x, y, r in cs[0]:
        x, y, r = int(x), int(y), int(r)
        if x - r - 4 < 0 or y - r - 4 < 0 or x + r + 4 >= W or y + r + 4 >= H:
            continue
        yy, xx = np.ogrid[-r - 4:r + 5, -r - 4:r + 5]
        d = np.sqrt(xx ** 2 + yy ** 2)
        patch = bgr[y - r - 4:y + r + 5, x - r - 4:x + r + 5].astype(np.float32)
        inner = patch[d < r * 0.6].mean(0)
        ring = patch[(d >= r * 0.85) & (d <= r + 1.5)].mean(0)
        if inner.max() > 140 and ring.max() < 95 and inner.max() - ring.max() > 60:
            out.append(dict(x=x, y=y, r=r, fill='#%02X%02X%02X' % tuple(int(v) for v in inner[::-1])))
    return out


def rim(bgr):
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    fill = (bgr.min(2) > 140).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(fill)
    big = np.zeros_like(fill)
    for i in range(1, n):
        if st[i, 4] > 4000:
            big[lab == i] = 1
    if big.sum() == 0:
        return None
    obj = cv2.dilate(big, np.ones((15, 15), np.uint8))       # include the dark contour
    dist = cv2.distanceTransform(1 - obj, cv2.DIST_L2, 3)
    bg = g[(dist > 90) & (dist < 160)]
    if bg.size < 100:
        return None
    base = float(np.median(bg))
    return {f'{a}-{b}px': round(float(np.median(g[(dist > a) & (dist <= b)])) - base, 1)
            for a, b in ((0, 8), (8, 16), (16, 32), (32, 64))}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('--out', required=True)
    ap.add_argument('--at', default='0.2,0.35,0.5,0.65,0.8')
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(a.video); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    allw, allp, rims, per = [], [], [], []
    for k, fr in enumerate(float(x) for x in a.at.split(',')):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * fr)); ok, f = cap.read()
        if not ok:
            continue
        cv2.imwrite(str(out / f'still_{k}.png'), f)
        w = strokes(f); p = pins(f); r = rim(f)
        allw.extend(w.tolist()); allp.extend(p)
        if r:
            rims.append(r)
        per.append(dict(frac=fr, stroke_p50=float(np.median(w)) if len(w) else None, pins=len(p), rim=r))
    W = np.array(allw)
    res = dict(stills=len(per), stroke_px=dict(p25=float(np.percentile(W, 25)), p50=float(np.median(W)),
                                               p75=float(np.percentile(W, 75)), p90=float(np.percentile(W, 90))) if len(W) else None,
               pins_found=len(allp), pin_r_med=float(np.median([p['r'] for p in allp])) if allp else None,
               pin_r_p25_p75=[float(np.percentile([p['r'] for p in allp], q)) for q in (25, 75)] if allp else None,
               pin_fills=[p['fill'] for p in allp[:12]],
               rim_med={k: float(np.median([r[k] for r in rims])) for k in rims[0]} if rims else None, per_still=per)
    json.dump(res, open(out / 'art.json', 'w'), indent=1)
    print(a.video, json.dumps({k: v for k, v in res.items() if k != 'per_still'}))


if __name__ == '__main__':
    main()
