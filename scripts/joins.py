#!/usr/bin/env python3
"""Scene-join finder tuned for the puppet-stage style (lots of dissolves and stage pulls).

Reads every frame at 135x240 grey and labels joins:
  hard      one-frame change spike (>= 5x local median diff, big histogram change)
  dissolve  frame k is explained by a 50/50 blend of k-h and k+h far better than by either end,
            and the two ends differ a lot; extent = run of elevated diffs (frame count reported)
  fade      dissolve through near-black (mean luma dips < 18 % of neighbours)
  pull      sustained vertical camera move (|ty| > 6 px/frame at 1080 wide for >= 8 frames)
            that ends in a different scene (taken from analyze.py frames.csv)

  joins.py VIDEO --frames DIR/frames.csv --out DIR/joins.csv
Detector output is a candidate list: verify with `contact.py cuts VIDEO joins.csv OUT.jpg`.
"""
import argparse, csv
import numpy as np
import cv2


def load(video):
    cap = cv2.VideoCapture(video); fs = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        fs.append(cv2.cvtColor(cv2.resize(f, (135, 240), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    return np.array(fs, np.float32), fps


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('--frames'); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    F, fps = load(a.video); n = len(F)
    d = np.zeros(n); d[1:] = np.abs(F[1:] - F[:-1]).mean((1, 2))
    lum = F.mean((1, 2))
    joins = []
    # hard cuts
    for k in range(2, n - 2):
        loc = np.median(np.r_[d[max(1, k - 8):k], d[k + 1:k + 9]]) + 0.4
        if d[k] > 5 * loc and d[k] > 6:
            joins.append(dict(i=k, kind='hard', frames=1, score=round(d[k] / loc, 1)))
    hard = {j['i'] for j in joins}
    # dissolves / fades
    best = {}
    for h in (4, 6, 9, 12, 16):
        for k in range(h, n - h):
            A, B, M = F[k - h], F[k + h], F[k]
            D = np.abs(A - B).mean()
            if D < 10:
                continue
            eb = np.abs(M - 0.5 * (A + B)).mean()
            ee = min(np.abs(M - A).mean(), np.abs(M - B).mean())
            r = eb / (ee + 1e-3)
            if r < 0.5 and ee > 4:
                if k not in best or r < best[k][0]:
                    best[k] = (r, h, D)
    ks = sorted(best)
    groups, g = [], []
    for k in ks:
        if g and k - g[-1] > 3:
            groups.append(g); g = []
        g.append(k)
    if g:
        groups.append(g)
    for g in groups:
        if len(g) < 2:
            continue
        kc = min(g, key=lambda k: best[k][0])
        if any(abs(kc - hh) < 4 for hh in hard):
            continue
        r, h, D = best[kc]
        # extent: elevated diff run around centre
        base = np.median(d[max(1, kc - 60):min(n, kc + 60)]) + 0.3
        s = kc
        while s > 1 and d[s] > 1.6 * base and kc - s < 60:
            s -= 1
        e = kc
        while e < n - 1 and d[e] > 1.6 * base and e - kc < 60:
            e += 1
        span = max(2 * h, e - s)
        nb = np.r_[lum[max(0, s - 10):s], lum[e:e + 10]].mean() if e < n else lum[s]
        kind = 'fade' if lum[kc] < 0.18 * max(nb, 1) + 3 else 'dissolve'
        joins.append(dict(i=int(kc), kind=kind, frames=int(span), score=round(1 / max(r, 1e-3), 2)))
    # vertical / horizontal pulls from analyze.py camera track
    if a.frames:
        rows = list(csv.DictReader(open(a.frames)))
        ty = np.array([float(r['ty']) for r in rows]) * 6   # analysis width 180 -> 1080
        tx = np.array([float(r['tx']) for r in rows]) * 6
        mv = np.where(np.abs(ty) > 6, np.sign(ty), 0)
        mh = np.where(np.abs(tx) > 6, np.sign(tx), 0)
        for arr, nm in ((mv, 'pull_v'), (mh, 'pull_h')):
            k = 0
            while k < len(arr):
                if arr[k] != 0:
                    s = k
                    while k < len(arr) and arr[k] == arr[s]:
                        k += 1
                    if k - s >= 8:
                        ends_diff = np.abs(F[max(0, s - 1)] - F[min(n - 1, k)]).mean()
                        if ends_diff > 12:
                            sp = float(np.abs((ty if nm == 'pull_v' else tx)[s:k]).mean())
                            joins.append(dict(i=int((s + k) // 2), kind=nm, frames=int(k - s),
                                              score=round(sp, 1)))
                k += 1
    joins.sort(key=lambda j: j['i'])
    with open(a.out, 'w', newline='') as fh:
        w = csv.DictWriter(fh, ['i', 't', 'kind', 'frames', 'score']); w.writeheader()
        for j in joins:
            j['t'] = round(j['i'] / fps, 3); w.writerow(j)
    from collections import Counter
    print(a.video, n, dict(Counter(j['kind'] for j in joins)))


if __name__ == '__main__':
    main()
