#!/usr/bin/env python3
"""Find the 'light slit' transition: dark stage with a narrow bright vertical slit that widens.
  slitscan.py VIDEO  -> prints JSON list of events {t0, t1, frames}"""
import sys, json, numpy as np, cv2
cap = cv2.VideoCapture(sys.argv[1]); fps = cap.get(cv2.CAP_PROP_FPS) or 30
hits, i = [], 0
while True:
    ok, f = cap.read()
    if not ok: break
    if i % 2 == 0:
        g = cv2.cvtColor(cv2.resize(f, (108, 192)), cv2.COLOR_BGR2GRAY).astype(float)
        col = g[20:-20].mean(0)
        centre = col[50:58].max(); sides = np.r_[col[5:30], col[-30:-5]].mean()
        if sides < 40 and centre > 2.2 * sides + 15: hits.append(i)
    i += 1
ev, s, p = [], None, None
for h in hits:
    if s is None: s = p = h; continue
    if h - p > 4: ev.append((s, p)); s = h
    p = h
if s is not None: ev.append((s, p))
print(json.dumps([dict(t0=round(a / fps, 2), t1=round(b / fps, 2), frames=b - a + 2) for a, b in ev if b - a >= 4]))
