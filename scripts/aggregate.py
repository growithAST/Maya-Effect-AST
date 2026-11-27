#!/usr/bin/env python3
"""Roll the per-video measurements of an analysis folder into master tables.

  aggregate.py ANALYSIS_DIR
Reads NN/{frames.csv, joins.csv, captions/captions.csv, captions/captions_summary.json,
stage/stage.json, art/art.json, audio_stats.json} for every NN and writes:
  master_summary.json, master_per_video.csv, pacing_stats.json, camera_stats.json,
  caption_stats.json, lighting_stats.json, art_stats.json, audio_core_stats.json,
  transitions_detected.csv (every candidate, all videos)
"""
import csv, json, sys
from pathlib import Path
import numpy as np
import cv2

A = Path(sys.argv[1])
vids = sorted(p.name for p in A.iterdir() if p.is_dir() and p.name.isdigit())


def med(v):
    v = [x for x in v if x is not None]
    return round(float(np.median(v)), 3) if v else None


def q(v, p):
    v = [x for x in v if x is not None]
    return round(float(np.percentile(v, p)), 3) if v else None


def red_curtain(video, t):
    cap = cv2.VideoCapture(video); fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    i = int(t * fps) if t >= 0 else n + int(t * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, min(n - 1, i))); ok, f = cap.read()
    if not ok:
        return False
    f = cv2.resize(f, (108, 192)).astype(int)
    side = np.concatenate([f[:, :14], f[:, -14:]], 1)
    red = (side[..., 2] > 45) & (side[..., 2] > 2.2 * side[..., 1]) & (side[..., 2] > 2.2 * side[..., 0])
    return bool(red.mean() > 0.5)


per, allj = [], []
cam_rows, cap_runs = [], []
for v in vids:
    d = A / v; src = str(A / '_src' / f'{v} - ref.mp4')
    R = list(csv.DictReader(open(d / 'frames.csv')))
    fps = 30.0; n = len(R); dur = n / fps
    J = list(csv.DictReader(open(d / 'joins.csv'))) if (d / 'joins.csv').exists() else []
    for j in J:
        allj.append(dict(video=v, **j))
    scene = [j for j in J if j['kind'] in ('hard', 'dissolve', 'fade')]
    times = sorted(float(j['t']) for j in scene)
    gaps = np.diff([0] + times + [dur]) if times else [dur]
    # camera: analysis width 180 -> 1080 px (x6); per frame -> per second (x fps)
    tx = np.array([float(r['tx']) for r in R]) * 6 * fps
    ty = np.array([float(r['ty']) for r in R]) * 6 * fps
    sc = (np.array([float(r['scale']) for r in R]) - 1) * 100 * fps
    rot = np.array([float(r['rot']) for r in R]) * fps
    inl = np.array([float(r['inl']) for r in R])
    ok = inl > 0.5
    pan = np.hypot(tx, ty)[ok]
    # per-second medians to remove jitter
    secs = int(dur)
    pan_s = [float(np.median(np.hypot(tx, ty)[int(s * fps):int((s + 1) * fps)])) for s in range(secs)]
    zoom_s = [float(np.median(np.abs(sc)[int(s * fps):int((s + 1) * fps)])) for s in range(secs)]
    still_share = float(np.mean([(p < 12 and z < 0.3) for p, z in zip(pan_s, zoom_s)])) if secs else None
    up_share = float(np.mean(ty[ok] < -15)) ; down_share = float(np.mean(ty[ok] > 15))
    black = np.array([float(r['black']) for r in R])
    slit_frames = int((black > 0.85).sum())
    # slit events: runs of mostly-black columns >= 6 frames
    slit_events, k = 0, 0
    while k < n:
        if black[k] > 0.85:
            s = k
            while k < n and black[k] > 0.85:
                k += 1
            if k - s >= 6:
                slit_events += 1
        k += 1
    cs = json.load(open(d / 'captions' / 'captions_summary.json')) if (d / 'captions' / 'captions_summary.json').exists() else {}
    C = list(csv.DictReader(open(d / 'captions' / 'captions.csv'))) if (d / 'captions' / 'captions.csv').exists() else []
    # caption cards: runs of found samples with same y band (+-12 px)
    run = None
    for r in C:
        if r['found'] == '1':
            y = int(r['cy'])
            if run and abs(run['y'] - y) <= 12:
                run['e'] = float(r['t'])
            else:
                if run:
                    cap_runs.append(dict(video=v, **run))
                run = dict(y=y, s=float(r['t']), e=float(r['t']))
        else:
            if run:
                cap_runs.append(dict(video=v, **run)); run = None
    if run:
        cap_runs.append(dict(video=v, **run))
    st = json.load(open(d / 'stage' / 'stage.json')) if (d / 'stage' / 'stage.json').exists() else {}
    art = json.load(open(d / 'art' / 'art.json')) if (d / 'art' / 'art.json').exists() else {}
    au = json.load(open(d / 'audio_stats.json')) if (d / 'audio_stats.json').exists() else {}
    diss = [int(j['frames']) for j in J if j['kind'] == 'dissolve']
    row = dict(video=v, duration=round(dur, 2),
               hard=sum(j['kind'] == 'hard' for j in J), dissolve=len(diss), fade=sum(j['kind'] == 'fade' for j in J),
               pull_v=sum(j['kind'] == 'pull_v' for j in J), pull_h=sum(j['kind'] == 'pull_h' for j in J),
               change_events_per_min=round(len(scene) / dur * 60, 2), sec_per_change_med=round(float(np.median(gaps)), 2),
               max_gap_s=round(float(np.max(gaps)), 2), dissolve_frames_med=med(diss),
               pan_px_s_med=round(float(np.median(pan_s)), 1) if pan_s else None,
               zoom_pct_s_med=round(float(np.median(zoom_s)), 2) if zoom_s else None,
               still_seconds_share=round(still_share, 3) if still_share is not None else None,
               tilt_up_share=round(up_share, 3), tilt_down_share=round(down_share, 3),
               slit_events=slit_events,
               curtain_open=red_curtain(src, 0.4), curtain_close=red_curtain(src, -2.0) or red_curtain(src, -0.2) or red_curtain(src, -5.0),
               cap_coverage=cs.get('coverage'), cap_cy_med=cs.get('cy_med'), cap_height_med=cs.get('cap_med'),
               cap_white=cs.get('col_white'), cap_cyan=cs.get('col_cyan'), cap_grey=cs.get('col_grey'),
               glow_x=(st.get('glow_centre_px') or [None, None])[0], glow_y=(st.get('glow_centre_px') or [None, None])[1],
               corner_to_centre=st.get('corner_to_centre'), floor_row_med=st.get('floor_row_med'),
               flicker_std=(st.get('flicker') or {}).get('luma_std_Lstar'),
               stroke_p25=(art.get('stroke_px') or {}).get('p25'), stroke_p90=(art.get('stroke_px') or {}).get('p90'),
               pin_r_med=art.get('pin_r_med'), pins_found=art.get('pins_found'),
               rim_0_8=(art.get('rim_med') or {}).get('0-8px'), rim_32_64=(art.get('rim_med') or {}).get('32-64px'),
               lufs=au.get('lufs_i'), lra=au.get('lra'), true_peak=au.get('true_peak_dbfs'), wpm=au.get('words_per_min'),
               voice_minus_bed_db=au.get('voice_minus_bed_db'), bed_centroid_hz=au.get('bed_centroid_hz_med'),
               gap_onsets_per_min=au.get('gap_onsets_per_min'), first_word_s=au.get('first_word_s'))
    per.append(row)

keys = list(per[0].keys())
with open(A / 'master_per_video.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, keys); w.writeheader(); [w.writerow(r) for r in per]
with open(A / 'transitions_detected.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, ['video', 'i', 't', 'kind', 'frames', 'score']); w.writeheader(); [w.writerow(r) for r in allj]
col = lambda k: [r[k] for r in per]
summ = {k: dict(med=med(col(k)), p10=q(col(k), 10), p90=q(col(k), 90), min=q(col(k), 0), max=q(col(k), 100))
        for k in keys if k != 'video' and all(isinstance(x, (int, float)) or x is None for x in col(k)) and not isinstance(per[0][k], bool)}
summ['curtain_open_videos'] = sum(col('curtain_open')); summ['curtain_close_videos'] = sum(col('curtain_close'))
summ['videos_with_slit'] = sum(1 for r in per if r['slit_events'] > 0)
summ['videos'] = len(per)
cd = [r['e'] - r['s'] + 0.5 for r in cap_runs]
ys = [r['y'] for r in cap_runs]
summ['caption_cards'] = dict(count=len(cap_runs), dur_med=med(cd), dur_p25=q(cd, 25), dur_p75=q(cd, 75),
                             y_p10=q(ys, 10), y_p25=q(ys, 25), y_med=med(ys), y_p75=q(ys, 75), y_p90=q(ys, 90),
                             y_hist_200px={f'{b}-{b + 200}': sum(1 for y in ys if b <= y < b + 200) for b in range(0, 1920, 200)})
json.dump(summ, open(A / 'master_summary.json', 'w'), indent=1)
json.dump({k: summ[k] for k in ('change_events_per_min', 'sec_per_change_med', 'max_gap_s', 'dissolve_frames_med', 'duration')}, open(A / 'pacing_stats.json', 'w'), indent=1)
json.dump({k: summ[k] for k in ('pan_px_s_med', 'zoom_pct_s_med', 'still_seconds_share', 'tilt_up_share', 'tilt_down_share')}, open(A / 'camera_stats.json', 'w'), indent=1)
json.dump(dict(cards=summ['caption_cards'], **{k: summ[k] for k in ('cap_coverage', 'cap_cy_med', 'cap_height_med')}), open(A / 'caption_stats.json', 'w'), indent=1)
json.dump({k: summ[k] for k in ('glow_x', 'glow_y', 'corner_to_centre', 'floor_row_med', 'flicker_std')}, open(A / 'lighting_stats.json', 'w'), indent=1)
json.dump({k: summ[k] for k in ('stroke_p25', 'stroke_p90', 'pin_r_med', 'rim_0_8', 'rim_32_64')}, open(A / 'art_stats.json', 'w'), indent=1)
json.dump({k: summ[k] for k in ('lufs', 'lra', 'true_peak', 'wpm', 'voice_minus_bed_db', 'bed_centroid_hz', 'gap_onsets_per_min', 'first_word_s')}, open(A / 'audio_core_stats.json', 'w'), indent=1)
print(json.dumps(summ, indent=1))
