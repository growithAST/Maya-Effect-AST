#!/usr/bin/env python3
"""Stage-lighting measurements for the puppet-stage style.

  stage.py VIDEO --frames DIR/frames.csv --out DIR/stage   [--every 1.0]
Writes:
  mean_frame.png      average of sampled frames (shows the fixed light layout: vignette, lamp glow)
  stage.json          glow centre, vignette falloff (luma vs normalised radius), band colours,
                      floor-line row histogram, flicker spectrum of static stretches
"""
import argparse, csv, json
from pathlib import Path
import numpy as np
import cv2


def hexc(c):
    return '#%02X%02X%02X' % tuple(int(round(v)) for v in c)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('--frames'); ap.add_argument('--out', required=True)
    ap.add_argument('--every', type=float, default=1.0)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(a.video); fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); step = max(1, round(a.every * fps))
    acc = None; k = 0; floor_rows = []; corner = []; centre = []
    W, H = 270, 480
    yy, xx = np.mgrid[0:H, 0:W]
    for i in range(0, n, step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, i); ok, f = cap.read()
        if not ok:
            break
        s = cv2.resize(f, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)
        acc = s if acc is None else acc + s; k += 1
        g = cv2.cvtColor(s.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
        corner.append(np.mean([g[:24, :24].mean(), g[:24, -24:].mean(), g[-24:, :24].mean(), g[-24:, -24:].mean()]))
        centre.append(g[H // 2 - 40:H // 2 + 40, W // 2 - 40:W // 2 + 40].mean())
        # floor line: strongest long horizontal luminance step in lower 55 %
        gy = np.abs(np.diff(cv2.GaussianBlur(g, (0, 0), 2), axis=0)).mean(1)
        lo = int(H * 0.45)
        r = lo + int(np.argmax(gy[lo:H - 10]))
        if gy[r] > 2.5:
            floor_rows.append(r * 1920 / H)
    mean = acc / max(k, 1)
    cv2.imwrite(str(out / 'mean_frame.png'), cv2.resize(mean.astype(np.uint8), (540, 960)))
    gm = cv2.cvtColor(mean.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
    bl = cv2.GaussianBlur(gm, (0, 0), 25)
    cyx = np.unravel_index(np.argmax(bl), bl.shape)
    # radial profile from frame centre, radius normalised to the half-diagonal
    rr = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / np.sqrt(2)
    prof = [float(gm[(rr >= b) & (rr < b + 0.1)].mean()) for b in np.arange(0, 1.0, 0.1)]
    bands = {}
    for nm, (y0, y1) in dict(top=(0, .2), upper=(.2, .45), mid=(.45, .7), lower=(.7, .85), bottom=(.85, 1)).items():
        bands[nm] = hexc(mean[int(H * y0):int(H * y1), int(W * .15):int(W * .85)].reshape(-1, 3).mean(0)[::-1])
    res = dict(samples=k, glow_centre_px=[int(cyx[1] * 1080 / W), int(cyx[0] * 1920 / H)],
               radial_luma=[round(v, 1) for v in prof],
               corner_to_centre=round(float(np.median(corner)) / max(1, float(np.median(centre))), 3),
               corner_luma_med=round(float(np.median(corner)), 1), centre_luma_med=round(float(np.median(centre)), 1),
               bands=bands,
               floor_row_med=float(np.median(floor_rows)) if floor_rows else None,
               floor_row_p25=float(np.percentile(floor_rows, 25)) if floor_rows else None,
               floor_row_p75=float(np.percentile(floor_rows, 75)) if floor_rows else None)
    # flicker: luma of static stretches (no cut, tiny camera motion), detrended, FFT
    if a.frames:
        R = list(csv.DictReader(open(a.frames)))
        L = np.array([float(r['L']) for r in R]); mot = np.array([abs(float(r['tx'])) + abs(float(r['ty'])) + abs(float(r['scale']) - 1) * 100 for r in R])
        hd = np.array([float(r['hd']) for r in R])
        static = (mot < 0.6) & (hd < 0.05)
        runs, s = [], None
        for i, v in enumerate(static):
            if v and s is None:
                s = i
            if (not v or i == len(static) - 1) and s is not None:
                if i - s >= 45:
                    runs.append((s, i))
                s = None
        amps, peaks = [], []
        for s, e in runs:
            seg = L[s:e] - np.convolve(L[s:e], np.ones(15) / 15, mode='same')
            seg = seg[8:-8]
            if len(seg) < 40:
                continue
            amps.append(float(seg.std()))
            sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))); fr = np.fft.rfftfreq(len(seg), 1 / fps)
            sp[0] = 0; peaks.append(float(fr[int(np.argmax(sp))]))
        res['flicker'] = dict(static_runs=len(runs), static_seconds=round(sum(e - s for s, e in runs) / fps, 1),
                              luma_std_Lstar=round(float(np.median(amps)), 3) if amps else None,
                              peak_hz_med=round(float(np.median(peaks)), 2) if peaks else None)
    json.dump(res, open(out / 'stage.json', 'w'), indent=1)
    print(a.video, json.dumps(res))


if __name__ == '__main__':
    main()
