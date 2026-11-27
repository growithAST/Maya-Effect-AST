#!/usr/bin/env python3
"""Contact sheets for checking a video by eye.

  contact.py grid  VIDEO OUT.jpg [--every 0.5] [--cols 8] [--w 160] [--start S --end E]
  contact.py frames VIDEO OUT.jpg --at 12,13,14 (frame numbers) [--cols 6] [--w 270]
  contact.py cuts  VIDEO CUTS.csv OUT.jpg   (frames i-2..i+1 around every cut, one row per cut)
  contact.py peaks VIDEO FRAMES.csv OUT.jpg [--top 12]  (strongest change points NOT in cuts.csv)
Each tile is labelled with frame number and time.
"""
import sys, csv, argparse
from pathlib import Path
import numpy as np
import cv2


def read_frames(path, idxs, w):
    idxs = sorted(set(i for i in idxs if i >= 0))
    cap = cv2.VideoCapture(str(path))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    out, want, i = {}, set(idxs), 0
    last = max(idxs) if idxs else -1
    while i <= last:
        ok, f = cap.read()
        if not ok:
            break
        if i in want:
            h = int(f.shape[0] * w / f.shape[1])
            t = cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA)
            lab = f"{i} {i / fps:.2f}s"
            cv2.rectangle(t, (0, 0), (w, 16), (0, 0, 0), -1)
            cv2.putText(t, lab, (3, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
            out[i] = t
        i += 1
    return out, fps, n


def sheet(tiles, cols, pad=4):
    if not tiles:
        return np.zeros((10, 10, 3), np.uint8)
    h, w = next(t for t in tiles if t is not None).shape[:2]
    rows = (len(tiles) + cols - 1) // cols
    img = np.full((rows * (h + pad) + pad, cols * (w + pad) + pad, 3), 40, np.uint8)
    for k, t in enumerate(tiles):
        r, c = divmod(k, cols)
        if t is None:
            continue
        img[pad + r * (h + pad):pad + r * (h + pad) + h, pad + c * (w + pad):pad + c * (w + pad) + w] = t
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode')
    ap.add_argument('video')
    ap.add_argument('a')
    ap.add_argument('b', nargs='?')
    ap.add_argument('--every', type=float, default=0.5)
    ap.add_argument('--cols', type=int, default=8)
    ap.add_argument('--w', type=int, default=160)
    ap.add_argument('--at', default='')
    ap.add_argument('--top', type=int, default=12)
    ap.add_argument('--start', type=float, default=0)
    ap.add_argument('--end', type=float, default=1e9)
    a = ap.parse_args()
    cap = cv2.VideoCapture(a.video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    if a.mode == 'grid':
        s, e = int(a.start * fps), min(n - 1, int(a.end * fps))
        idx = list(range(s, e + 1, max(1, round(a.every * fps))))
        fr, _, _ = read_frames(a.video, idx, a.w)
        cv2.imwrite(a.a, sheet([fr.get(i) for i in idx], a.cols), [cv2.IMWRITE_JPEG_QUALITY, 82])
    elif a.mode == 'frames':
        idx = [int(x) for x in a.at.split(',') if x]
        fr, _, _ = read_frames(a.video, idx, a.w)
        cv2.imwrite(a.a, sheet([fr.get(i) for i in idx], a.cols), [cv2.IMWRITE_JPEG_QUALITY, 85])
    elif a.mode == 'cands':
        # one row per candidate: frames i-6, i-3, i-1, i, i+3, i+6, labelled with candidate number + auto kind
        rows = list(csv.DictReader(open(a.a)))
        offs = (-6, -3, -1, 0, 3, 6)
        idx = [int(r['i']) + d for r in rows for d in offs]
        fr, _, _ = read_frames(a.video, idx, a.w)
        tiles = []
        for k, r in enumerate(rows):
            for j, d in enumerate(offs):
                t = fr.get(int(r['i']) + d)
                if t is not None and j == 0:
                    t = t.copy(); cv2.rectangle(t, (0, 16), (a.w, 34), (0, 0, 160), -1)
                    cv2.putText(t, f"#{k + 1} {r['kind']}", (3, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
                tiles.append(t)
        cv2.imwrite(a.b, sheet(tiles, len(offs)), [cv2.IMWRITE_JPEG_QUALITY, 80])
    elif a.mode in ('cuts', 'peaks'):
        rows = list(csv.DictReader(open(a.a)))
        if a.mode == 'cuts':
            centers = [int(r['i']) for r in rows]
        else:
            cutf = Path(a.a).with_name('cuts.csv')
            cut_i = {int(r['i']) for r in csv.DictReader(open(cutf))} if cutf.exists() else set()
            sc = sorted(rows, key=lambda r: -float(r['score']))
            centers = []
            for r in sc:
                i = int(r['i'])
                if any(abs(i - c) <= 3 for c in cut_i | set(centers)):
                    continue
                centers.append(i)
                if len(centers) >= a.top:
                    break
            centers.sort()
        idx = [c + d for c in centers for d in (-2, -1, 0, 1)]
        fr, _, _ = read_frames(a.video, idx, a.w)
        tiles = [fr.get(i) for i in idx]
        cv2.imwrite(a.b, sheet(tiles, 4 * max(1, a.cols // 4) if a.cols >= 8 else 4), [cv2.IMWRITE_JPEG_QUALITY, 80])


if __name__ == '__main__':
    main()
