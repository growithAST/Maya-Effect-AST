#!/usr/bin/env python3
"""Frame-by-frame style measurement for short vertical videos.

For every frame: colour/brightness stats, sharpness, global camera motion
(similarity transform from tracked corners: pan, zoom, roll), tracking inlier
ratio, motion-compensated residual and histogram distance. From those it finds
cuts (hard, flash, dissolve) including cuts hidden inside fast moves, and splits
the video into shots with per-shot measurements.

Usage:
  .venv/bin/python analyze.py VIDEO.mp4 [VIDEO2 ...] --out OUTDIR [--jobs 6]
Writes OUTDIR/<stem>/frames.csv, shots.csv, cuts.csv, summary.json
"""
import argparse, json, csv, os, sys
from pathlib import Path
from multiprocessing import Pool
import numpy as np
import re as _re


def vid_id(p):
    """Output folder name: leading number of 'NN - title.mp4', else a safe slug of the file name."""
    st = Path(p).stem
    m = _re.match(r'^(\d{1,3})\s*-', st)
    return m.group(1) if m else _re.sub(r'[^A-Za-z0-9_-]+', '_', st)[:48]
import cv2

W, H = 180, 320           # analysis size (9:16)


def frame_feats(bgr):
    small = cv2.resize(bgr, (W, H), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1, 2], None, [16, 6, 6], [0, 180, 0, 256, 0, 256])
    hist = cv2.normalize(hist, None).flatten()
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[..., 0] * 100 / 255
    a = lab[..., 1] - 128
    b = lab[..., 2] - 128
    sat = hsv[..., 1].astype(np.float32) / 255
    # sharpness on a mid-size grey (full res too slow, 180 too small)
    mid = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (360, 640), interpolation=cv2.INTER_AREA)
    sharp = cv2.Laplacian(mid, cv2.CV_64F).var()
    colmean = gray.mean(axis=0)
    black_cols = float((colmean < 12).mean())   # share of near-black columns (flip / letterbox)
    return small, gray, hist, dict(
        L=float(L.mean()), L_p5=float(np.percentile(L, 5)), L_p95=float(np.percentile(L, 95)),
        L_std=float(L.std()), a=float(a.mean()), b=float(b.mean()), sat=float(sat.mean()),
        sharp=float(sharp), black=black_cols)


def global_motion(g0, g1):
    """Similarity transform g0->g1 from LK-tracked corners."""
    pts = cv2.goodFeaturesToTrack(g0, maxCorners=200, qualityLevel=0.01, minDistance=6)
    if pts is None or len(pts) < 8:
        return None
    nxt, st, _ = cv2.calcOpticalFlowPyrLK(g0, g1, pts, None, winSize=(21, 21), maxLevel=3)
    ok = st.flatten() == 1
    p0, p1 = pts[ok], nxt[ok]
    if len(p0) < 8:
        return dict(n=len(pts), inl=0.0)
    M, inliers = cv2.estimateAffinePartial2D(p0, p1, method=cv2.RANSAC, ransacReprojThreshold=2.0)
    if M is None:
        return dict(n=len(pts), inl=0.0)
    s = float(np.hypot(M[0, 0], M[1, 0]))
    rot = float(np.degrees(np.arctan2(M[1, 0], M[0, 0])))
    inl = float(inliers.sum()) / len(pts)
    # residual flow magnitude of non-inlier tracked points = local (object) motion
    d = np.linalg.norm(p1 - p0, axis=2).flatten()
    # shift of the frame CENTRE (corner shift would mix zoom/roll into pan)
    a_, b_ = M[0, 0], M[1, 0]; cx, cy = W / 2, H / 2
    ctx = (a_ - 1) * cx - b_ * cy + M[0, 2]; cty = b_ * cx + (a_ - 1) * cy + M[1, 2]
    return dict(n=len(pts), inl=inl, tx=float(ctx), ty=float(cty), scale=s, rot=rot,
                flow_med=float(np.median(d)), M=M)


def analyze(path, outdir):
    path = Path(path)
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    rows, prev, grays = [], None, []
    while True:
        ok, bgr = cap.read()
        if not ok:
            break
        small, gray, hist, f = frame_feats(bgr)
        f['i'] = len(rows)
        f['t'] = round(f['i'] / fps, 3)
        if prev is None:
            f.update(hd=0, diff=0, resid=0, inl=1, tx=0, ty=0, scale=1, rot=0, flow=0)
        else:
            psmall, pgray, phist = prev
            f['hd'] = float(cv2.compareHist(phist, hist, cv2.HISTCMP_BHATTACHARYYA))
            f['diff'] = float(np.abs(gray.astype(np.int16) - pgray.astype(np.int16)).mean())
            gm = global_motion(pgray, gray)
            if gm is None or 'M' not in gm:
                f.update(inl=0 if gm else 1, tx=0, ty=0, scale=1, rot=0, flow=0, resid=f['diff'])
            else:
                warped = cv2.warpAffine(pgray, gm['M'], (W, H), borderMode=cv2.BORDER_REFLECT)
                m = 8  # ignore borders
                f['resid'] = float(np.abs(warped[m:-m, m:-m].astype(np.int16) - gray[m:-m, m:-m].astype(np.int16)).mean())
                f.update(inl=gm['inl'], tx=gm['tx'] * 1080 / W, ty=gm['ty'] * 1920 / H,
                         scale=gm['scale'], rot=gm['rot'], flow=gm['flow_med'] * 1080 / W)
        rows.append(f)
        grays.append(gray)
        prev = (small, gray, hist)
    cap.release()
    n = len(rows)
    arr = {k: np.array([r[k] for r in rows]) for k in rows[0] if k != 'i'}

    # ---------- cut detection ----------
    # score: histogram jump + motion-compensated residual, normalised by local median
    hd, resid, inl, Ls = arr['hd'], arr['resid'], arr['inl'], arr['L']
    def local_med(x, r=15):
        return np.array([np.median(x[max(0, i - r):i + r + 1]) for i in range(len(x))])
    hd_m, rs_m = local_med(hd), local_med(resid)
    score = (hd / (hd_m + 0.04)) * 0.5 + (resid / (rs_m + 2.0)) * 0.5
    score[0] = 0
    cuts = []
    for i in range(1, n):
        hard = (hd[i] > 0.30 and score[i] > 3.0) or (hd[i] > 0.5) or \
               (resid[i] > 22 and inl[i] < 0.25 and score[i] > 2.5)
        soft = (not hard) and ((hd[i] > 0.18 and score[i] > 2.2) or (inl[i] < 0.15 and resid[i] > 12 and score[i] > 2.0))
        if hard or soft:
            if cuts and i - cuts[-1]['i'] <= 4:   # merge transitions spanning <=4 frames (whip / flash)
                cuts[-1]['span'] = i - cuts[-1]['i'] + 1
                cuts[-1]['score'] = max(cuts[-1]['score'], float(score[i]))
                if hard:
                    cuts[-1]['kind'] = 'hard'
                continue
            kind = 'hard' if hard else 'check'
            # flash: big brightness spike that returns
            if i + 2 < n and Ls[i] - Ls[i - 1] > 25 and Ls[i] - Ls[min(i + 3, n - 1)] > 15:
                kind = 'flash'
            cuts.append(dict(i=i, t=round(i / fps, 3), kind=kind, score=float(score[i]),
                             hd=float(hd[i]), resid=float(resid[i]), inl=float(inl[i]), span=1))

    # relight: big colour change but the camera still tracks the same scene (time-lapse day/night)
    for c in cuts:
        if c['inl'] >= 0.6 and c['kind'] in ('hard', 'check'):
            c['kind'] = 'relight'
    # flip: frame swings edge-on over black (3D card flip); black columns peak near the cut
    blk = arr['black']
    for c in cuts:
        i = c['i']
        loc = blk[max(0, i - 8):min(n, i + c['span'] + 8)]
        c['black_peak'] = round(float(loc.max()), 3)
        if c['black_peak'] > 0.5 and blk[max(0, i - 15)] < 0.2:
            c['kind'] = 'flip'
            nz = np.where(blk[max(0, i - 15):min(n, i + 15)] > 0.05)[0]
            c['flip_frames'] = int(nz[-1] - nz[0] + 1) if len(nz) else 0
    # whip: a cut whose neighbourhood (+-4 f) contains strongly blurred frames
    sharp = arr['sharp']
    for c in cuts:
        i = c['i']
        loc = sharp[max(0, i - 4):min(n, i + c['span'] + 4)]
        ref = np.median(sharp[max(0, i - 30):min(n, i + 30)])
        c['blur_ratio'] = round(float(loc.min() / (ref + 1e-6)), 3)
        if c['kind'] in ('hard', 'check') and c['blur_ratio'] < 0.35:
            c['kind'] = 'whip' if c['kind'] == 'hard' else 'whip?'

    merged = []
    for c in cuts:
        if merged and c['kind'] == 'flip' and merged[-1]['kind'] == 'flip' and c['i'] - merged[-1]['i'] <= 12:
            continue
        merged.append(c)
    cuts = merged
    for c in cuts:
        if c['kind'] == 'flip':
            i = c['i']; seg = blk[max(0, i - 8):min(n, i + 8)]
            c['i'] = int(max(0, i - 8) + int(np.argmax(seg))); c['t'] = round(c['i'] / fps, 3)

    # ---------- shots ----------
    bounds = [0] + [c['i'] for c in cuts if c['kind'] != 'relight'] + [n]
    shots = []
    for s, e in zip(bounds[:-1], bounds[1:]):
        if e - s < 1:
            continue
        sl = slice(s, e)
        sc = arr['scale'][s + 1:e] if e - s > 1 else np.array([1.0])
        tx, ty, rot = arr['tx'][s + 1:e], arr['ty'][s + 1:e], arr['rot'][s + 1:e]
        zoom_total = float(np.prod(sc)) if len(sc) else 1.0
        pan_x, pan_y = float(np.sum(tx)) if len(tx) else 0, float(np.sum(ty)) if len(ty) else 0
        roll = float(np.sum(rot)) if len(rot) else 0
        speed = float(np.median(arr['flow'][s + 1:e])) if e - s > 1 else 0
        if len(tx) > 12:
            path_x, path_y = np.cumsum(tx), np.cumsum(ty)
            k = np.ones(9) / 9
            sm_x = np.convolve(path_x, k, mode='same'); sm_y = np.convolve(path_y, k, mode='same')
            jitter = float(np.sqrt(np.mean((path_x - sm_x)[5:-5] ** 2 + (path_y - sm_y)[5:-5] ** 2)))
        else:
            jitter = 0.0
        sh = arr['sharp'][sl]
        dur = (e - s) / fps
        # camera label
        zps = (zoom_total ** (1 / max(dur, 1e-3)) - 1) * 100   # % per second
        lab = []
        if abs(zps) > 1.5:
            lab.append('push-in' if zps > 0 else 'pull-out')
        if abs(pan_x) / max(dur, .01) > 60:
            lab.append('track/pan-' + ('L' if pan_x > 0 else 'R'))
        if abs(pan_y) / max(dur, .01) > 60:
            lab.append('tilt/ped-' + ('U' if pan_y > 0 else 'D'))
        if abs(roll) / max(dur, .01) > 3:
            lab.append('roll')
        if jitter > 6:
            lab.append('shake')
        if not lab:
            lab.append('static/drift')
        shots.append(dict(
            shot=len(shots) + 1, start=round(s / fps, 3), end=round(e / fps, 3), dur=round(dur, 3), frames=e - s,
            L=round(float(arr['L'][sl].mean()), 1), L_p5=round(float(arr['L_p5'][sl].mean()), 1),
            L_p95=round(float(arr['L_p95'][sl].mean()), 1), L_std=round(float(arr['L_std'][sl].mean()), 1),
            a=round(float(arr['a'][sl].mean()), 1), b=round(float(arr['b'][sl].mean()), 1),
            sat=round(float(arr['sat'][sl].mean()), 3),
            zoom_pct_per_s=round(zps, 2), pan_px_s=round(pan_x / max(dur, .01), 1), tilt_px_s=round(pan_y / max(dur, .01), 1),
            roll_deg=round(roll, 2), flow_px_f=round(speed, 2), jitter=round(jitter, 2),
            sharp_med=round(float(np.median(sh)), 1), sharp_min=round(float(sh.min()), 1),
            blur_frames=int((sh < 0.45 * np.median(sh)).sum()), camera=' + '.join(lab)))

    od = Path(outdir) / vid_id(path)
    od.mkdir(parents=True, exist_ok=True)
    keys = ['i', 't', 'black', 'L', 'L_p5', 'L_p95', 'L_std', 'a', 'b', 'sat', 'sharp', 'hd', 'diff', 'resid', 'inl', 'tx', 'ty', 'scale', 'rot', 'flow']
    with open(od / 'frames.csv', 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(keys + ['score'])
        for r, s in zip(rows, score):
            w.writerow([round(r[k], 4) if isinstance(r[k], float) else r[k] for k in keys] + [round(float(s), 3)])
    for name, data in (('cuts.csv', cuts), ('shots.csv', shots)):
        with open(od / name, 'w', newline='') as fh:
            if data:
                keys = list(dict.fromkeys(k for d in data for k in d))
                w = csv.DictWriter(fh, fieldnames=keys, restval=''); w.writeheader(); w.writerows(data)
    durs = np.array([s['dur'] for s in shots])
    summ = dict(video=path.name, fps=fps, frames=n, duration=round(n / fps, 2), shots=len(shots),
                cuts_hard=sum(c['kind'] == 'hard' for c in cuts), cuts_check=sum(c['kind'] == 'check' for c in cuts),
                cuts_flash=sum(c['kind'] == 'flash' for c in cuts),
                cuts_whip=sum(c['kind'].startswith('whip') for c in cuts),
                cuts_flip=sum(c['kind'] == 'flip' for c in cuts), relights=sum(c['kind'] == 'relight' for c in cuts),
                shot_mean=round(float(durs.mean()), 2), shot_median=round(float(np.median(durs)), 2),
                shot_min=round(float(durs.min()), 2), shot_max=round(float(durs.max()), 2),
                cuts_per_10s=round(10 * (len(shots) - 1) / (n / fps), 2))
    json.dump(summ, open(od / 'summary.json', 'w'), indent=1)
    return summ


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('videos', nargs='+')
    ap.add_argument('--out', required=True)
    ap.add_argument('--jobs', type=int, default=6)
    a = ap.parse_args()
    with Pool(a.jobs) as p:
        res = p.starmap(analyze, [(v, a.out) for v in a.videos])
    for r in res:
        print(json.dumps(r))


if __name__ == '__main__':
    main()
