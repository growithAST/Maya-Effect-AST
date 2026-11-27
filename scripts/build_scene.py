#!/usr/bin/env python3
"""plan.json (story beats written by Claude) + voice word times -> scene.json for the stage engine.

  build_scene.py PLAN.json --out COMP/scene.json

plan.json
{
  "voice": "assets/audio/voice.wav",          # path the composition will load (optional)
  "mix": "assets/audio/mix.wav",              # final mix (optional; wins over voice)
  "words_tsv": "/abs/path/words.tsv",         # whisper words of the voice-over (start  end  word)
  "aspect": "9:16",                           # "9:16" (1080x1920, default) or "16:9" (1920x1080)
  "layout": "9:16",                           # coordinates below are for this frame; a 9:16 layout is auto-mapped to 16:9
  "duration": 62.0,                           # optional, else last word + 1.2 s (+ outro)
  "outro": true,                              # red-curtain close at the end [M 14/19]
  "cards": [                                  # caption cards, in order (1 short phrase each, 2-5 words)
    {"text": "Two sons of one mother.", "keys": ["mother"], "w": [0, 5]},   # w = word-index range (end exclusive); keys = chime cue only
    {"text": "One became Vishnu's bed,", "from": 2.1, "to": 4.0, "y": 577},   # or explicit times
    {"text": "No voice yet? Leave w/from out"}                              # auto-timed silent preview
  ],
  "shots": [                                  # engine shots; "card": k starts the shot at card k
    {"card": 0, "sky": "amber", "in": "cut", "items": [...]},
    {"card": 3, "sky": "night", "in": "dissolve", "items": [...]}
  ]
}
Rules applied [M = measured, see STYLE_BIBLE.md]:
- card shows 0.05 s before its first word, holds all-white for >= 0.3 s, then a 0.12 s blank before the next [M]
- English words of a card are spread over the card's voice span by character length (VO is Hindi,
  captions are a translation [M]); if the caption words ARE the spoken words, exact times are used
- caption y: card "y" > shot "capY" > 320 (most common band 200-400 px [M])
- shot without "cam": slow push 2.3 %/s + 110 px/s rise or sink, alternating [M]
- shot without "in": dissolve 12 f on every 3rd join, cut otherwise [M hard 24 : dissolve 14]
"""
import argparse, json, re
from pathlib import Path


def load_words(p):
    W = []
    for ln in open(p, encoding='utf-8'):
        a = ln.rstrip('\n').split('\t')
        if len(a) >= 3:
            try:
                W.append((float(a[0]), float(a[1]), a[2]))
            except ValueError:
                pass
    return W


def norm(s):
    return re.sub(r'[^\w]', '', s.lower())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('plan'); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    P = json.loads(Path(a.plan).read_text(encoding='utf-8'))
    WIDE = str(P.get('aspect', '9:16')).replace(' ', '') == '16:9'
    FW, FH = (1920, 1080) if WIDE else (1080, 1920)
    CX, CY = FW // 2, FH // 2
    # one plan, both ratios: a plan laid out for 9:16 ("layout": "9:16") is mapped onto 16:9 when aspect is 16:9
    if WIDE and P.get('layout', '9:16') == '9:16':
        ky = 1080 / 1920
        for sh in P['shots']:
            for k in ('floorY', 'glowY', 'capY'):
                if k in sh:
                    sh[k] = round(sh[k] * ky)
            if 'glowX' in sh:
                sh['glowX'] = round(960 + (sh['glowX'] - 540) * 1.6)
            if 'cam' in sh:
                sh['cam'] = {k: [960 + (v[0] - 540) * 1.6, v[1] * ky, v[2]] for k, v in sh['cam'].items()}
            for it in sh.get('items', []):
                it['x'] = round(960 + (it.get('x', 540) - 540) * 1.6)
                it['y'] = round(it.get('y', 1500) * ky)
                it['scale'] = round(it.get('scale', 1) * ky * 1.08, 3)
                for kf in it.get('anim', []):
                    if 'x' in kf: kf['x'] = round(960 + (kf['x'] - 540) * 1.6)
                    if 'y' in kf: kf['y'] = round(kf['y'] * ky)
                    if 'scale' in kf: kf['scale'] = round(kf['scale'] * ky * 1.08, 3)
        for c in P['cards']:
            if c.get('y') is not None:
                c['y'] = round(c['y'] * ky)
    W = load_words(P['words_tsv']) if P.get('words_tsv') else []
    used = {i for c in P['cards'] if 'w' in c for i in range(*c['w'])}
    bad = [(i, w) for i, w in enumerate(W) if i in used and w[1] - w[0] > 3.0]
    if bad:
        raise SystemExit('whisper word(s) longer than 3 s (bad tail?): ' + ', '.join(f'#{i} {w[2]} {w[0]}-{w[1]}' for i, w in bad[:5]) +
                         '\n-> re-run whisper on that part, or give those cards explicit "from"/"to" and keep "w" off them')
    cards = P['cards']
    # 1. card time spans
    spans = []
    for c in cards:
        if 'w' in c and W:
            i0, i1 = c['w']; spans.append([W[i0][0], W[i1 - 1][1]])
        elif 'from' in c:
            spans.append([c['from'], c['to']])
        else:
            # no voice yet: time the card by its words (0.42 s/word + 0.35 s hold) right after the previous one
            st = spans[-1][1] + 0.15 if spans else 0.1
            spans.append([st, st + 0.42 * len(c['text'].split()) + 0.35])
    last_word = max(e for _, e in spans) if spans else 0
    outro_len = 3.0 if P.get('outro', True) else 0
    dur = float(P.get('duration') or round(last_word + 1.2 + outro_len, 2))
    words, caps = [], []
    for k, (c, (s, e)) in enumerate(zip(cards, spans)):
        toks = c['text'].split()
        idx0 = len(words)
        keys = {norm(x) for x in c.get('keys', [])}
        # exact times when the caption words are the spoken words
        spoken = [W[i] for i in range(*c['w'])] if ('w' in c and W) else []
        if spoken and [norm(x[2]) for x in spoken] == [norm(t) for t in toks]:
            for (ws, we, _), t in zip(spoken, toks):
                words.append(dict(w=t, s=round(ws, 3), e=round(we, 3), key=norm(t) in keys))
        else:
            hold = min(0.4, max(0.2, (e - s) * 0.2))
            span_e = max(s + 0.25 * len(toks), e - hold * 0.3)
            L = [max(2, len(norm(t))) + 1 for t in toks]; tot = sum(L); acc = s
            for t, l in zip(toks, L):
                d = (span_e - s) * l / tot
                words.append(dict(w=t, s=round(acc, 3), e=round(acc + d, 3), key=norm(t) in keys)); acc += d
        nxt = spans[k + 1][0] if k + 1 < len(spans) else dur - outro_len
        show_s = max(0, s - 0.05)
        show_e = min(max(e + 0.3, words[-1]['e'] + 0.3), nxt - 0.12) if k + 1 < len(spans) else min(dur, e + 0.8)
        caps.append(dict(s=round(show_s, 3), e=round(max(show_e, show_s + 0.4), 3), words=list(range(idx0, len(words))),
                         y=c.get('y')))
    # 2. shots
    shots = []
    for j, sh in enumerate(P['shots']):
        sh = dict(sh)
        if 'card' in sh:
            sh['s'] = 0.0 if j == 0 else round(caps[sh.pop('card')]['s'], 3)
        shots.append(sh)
    shots[0]['s'] = 0.0
    for j, sh in enumerate(shots):
        sh['e'] = shots[j + 1]['s'] if j + 1 < len(shots) else dur
        if 'cam' not in sh:
            d = sh['e'] - sh['s']; up = (j % 2 == 0)
            v = (55 if up else -55) * (FH / 1920)
            sh['cam'] = {'from': [CX, CY + v * d, 1.0], 'to': [CX, CY - v * d, round(1.0 + 0.023 * d, 3)]}
        if 'in' not in sh:
            sh['in'] = 'dissolve' if j % 3 == 2 else 'cut'
        if sh['in'] == 'dissolve' and 'inDur' not in sh:
            sh['inDur'] = 0.4
        if sh['in'] == 'slit' and 'inDur' not in sh:
            sh['inDur'] = 1.1
    # caption y default from shot capY
    for cp in caps:
        if cp['y'] is None:
            sh = next((x for x in shots if x['s'] <= cp['s'] < x['e']), shots[-1])
            cp['y'] = sh.get('capY', 150 if WIDE else 320)
    S = dict(width=FW, height=FH, aspect='16:9' if WIDE else '9:16', duration=dur, words=words, captions=caps, shots=shots)
    for k in ('voice', 'mix', 'style'):
        if P.get(k):
            S[k] = P[k]
    if P.get('outro', True):
        S['curtainOut'] = dict(s=round(dur - outro_len, 3), d=1.4)
    if P.get('intro_curtain'):
        S['curtainIn'] = dict(s=0, d=1.2)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(S, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'scene: {FW}x{FH}, {dur} s, {len(shots)} shots, {len(caps)} caption cards, {len(words)} caption words -> {a.out}')


if __name__ == '__main__':
    main()
