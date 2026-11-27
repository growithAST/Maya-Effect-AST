#!/usr/bin/env python3
"""One command for every step (macOS / Windows / Linux). Run it with any Python 3.9+:

  python scripts/mreel.py setup [--install]          check tools (and install the Python part)
  python scripts/mreel.py init PROJECT [--aspect 9:16|16:9]
  python scripts/mreel.py transcribe PROJECT VOICE_FILE [--lang hi|en|auto]
  python scripts/mreel.py build PROJECT              plan.json -> scene -> composition (+ sound if the voice exists)
  python scripts/mreel.py storyboard PROJECT         real frames, one per shot -> PROJECT/work/storyboard.png
  python scripts/mreel.py approve PROJECT            ONLY after the user said OK to the storyboard
  python scripts/mreel.py preview PROJECT            live preview in the browser (no render)
  python scripts/mreel.py render PROJECT             final MP4 (refuses unless the current storyboard is approved)
  python scripts/mreel.py score PROJECT [VIDEO]      quality gate vs the measured reference ranges

PROJECT layout: plan.json (you write it), work/ (transcript, storyboard, sfx), comp/ (HyperFrames composition),
PROJECT/<name>_<aspect>.mp4 (render).
"""
import hashlib, json, os, shutil, subprocess, sys
from pathlib import Path

SK = Path(__file__).resolve().parent.parent
SC = SK / 'scripts'
ENVF = Path.home() / '.maya-reels' / 'env.json'


def env():
    if not ENVF.exists():
        sys.exit('Run setup first:  python scripts/mreel.py setup --install')
    return json.loads(ENVF.read_text())


def py():
    e = env(); p = e.get('python')
    return p if p and Path(p).exists() else sys.executable


def sub_env():
    e = env(); E = dict(os.environ)
    if e.get('node'):
        E['PATH'] = str(Path(e['node']).parent) + os.pathsep + E.get('PATH', '')
    return E


def run(args, cwd=None):
    print('>', ' '.join(str(x) for x in args))
    r = subprocess.run([str(x) for x in args], cwd=cwd, env=sub_env())
    if r.returncode:
        sys.exit(f'step failed ({r.returncode})')


def npx():
    e = env(); return e.get('npx') or shutil.which('npx.cmd' if os.name == 'nt' else 'npx')


def scene_hash(P):
    return hashlib.sha1((P / 'comp' / 'scene.json').read_bytes()).hexdigest()[:16]


PLAN_SKELETON = {
    "aspect": "9:16", "outro": True,
    "voice": "assets/audio/voice.wav", "words_tsv": "work/words.tsv",
    "cards": [{"text": "Why is Shiva's throat blue?", "w": [0, 6]}],
    "shots": [{"card": 0, "sky": "night", "items": [{"type": "moon", "x": 800, "y": 300, "hang": True, "z": 1}]}]
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
        print(__doc__); return
    cmd, rest = sys.argv[1], sys.argv[2:]
    if cmd == 'setup':
        r = subprocess.run([sys.executable, str(SC / 'setup.py'), *rest]); sys.exit(r.returncode)
    P = Path(rest[0]).resolve()
    if cmd == 'init':
        aspect = rest[rest.index('--aspect') + 1] if '--aspect' in rest else '9:16'
        for d in ('work', 'comp'):
            (P / d).mkdir(parents=True, exist_ok=True)
        if not (P / 'plan.json').exists():
            sk = dict(PLAN_SKELETON, aspect=aspect)
            (P / 'plan.json').write_text(json.dumps(sk, indent=1), encoding='utf-8')
        print(f'project ready: {P}\n  next: put the voice-over in, then  mreel.py transcribe "{P}" VOICE_FILE   (or write plan.json without voice)')
    elif cmd == 'transcribe':
        voice = Path(rest[1]).resolve(); lang = rest[rest.index('--lang') + 1] if '--lang' in rest else 'hi'
        (P / 'comp' / 'assets' / 'audio').mkdir(parents=True, exist_ok=True)
        run(['ffmpeg', '-v', 'error', '-y', '-i', voice, '-ac', '1', '-ar', '48000', P / 'comp' / 'assets' / 'audio' / 'voice.wav'])
        run([py(), SC / 'transcribe.py', voice, P / 'work', '--lang', lang])
        print(f'next: read {P / "work" / "lines.txt"} and words_index.txt, write plan.json cards ("w": [i0, i1)) + shots, then  mreel.py build')
    elif cmd == 'build':
        plan = json.loads((P / 'plan.json').read_text(encoding='utf-8'))
        voice = P / 'comp' / 'assets' / 'audio' / 'voice.wav'
        has_voice = voice.exists() and (P / 'work' / 'words.tsv').exists()
        if not has_voice:   # silent animation check: no audio tags, cards auto-timed if they have no "w"/"from"
            for k in ('voice', 'mix', 'words_tsv'):
                plan.pop(k, None)
            for c in plan.get('cards', []):
                c.pop('w', None)
        else:
            plan['mix'] = 'assets/audio/mix.wav'
        tmp = P / 'work' / '_plan_resolved.json'; tmp.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding='utf-8')
        run([py(), SC / 'build_scene.py', tmp, '--out', P / 'comp' / 'scene.json'], cwd=P)
        S = json.loads((P / 'comp' / 'scene.json').read_text(encoding='utf-8'))
        if has_voice:
            run([py(), SC / 'make_sfx.py', P / 'work' / 'sfx', '--bed-seconds', str(int(S['duration']) + 5)])
            run([py(), SC / 'mix_audio.py', P / 'comp' / 'scene.json', voice, P / 'work' / 'sfx', P / 'comp' / 'assets' / 'audio' / 'mix.wav'])
        run([py(), SC / 'new_reel.py', P / 'comp'])
        run([npx(), 'hyperframes', 'check', P / 'comp'])
        print('next: mreel.py storyboard  (then show it to the user and wait for OK)' + ('' if has_voice else '   [silent build: no voice yet]'))
    elif cmd == 'storyboard':
        run([py(), SC / 'storyboard.py', P / 'comp', P / 'work' / 'storyboard', '--npx', npx()])
        (P / 'work' / 'storyboard' / 'scene_hash.txt').write_text(scene_hash(P))
        print(f'SHOW the user {P / "work" / "storyboard" / "storyboard.png"} + storyboard.md and WAIT for their OK. Then: mreel.py approve')
    elif cmd == 'approve':
        sb = P / 'work' / 'storyboard' / 'scene_hash.txt'
        if not sb.exists() or sb.read_text().strip() != scene_hash(P):
            sys.exit('The storyboard is missing or older than the scene: run  mreel.py storyboard  and show it first.')
        (P / 'work' / 'STORYBOARD_APPROVED').write_text(scene_hash(P)); print('storyboard approved for the current scene. Now: mreel.py render')
    elif cmd == 'preview':
        run([npx(), 'hyperframes', 'preview', P / 'comp', '--background'])
    elif cmd == 'render':
        ok = P / 'work' / 'STORYBOARD_APPROVED'
        if not ok.exists() or ok.read_text().strip() != scene_hash(P):
            sys.exit('NO RENDER: the storyboard of the current scene is not approved. Run storyboard, get the user\'s OK, then approve.')
        S = json.loads((P / 'comp' / 'scene.json').read_text(encoding='utf-8'))
        out = P / f"{P.name}_{S.get('aspect', '9:16').replace(':', 'x')}.mp4"
        run([npx(), 'hyperframes', 'render', P / 'comp', '-o', out, '--quality', 'delivery'])
        print(f'render -> {out}\nnext: mreel.py score "{P}" "{out}"')
    elif cmd == 'score':
        src = rest[1] if len(rest) > 1 else P / 'work' / 'storyboard' / 'frames'
        run([py(), SC / 'score_render.py', src, '--out', P / 'work' / 'score'])
    else:
        print(__doc__); sys.exit(f'unknown command {cmd}')


if __name__ == '__main__':
    main()
