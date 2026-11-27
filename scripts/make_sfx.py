#!/usr/bin/env python3
"""Synthesise the puppet-stage sound kit (free, local, numpy only, deterministic) at 48 kHz.

  make_sfx.py OUT_DIR [--bed-seconds 120] [--tonic 138.59]
Writes: clack.wav (wooden joint knock), rod_swish.wav, string_pluck.wav, chime.wav (temple bell),
bow_twang.wav, drum_swell.wav (low dhol swell + hit), fire_crackle.wav, curtain_swoosh.wav,
slit_whoosh.wav and bed_drone.wav (tanpura-style drone: Pa-Sa-Sa-low Sa cycle + low pad, high pace
pulse on a soft frame drum so the bed never stops moving).
All sounds are original synthesis (no samples), so they are free to publish.
"""
import argparse
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

SR = 48000
rng = np.random.default_rng(7)


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], btype='band', fs=SR, output='sos'), x)


def lp(x, f, order=2):
    return sosfilt(butter(order, f, btype='low', fs=SR, output='sos'), x)


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / max(d, 1e-4))


def norm(x, peak=0.9):
    m = np.max(np.abs(x)) + 1e-9
    return (x / m * peak).astype(np.float32)


def ks(freq, dur, damp=0.996, bright=0.5):
    n = int(SR * dur); p = int(SR / freq)
    buf = rng.uniform(-1, 1, p) * bright + rng.uniform(-1, 1, p) * (1 - bright) * 0.2
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % p]
        buf[i % p] = damp * 0.5 * (buf[i % p] + buf[(i + 1) % p])
    return out


def clack():
    n = int(SR * 0.18)
    x = bp(rng.normal(0, 1, n), 1200, 3800) * env(n, 0.001, 0.012)
    t = np.arange(n) / SR
    x += 0.8 * np.sin(2 * np.pi * 760 * t) * env(n, 0.0005, 0.035) + 0.4 * np.sin(2 * np.pi * 1310 * t) * env(n, 0.0005, 0.02)
    return norm(x, 0.8)


def swish(dur=0.35, lo=500, hi=4000):
    n = int(SR * dur); x = rng.normal(0, 1, n)
    k = np.linspace(0, 1, n); out = np.zeros(n); blk = 1024
    for i in range(0, n, blk):
        f = lo + (hi - lo) * np.sin(np.pi * k[i]) ** 2
        out[i:i + blk] = bp(x[i:i + blk], max(100, f * 0.6), min(SR / 2 - 100, f * 1.4))
    return norm(out * np.sin(np.pi * k) ** 1.5, 0.6)


def chime():
    n = int(SR * 3.0); t = np.arange(n) / SR; f0 = 932.0
    x = sum(a * np.sin(2 * np.pi * f0 * r * t) * np.exp(-t / d) for r, a, d in
            ((1, 1, 1.6), (2.76, 0.5, 0.9), (5.4, 0.25, 0.5), (8.9, 0.12, 0.3), (0.5, 0.3, 2.2)))
    return norm(x * env(n, 0.002, 10), 0.6)


def drum_swell():
    n = int(SR * 2.2); t = np.arange(n) / SR
    roll = lp(rng.normal(0, 1, n), 400) * np.clip(t / 1.6, 0, 1) ** 2 * (t < 1.6)
    hit_t = np.clip(t - 1.6, 0, None)
    hit = np.sin(2 * np.pi * (55 + 40 * np.exp(-hit_t * 20)) * hit_t) * np.exp(-hit_t / 0.45) * (t >= 1.6)
    return norm(0.5 * roll + hit, 0.9)


def fire():
    n = int(SR * 3.0); x = lp(rng.normal(0, 1, n), 900) * 0.15
    for _ in range(60):
        i = rng.integers(0, n - 2000); m = 600
        x[i:i + m] += bp(rng.normal(0, 1, m), 2000, 7000) * env(m, 0.0002, 0.004) * rng.uniform(0.3, 1)
    return norm(x, 0.5)


def bed(seconds, tonic):
    n = int(SR * seconds); t = np.arange(n) / SR; out = np.zeros(n)
    # tanpura cycle: Pa, Sa', Sa', Sa (low) every 0.9 s -> 3.6 s cycle
    notes = [tonic * 1.5, tonic * 2, tonic * 2, tonic]
    step = 0.9
    pl = {}
    for f in set(notes):
        pl[f] = ks(f, 3.2, damp=0.9985, bright=0.9)
    k = 0; s = 0.0
    while s < seconds:
        f = notes[k % 4]; i = int(s * SR); seg = pl[f][:max(0, min(len(pl[f]), n - i))]
        out[i:i + len(seg)] += seg * 0.5; k += 1; s += step
    # jawari buzz shimmer
    out = out + 0.25 * np.tanh(3 * bp(out, 1500, 5000))
    # low pad (Sa + Pa) slowly breathing
    pad = (np.sin(2 * np.pi * tonic / 2 * t) + 0.6 * np.sin(2 * np.pi * tonic * 0.75 * t)) * (0.6 + 0.4 * np.sin(2 * np.pi * t / 7.3))
    out += 0.35 * lp(pad, 300)
    # soft frame-drum pulse (keeps the pace high but low in level): 8th notes at 100 bpm
    beat = 60 / 100 / 2; m = int(SR * 0.25)
    thump = np.sin(2 * np.pi * (70 + 50 * np.exp(-np.arange(m) / SR * 30)) * np.arange(m) / SR) * env(m, 0.002, 0.08)
    tick = bp(rng.normal(0, 1, m), 2500, 6000) * env(m, 0.0005, 0.01)
    j = 0; s = 0.0
    while s < seconds - 0.3:
        i = int(s * SR); acc = 1.0 if j % 4 == 0 else 0.45
        out[i:i + m] += (thump * acc * 0.35 if j % 2 == 0 else tick * 0.08)
        j += 1; s += beat
    fade = np.minimum(1, np.minimum(t / 1.5, (seconds - t) / 2.0))
    return norm(out * fade, 0.7)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--bed-seconds', type=float, default=120)
    ap.add_argument('--tonic', type=float, default=138.59)
    a = ap.parse_args(); o = Path(a.out); o.mkdir(parents=True, exist_ok=True)
    kit = dict(clack=clack(), rod_swish=swish(0.35, 600, 3500), string_pluck=norm(ks(196, 1.2, 0.997) * env(int(SR * 1.2), 0.001, 0.5), 0.7),
               chime=chime(), bow_twang=norm(ks(98, 1.0, 0.995, 0.8) * env(int(SR * 1.0), 0.001, 0.35), 0.8),
               drum_swell=drum_swell(), fire_crackle=fire(), curtain_swoosh=swish(1.3, 200, 1800),
               slit_whoosh=norm(swish(1.0, 300, 6000) + 0.5 * lp(rng.normal(0, 1, SR), 120)[:SR] * np.linspace(0, 1, SR) ** 2, 0.7),
               bed_drone=bed(a.bed_seconds, a.tonic))
    for k, v in kit.items():
        wavfile.write(o / f'{k}.wav', SR, v)
    print('sfx kit ->', o, ', '.join(kit))


if __name__ == '__main__':
    main()
