#!/usr/bin/env python3
"""Sample colours from the pixels.

Per video: k-means palette (8 colours, weighted by share) on every 10th frame,
the sky/background colour (median of the top 12% rows, frames where that region is
flat), the caption band excluded. Also global grading stats (L mean, p5/p95, sat,
warm/cool b*). Writes palette.json + palette.png (swatch strip) per video and
all_palettes.png.
Usage: palette.py VIDEO [...] --out DIR
"""
import argparse, json
from pathlib import Path
import numpy as np
import re as _re
import cv2


def vid_id(p):
    """Output folder name: leading number of 'NN - title.mp4', else a safe slug of the file name."""
    st = Path(p).stem
    m = _re.match(r'^(\d{1,3})\s*-', st)
    return m.group(1) if m else _re.sub(r'[^A-Za-z0-9_-]+', '_', st)[:48]
from sklearn.cluster import KMeans


def hexc(c):
    b, g, r = [int(round(x)) for x in c]
    return f"#{r:02X}{g:02X}{b:02X}"


def run(path, outdir, k=8):
    cap = cv2.VideoCapture(str(path)); i = 0; px = []; tops = []; Ls = []; sats = []; bs = []; p5 = []; p95 = []
    while True:
        ok, f = cap.read()
        if not ok: break
        if i % 10 == 0:
            s = cv2.resize(f, (108, 192), interpolation=cv2.INTER_AREA)
            s2 = np.concatenate([s[:140], s[160:]])          # drop caption band (y 1400-1600)
            px.append(s2.reshape(-1, 3))
            top = s[:23].reshape(-1, 3).astype(np.float32)
            if top.std(0).mean() < 14:                         # flat sky / studio backdrop
                tops.append(np.median(top, 0))
            lab = cv2.cvtColor(s, cv2.COLOR_BGR2LAB).astype(np.float32)
            L = lab[..., 0] * 100 / 255
            Ls.append(L.mean()); p5.append(np.percentile(L, 5)); p95.append(np.percentile(L, 95))
            bs.append(lab[..., 2].mean() - 128)
            sats.append(cv2.cvtColor(s, cv2.COLOR_BGR2HSV)[..., 1].mean() / 255)
        i += 1
    X = np.concatenate(px).astype(np.float32)
    km = KMeans(k, n_init=3, random_state=0).fit(X[::3])
    lab_ = np.bincount(km.labels_, minlength=k) / len(km.labels_)
    order = np.argsort(-lab_)
    pal = [dict(hex=hexc(km.cluster_centers_[j]), share=round(float(lab_[j]), 3)) for j in order]
    res = dict(video=Path(path).name, palette=pal,
               backdrop=hexc(np.median(tops, 0)) if tops else None, backdrop_frames=round(len(tops) / max(1, len(Ls)), 2),
               L_mean=round(float(np.mean(Ls)), 1), L_p5=round(float(np.mean(p5)), 1), L_p95=round(float(np.mean(p95)), 1),
               sat_mean=round(float(np.mean(sats)), 3), b_mean=round(float(np.mean(bs)), 1))
    od = Path(outdir) / vid_id(path); od.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(od / 'palette.json', 'w'), indent=1)
    strip = np.zeros((60, 600, 3), np.uint8); x = 0
    for p, j in zip(pal, order):
        w = max(1, int(round(p['share'] * 600)))
        strip[:, x:x + w] = km.cluster_centers_[j]; x += w
    cv2.putText(strip, vid_id(path), (4, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    cv2.imwrite(str(od / 'palette.png'), strip)
    return res


if __name__ == '__main__':
    from multiprocessing import Pool
    ap = argparse.ArgumentParser(); ap.add_argument('videos', nargs='+'); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    with Pool(7) as p:
        res = p.starmap(run, [(v, a.out) for v in a.videos])
    strips = [cv2.imread(str(Path(a.out) / vid_id(v) / 'palette.png')) for v in a.videos]
    cv2.imwrite(str(Path(a.out) / 'all_palettes.png'), np.concatenate(strips))
    for r in res:
        print(json.dumps(r))
