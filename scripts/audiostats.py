#!/usr/bin/env python3
"""Voice / bed / SFX measurements without stem separation (free, local).

  audiostats.py VIDEO WORDS.tsv --joins JOINS.csv --out DIR/audio_stats.json
WORDS.tsv: start<TAB>end<TAB>word (compact.py output).
Measures: integrated LUFS / LRA / true peak (ffmpeg ebur128), speech rate, pause lengths,
voice level vs bed level (RMS inside words vs inside gaps >= 0.35 s), bed spectral centroid and
low-band share, transient onsets inside gaps (likely SFX hits) and how many land within 0.25 s of a
scene join. SFX identity cannot be heard here: onsets are labelled by band only (inferred).
"""
import argparse, json, re, subprocess, csv
import numpy as np

SR = 22050


def ebur(video):
    p = subprocess.run(['ffmpeg', '-nostats', '-i', video, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    tail = p[p.rfind('Summary:'):]
    g = lambda k: float(re.search(k + r':\s+(-?[\d.]+)', tail).group(1))
    return dict(lufs_i=g('I'), lra=g('LRA'), true_peak_dbfs=g('Peak'))


def pcm(video):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', video, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('words')
    ap.add_argument('--joins'); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    W = []
    for ln in open(a.words):
        p = ln.rstrip('\n').split('\t')
        if len(p) >= 3:
            try:
                W.append((float(p[0]), float(p[1]), p[2]))
            except ValueError:
                pass
    x = pcm(a.video); dur = len(x) / SR
    hop = int(0.05 * SR); nfr = len(x) // hop
    rms = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(nfr)])
    db = 20 * np.log10(rms + 1e-9)
    t = np.arange(nfr) * 0.05
    speech = np.zeros(nfr, bool)
    for s, e, _ in W:
        speech[(t >= s - 0.05) & (t <= e + 0.05)] = True
    # pauses from energy (whisper word times glue words together): frames >= 10 dB under the
    # speech median for >= 0.3 s
    vmed = float(np.median(db[speech])) if speech.any() else float(np.percentile(db, 70))
    quiet = db < vmed - 10
    gaps, s0 = [], None
    for i, q in enumerate(quiet):
        if q and s0 is None:
            s0 = i
        if (not q or i == nfr - 1) and s0 is not None:
            if (i - s0) * 0.05 >= 0.3:
                gaps.append((s0 * 0.05, i * 0.05))
            s0 = None
    gapm = np.zeros(nfr, bool)
    for s, e in gaps:
        gapm[(t >= s) & (t <= e)] = True
    # spectra
    n_fft = 2048
    def spec(seg):
        if len(seg) < n_fft:
            return None
        frames = np.lib.stride_tricks.sliding_window_view(seg, n_fft)[::512] * np.hanning(n_fft)
        return np.abs(np.fft.rfft(frames, axis=1))
    fr = np.fft.rfftfreq(n_fft, 1 / SR)
    cents, lows = [], []
    onsets = []
    for s, e in gaps:
        seg = x[int(s * SR):int(e * SR)]
        S = spec(seg)
        if S is None:
            continue
        P = S.mean(0)
        cents.append(float((P * fr).sum() / (P.sum() + 1e-9)))
        lows.append(float(P[fr < 250].sum() / (P.sum() + 1e-9)))
        flux = np.maximum(0, np.diff(np.log1p(S), axis=0)).sum(1)
        if len(flux) > 4:
            th = np.median(flux) + 4 * (np.median(np.abs(flux - np.median(flux))) + 1e-6)
            for k in np.where((flux[1:-1] > th) & (flux[1:-1] >= flux[:-2]) & (flux[1:-1] >= flux[2:]))[0] + 1:
                tk = s + (k * 512) / SR
                band = S[k + 1]
                c = float((band * fr).sum() / (band.sum() + 1e-9))
                onsets.append(dict(t=round(tk, 2), centroid_hz=int(c), kind='low_boom' if c < 400 else ('mid_knock' if c < 2500 else 'bright_chime_swish')))
    joins = []
    if a.joins:
        joins = [float(r['t']) for r in csv.DictReader(open(a.joins)) if r['kind'] in ('hard', 'dissolve', 'fade')]
    near = sum(1 for o in onsets if any(abs(o['t'] - j) < 0.25 for j in joins))
    words_n = len(W)
    spoken = sum(e - s for s, e, _ in W)
    res = dict(duration=round(dur, 2), **ebur(a.video),
               words=words_n, words_per_min=round(words_n / dur * 60, 1) if dur else None,
               first_word_s=round(W[0][0], 2) if W else None, last_word_end_s=round(W[-1][1], 2) if W else None,
               pauses_ge_0_3=len(gaps), pause_med_s=round(float(np.median([e - s for s, e in gaps])), 2) if gaps else None,
               voice_db_med=round(float(np.median(db[speech])), 1) if speech.any() else None,
               bed_db_med=round(float(np.median(db[gapm])), 1) if gapm.any() else None,
               bed_centroid_hz_med=int(np.median(cents)) if cents else None,
               bed_low250_share_med=round(float(np.median(lows)), 3) if lows else None,
               gap_onsets=len(onsets), gap_onsets_per_min=round(len(onsets) / dur * 60, 1),
               onsets_near_join=near, joins=len(joins),
               onset_kinds={k: sum(1 for o in onsets if o['kind'] == k) for k in ('low_boom', 'mid_knock', 'bright_chime_swish')},
               onsets=onsets[:200])
    if res['voice_db_med'] is not None and res['bed_db_med'] is not None:
        res['voice_minus_bed_db'] = round(res['voice_db_med'] - res['bed_db_med'], 1)
    json.dump(res, open(a.out, 'w'), indent=1)
    print(a.video, json.dumps({k: v for k, v in res.items() if k != 'onsets'}))


if __name__ == '__main__':
    main()
