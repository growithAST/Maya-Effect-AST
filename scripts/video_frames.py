#!/usr/bin/env python3
"""Motion summary of one video for the scorer: analyze.py (camera) + joins.py (scene changes).
  video_frames.py VIDEO OUT_DIR  -> OUT_DIR/summary.json {change_events_per_min, max_gap_s, still_share, dissolve_frames_med}"""
import sys, subprocess, csv, json
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent
v, o = sys.argv[1], Path(sys.argv[2]); o.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, str(H / 'analyze.py'), v, '--out', str(o), '--jobs', '1'], check=True, capture_output=True)
d = next(p for p in o.iterdir() if p.is_dir() and (p / 'frames.csv').exists())
subprocess.run([sys.executable, str(H / 'joins.py'), v, '--frames', str(d / 'frames.csv'), '--out', str(d / 'joins.csv')], check=True, capture_output=True)
R = list(csv.DictReader(open(d / 'frames.csv'))); fps = 30.0; dur = len(R) / fps
J = [j for j in csv.DictReader(open(d / 'joins.csv')) if j['kind'] in ('hard', 'dissolve', 'fade')]
t = sorted(float(j['t']) for j in J); gaps = np.diff([0] + t + [dur])
tx = np.array([float(r['tx']) for r in R]) * 6 * fps; ty = np.array([float(r['ty']) for r in R]) * 6 * fps
sc = np.abs(np.array([float(r['scale']) for r in R]) - 1) * 100 * fps
secs = max(1, int(dur))
still = np.mean([(np.median(np.hypot(tx, ty)[int(s*fps):int((s+1)*fps)]) < 12 and np.median(sc[int(s*fps):int((s+1)*fps)]) < 0.3) for s in range(secs)])
dis = [int(j['frames']) for j in J if j['kind'] == 'dissolve']
json.dump(dict(duration=dur, change_events_per_min=round(len(J) / dur * 60, 2), max_gap_s=round(float(gaps.max()), 2),
               still_share=round(float(still), 3), dissolve_frames_med=float(np.median(dis)) if dis else None), open(o / 'summary.json', 'w'), indent=1)
print(open(o / 'summary.json').read())
