#!/usr/bin/env python3
"""Mix voice + drone bed + SFX for a puppet-stage reel and master it.

  mix_audio.py SCENE.json VOICE.wav SFX_DIR OUT.wav [--lufs -14] [--events extra_events.json]
- bed (SFX_DIR/bed_drone.wav, looped) is set 26 dB under speech RMS so the measured voice-minus-pause level lands near the refs' 20.7 dB [M],
  ducked a further 4 dB while the voice talks, never silent (always-music rule)
- automatic SFX from scene.json: clack on every cut, rod_swish on dissolves, slit_whoosh on slit,
  curtain_swoosh at the outro, string_pluck when a puppet enters ("enter": rise/drop),
  chime on caption words marked as keys in the plan, at most 1 per 6 s [M: ~7 hits/min in voice gaps]
- extra events: [{"t": 12.3, "sfx": "bow_twang", "gain_db": -6}, ...]
- master: ffmpeg loudnorm two-pass to --lufs (default -14 LUFS, true peak -1.0 dBTP;
  the references measure -13.2 LUFS / -0.3 dBTP)
"""
import argparse, json, subprocess, tempfile, re
from pathlib import Path
import numpy as np
from scipy.io import wavfile

SR = 48000


def read(p):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(p), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def db2(x):
    return 10 ** (x / 20)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('scene'); ap.add_argument('voice'); ap.add_argument('sfx'); ap.add_argument('out')
    ap.add_argument('--lufs', type=float, default=-14.0); ap.add_argument('--events'); ap.add_argument('--bed-db', type=float, default=-26.0)
    a = ap.parse_args()
    S = json.loads(Path(a.scene).read_text()); dur = float(S['duration']); n = int(dur * SR)
    v = read(a.voice)[:n]; v = np.pad(v, (0, n - len(v)))
    sfx = {p.stem: read(p) for p in Path(a.sfx).glob('*.wav')}
    # voice activity (50 ms RMS) for ducking
    hop = SR // 20; fr = len(v) // hop
    rms = np.array([np.sqrt(np.mean(v[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(fr)])
    vdb = 20 * np.log10(rms + 1e-9); vmed = np.median(vdb[vdb > np.percentile(vdb, 40)])
    talk = np.repeat((vdb > vmed - 12).astype(float), hop)[:n]; talk = np.pad(talk, (0, n - len(talk)))
    k = np.ones(SR // 5) / (SR // 5); talk = np.convolve(talk, k, mode='same')
    # bed level: bed RMS set bed_db under the voice speech RMS
    bed = sfx['bed_drone']; bed = np.tile(bed, int(np.ceil(n / len(bed))))[:n]
    v_rms = 10 ** (vmed / 20); b_rms = np.sqrt(np.mean(bed ** 2)) + 1e-9
    bed = bed * (v_rms * db2(a.bed_db) / b_rms) * db2(-4 * talk)
    # fade bed under the curtain close, out at the very end
    t = np.arange(n) / SR; bed *= np.clip((dur - t) / 1.5, 0, 1)
    mix = v + bed
    ev = []
    shots = S.get('shots', [])
    for j, sh in enumerate(shots[1:], 1):
        kind = sh.get('in', 'cut')
        ev.append(dict(t=sh['s'], sfx={'cut': 'clack', 'dissolve': 'rod_swish', 'slit': 'slit_whoosh', 'fade': 'rod_swish'}.get(kind, 'clack'), gain_db=-16 if kind == 'cut' else -14))
        for it in sh.get('items', []):
            if it.get('enter') in ('rise', 'drop') and it.get('in') is not None:
                ev.append(dict(t=it['in'], sfx='string_pluck', gain_db=-18))
    for it in (shots[0].get('items', []) if shots else []):
        if it.get('enter') in ('rise', 'drop') and it.get('in') is not None:
            ev.append(dict(t=it['in'], sfx='string_pluck', gain_db=-18))
    last = -99
    for w in S.get('words', []):
        if w.get('key') and w['s'] - last > 6:
            ev.append(dict(t=w['s'], sfx='chime', gain_db=-22)); last = w['s']
    if S.get('curtainOut'):
        ev.append(dict(t=S['curtainOut']['s'], sfx='curtain_swoosh', gain_db=-12))
        ev.append(dict(t=S['curtainOut']['s'] + 1.2, sfx='drum_swell', gain_db=-14))
    if a.events:
        ev += json.loads(Path(a.events).read_text())
    for e in ev:
        x = sfx.get(e['sfx'])
        if x is None:
            continue
        i = int(e['t'] * SR)
        if i >= n:
            continue
        seg = x[:n - i] * v_rms * 6 * db2(e.get('gain_db', -16))
        mix[i:i + len(seg)] += seg
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / 'raw.wav'
        wavfile.write(raw, SR, (mix / max(1, np.max(np.abs(mix)) / 0.98)).astype(np.float32))
        m = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(raw), '-af', f'loudnorm=I={a.lufs}:TP=-1.0:LRA=7:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
        js = json.loads(m[m.rindex('{'):m.rindex('}') + 1])
        af = (f"loudnorm=I={a.lufs}:TP=-1.0:LRA=7:measured_I={js['input_i']}:measured_TP={js['input_tp']}:"
              f"measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true")
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(raw), '-af', af, '-ar', str(SR), '-ac', '2', a.out], check=True)
    chk = subprocess.run(['ffmpeg', '-nostats', '-i', a.out, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    tail = chk[chk.rfind('Summary:'):]
    li = re.search(r'I:\s+(-?[\d.]+)', tail).group(1); pk = re.search(r'Peak:\s+(-?[\d.]+)', tail).group(1)
    print(f"mix -> {a.out}  events {len(ev)}  I {li} LUFS  peak {pk} dBFS")


if __name__ == '__main__':
    main()
