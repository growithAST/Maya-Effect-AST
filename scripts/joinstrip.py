#!/usr/bin/env python3
"""Eye-check strips: one row per join candidate, frames at offsets around it.
  joinstrip.py VIDEO JOINS.csv OUT.jpg [--offs -12,-6,-2,0,2,6,12] [--w 96]"""
import argparse, csv
import numpy as np, cv2
ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('joins'); ap.add_argument('out')
ap.add_argument('--offs', default='-12,-6,-2,0,2,6,12'); ap.add_argument('--w', type=int, default=96)
a = ap.parse_args(); offs = [int(x) for x in a.offs.split(',')]
J = list(csv.DictReader(open(a.joins)))
cap = cv2.VideoCapture(a.video); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
h = a.w * 16 // 9; rows = []
for r in J:
    i = int(r['i']); tiles = []
    for o in offs:
        cap.set(cv2.CAP_PROP_POS_FRAMES, min(n - 1, max(0, i + o))); ok, f = cap.read()
        t = cv2.resize(f, (a.w, h)) if ok else np.zeros((h, a.w, 3), np.uint8)
        tiles.append(t); tiles.append(np.full((h, 2, 3), 60, np.uint8))
    lab = np.zeros((h, 150, 3), np.uint8)
    for k, s in enumerate([f"{r['i']} {r['t']}s", r['kind'], f"{r['frames']}f s{r['score']}"]):
        cv2.putText(lab, s, (4, 20 + 20 * k), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    rows.append(np.hstack([lab] + tiles)); rows.append(np.full((3, rows[-1].shape[1], 3), 90, np.uint8))
cv2.imwrite(a.out, np.vstack(rows) if rows else np.zeros((10, 10, 3), np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 80])
