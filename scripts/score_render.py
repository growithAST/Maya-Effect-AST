#!/usr/bin/env python3
"""Quality gate: grade snapshots or a render against the measured reference ranges, and build the
side-by-side sheet against the closest reference frames.

  score_render.py (VIDEO.mp4 | SNAPSHOT_DIR) [--refs ANALYSIS_DIR] [--out DIR]
  --refs  the reference analysis folder (default: 09_Videos/maya effects skill/analysis) – only used
          for the side-by-side sheet; reference frames are never copied into the skill or a reel.
Checks (PASS / WARN / FAIL with the measured range; values in references/data/scorer_reference_values.json):
  frame:  mean L*, saturation, corner/centre luma (vignette), glow centre y, caption cap height,
          caption colours (past / active / upcoming), caption y band, outline width p90, pin radius
  video:  scene changes per minute, longest gap, still-camera share, dissolve length, LUFS, true peak
Writes OUT/score.json, OUT/round_ours_vs_ref.png
"""
import argparse, json, os, subprocess, re, sys
from pathlib import Path
import numpy as np
import cv2

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from capscan import find_band          # noqa: E402
from artmeasure import strokes, pins   # noqa: E402

REF = json.loads((HERE.parent / 'references' / 'data' / 'scorer_reference_values.json').read_text())


def hex2rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def frames_from(src, n=16):
    p = Path(src)
    if p.is_dir():
        fs = sorted(p.glob('*.png'))
        return [(f.name, cv2.imread(str(f))) for f in fs if 'contact' not in f.name]
    cap = cv2.VideoCapture(str(p)); N = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); fps = cap.get(cv2.CAP_PROP_FPS) or 30
    out = []
    for k in range(n):
        i = int(N * (k + 0.5) / n); cap.set(cv2.CAP_PROP_POS_FRAMES, i); ok, f = cap.read()
        if ok:
            out.append((f'{i / fps:.1f}s', f))
    return out


def frame_metrics(f):
    Hh, Ww = f.shape[:2]
    lab = cv2.cvtColor(f, cv2.COLOR_BGR2LAB).astype(float)
    hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV).astype(float)
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(float)
    s = 120
    corner = np.mean([g[:s, :s].mean(), g[:s, -s:].mean(), g[-s:, :s].mean(), g[-s:, -s:].mean()])
    centre = g[Hh // 2 - 160:Hh // 2 + 160, Ww // 2 - 160:Ww // 2 + 160].mean()
    bl = cv2.GaussianBlur(cv2.resize(g, (Ww // 4, Hh // 4)), (0, 0), 25)
    gy = int(np.unravel_index(np.argmax(bl), bl.shape)[0] * 4 * 1920 / Hh)   # in 9:16 units
    m = dict(L=float(lab[..., 0].mean() * 100 / 255), sat=float(hsv[..., 1].mean() / 255),
             corner_to_centre=float(corner / max(centre, 1)), glow_y=int(gy))
    b = find_band(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
    if b:
        m.update(cap_px=b['cap_px'], cap_cy=(b['y0'] + b['y1']) // 2, c_white=b['c_white'], c_cyan=b['c_cyan'], c_grey=b['c_grey'])
    w = strokes(f)
    if len(w):
        m['stroke_p90'] = float(np.percentile(w, 90))
    pr = [p['r'] for p in pins(f)]
    if pr:
        m['pin_r'] = float(np.median(pr))
    return m


def grade(name, v, lo, hi, warn_pad):
    if v is None:
        return dict(check=name, value=None, range=[lo, hi], result='SKIP')
    r = 'PASS' if lo - 1e-6 <= round(v, 3) <= hi + 1e-6 else ('WARN' if lo - warn_pad <= v <= hi + warn_pad else 'FAIL')
    return dict(check=name, value=round(v, 3), range=[lo, hi], result=r)


def colour_check(name, got, want, tol=40):
    if not got:
        return dict(check=name, value=None, result='SKIP')
    d = float(np.linalg.norm(np.array(got, float) - hex2rgb(want)))
    return dict(check=name, value='#%02X%02X%02X' % tuple(int(x) for x in got), target=want, dist=round(d, 1),
                result='PASS' if d <= tol else ('WARN' if d <= 2 * tol else 'FAIL'))


def side_by_side(frames, refs_dir, out):
    refs = sorted(Path(refs_dir).glob('[0-9][0-9]/art/still_*.png'))
    refs = [r for r in refs if not r.parent.parent.name == '06']   # 06 is the paper-map outlier
    if not refs:
        return None
    def sig(img):
        h = cv2.calcHist([cv2.cvtColor(cv2.resize(img, (90, 160)), cv2.COLOR_BGR2HSV)], [0, 1, 2], None, [12, 4, 4], [0, 180, 0, 256, 0, 256])
        return cv2.normalize(h, None).flatten()
    rs = [(r, sig(cv2.imread(str(r)))) for r in refs]
    rows = []
    for name, f in frames[:6]:
        s = sig(f)
        best = min(rs, key=lambda x: cv2.compareHist(s, x[1], cv2.HISTCMP_BHATTACHARYYA))
        a = cv2.resize(f, (360, 640)); b = cv2.resize(cv2.imread(str(best[0])), (360, 640))   # 16:9 frames are squeezed for the sheet
        for im, lab in ((a, f'OURS {name}'), (b, f'REF {best[0].parent.parent.name}/{best[0].stem}')):
            cv2.rectangle(im, (0, 0), (360, 26), (0, 0, 0), -1); cv2.putText(im, lab, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
        rows.append(np.hstack([a, np.full((640, 6, 3), 40, np.uint8), b]))
    pairs = [np.hstack([rows[i], np.full((640, 20, 3), 20, np.uint8), rows[i + 1]]) if i + 1 < len(rows) else
             np.hstack([rows[i], np.full((640, 20 + rows[i].shape[1], 3), 20, np.uint8)]) for i in range(0, len(rows), 2)]
    cv2.imwrite(str(out), np.vstack(pairs))
    return str(out)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('src')
    ap.add_argument('--refs', default=os.environ.get('MAYA_REFS', ''), help='reference analysis folder (optional; only for the side-by-side sheet)')
    ap.add_argument('--out')
    a = ap.parse_args()
    out = Path(a.out or (Path(a.src).parent if Path(a.src).is_file() else Path(a.src)) / 'score'); out.mkdir(parents=True, exist_ok=True)
    frames = frames_from(a.src)
    M = [frame_metrics(f) for _, f in frames]
    med = lambda k: float(np.median([m[k] for m in M if k in m])) if any(k in m for m in M) else None
    R = REF
    res = [grade('mean L*', med('L'), *R['L_mean'], 4), grade('saturation', med('sat'), *R['sat_mean'], 0.06),
           grade('corner/centre luma (vignette)', med('corner_to_centre'), *R['corner_to_centre'], 0.06),
           grade('glow centre y px', med('glow_y'), *R['glow_y'], 150),
           grade('caption cap height px', med('cap_px'), *R['cap_px'], 3),
           grade('caption centre y px', med('cap_cy'), *R['cap_cy'], 120) if frames and frames[0][1].shape[0] > frames[0][1].shape[1] else dict(check='caption centre y (9:16 only)', value=None, result='SKIP'),
           grade('outline width p90 px', med('stroke_p90'), *R['stroke_p90'], 1.0),
           grade('pin radius px (info: Hough also hits ear discs)', med('pin_r'), *R['pin_r'], 99)]
    def mcol(k):   # median colour over all frames that show that word state (fades and joins are outliers)
        cs = [m[k] for m in M if m.get(k)]
        return [float(np.median([c[i] for c in cs])) for i in range(3)] if cs else None
    cw, cc, cg = mcol('c_white'), mcol('c_cyan'), mcol('c_grey')
    res += [colour_check('caption past (white)', cw, R['cap_white']), colour_check('caption active (cyan)', cc, R['cap_cyan']),
            colour_check('caption upcoming (grey)', cg, R['cap_grey'])]
    if Path(a.src).is_file():
        an = out / 'an'
        py = sys.executable
        subprocess.run([py, str(HERE / 'video_frames.py'), a.src, str(an)], check=False, capture_output=True)
        js = an / 'summary.json'
        if js.exists():
            S = json.loads(js.read_text())
            res += [grade('scene changes / min', S.get('change_events_per_min'), *R['change_events_per_min'], 4),
                    grade('longest gap without a change s', S.get('max_gap_s'), *R['max_gap_s'], 4),
                    grade('still-camera share', S.get('still_share'), *R['still_share'], 0.05)]
        ch = subprocess.run(['ffmpeg', '-nostats', '-i', a.src, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
        if 'Summary:' in ch:
            tail = ch[ch.rfind('Summary:'):]
            li = float(re.search(r'I:\s+(-?[\d.]+)', tail).group(1)); pk = float(re.search(r'Peak:\s+(-?[\d.]+)', tail).group(1))
            res += [grade('loudness LUFS', li, -15.0, -13.0, 1.0), grade('true peak dBFS (ours -1 target, refs -0.3)', pk, -6.0, -0.5, 0.5)]
    sheet = side_by_side(frames, a.refs, out / 'round_ours_vs_ref.png') if a.refs and Path(a.refs).is_dir() else None
    score = sum(1 for r in res if r['result'] == 'PASS') / max(1, sum(1 for r in res if r['result'] != 'SKIP'))
    J = dict(source=a.src, frames=len(frames), pass_share=round(score, 3), checks=res, sheet=sheet)
    (out / 'score.json').write_text(json.dumps(J, indent=1))
    for r in res:
        print(f"{r['result']:5s} {r['check']:34s} {r.get('value')}  {r.get('range', r.get('target', ''))}")
    print(f'PASS share {score:.0%}  sheet: {sheet}')


if __name__ == '__main__':
    main()
