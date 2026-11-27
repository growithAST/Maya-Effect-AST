#!/usr/bin/env python3
"""Setup check (and optional install) for maya-effects-reels. Works on macOS, Windows and Linux.

  python scripts/setup.py            # check only: prints a READY / MISSING table, writes ~/.maya-reels/env.json
  python scripts/setup.py --install  # also creates the Python venv and installs the Python packages
                                     # (Node.js / ffmpeg are system installs: the table prints the command)

What the skill needs (all free, local):
  Python 3.9+ venv  numpy, scipy, opencv-python-headless, pillow (~150 MB) + faster-whisper if no whisper.cpp (~1.6 GB with model)
  Node.js 22+       for `npx hyperframes` (preview, snapshot, render)
  ffmpeg / ffprobe  audio + video
  whisper           whisper.cpp `whisper-cli` + a ggml model if present, else faster-whisper (pip)
"""
import json, os, platform, shutil, subprocess, sys, venv
from pathlib import Path

HOME = Path.home() / '.maya-reels'
VENV = HOME / 'venv'
WIN = platform.system() == 'Windows'
PKGS = ['numpy', 'scipy', 'opencv-python-headless', 'pillow']   # + faster-whisper when whisper.cpp is absent


def vpy():
    return VENV / ('Scripts/python.exe' if WIN else 'bin/python')


def run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, shell=False)
        return (r.stdout + r.stderr).strip()
    except Exception as e:
        return ''


def which_node():
    cands = [shutil.which('node')]
    if not WIN:
        cands += ['/opt/homebrew/opt/node@22/bin/node', '/usr/local/opt/node@22/bin/node']
    for c in cands:
        if c and Path(c).exists():
            v = run([c, '--version']).lstrip('v')
            try:
                if int(v.split('.')[0]) >= 22:
                    return c, v
            except ValueError:
                pass
    return None, run(['node', '--version']) if shutil.which('node') else None


def find_whisper_model():
    for d in [os.environ.get('WHISPER_MODEL', ''), str(Path.home() / '.whisper-models')]:
        p = Path(d)
        if p.is_file():
            return str(p)
        if p.is_dir():
            ms = sorted(p.glob('ggml-*.bin'), key=lambda x: ('turbo' not in x.name, 'large' not in x.name))
            if ms:
                return str(ms[0])
    return None


def main():
    install = '--install' in sys.argv
    HOME.mkdir(parents=True, exist_ok=True)
    rows = []
    # python venv
    if install and not vpy().exists():
        print('creating venv', VENV); venv.create(VENV, with_pip=True)
    if install and vpy().exists():
        print('installing python packages (one time, a few minutes)…')
        subprocess.run([str(vpy()), '-m', 'pip', 'install', '-q', '--upgrade', 'pip'])
        need_fw = not (shutil.which('whisper-cli') and find_whisper_model())
        subprocess.run([str(vpy()), '-m', 'pip', 'install', '-q', *PKGS, *(['faster-whisper'] if need_fw else [])])
    py_ok = vpy().exists() and run([str(vpy()), '-c', 'import numpy, scipy, cv2, PIL; print("ok")']).endswith('ok')
    fw_ok = vpy().exists() and run([str(vpy()), '-c', 'import faster_whisper; print("ok")']).endswith('ok')
    rows.append(('Python venv + packages', py_ok, str(vpy()) if py_ok else 'run: python scripts/setup.py --install'))
    node, nv = which_node()
    rows.append(('Node.js 22+', bool(node), f'{node} v{nv}' if node else
                 ('winget install OpenJS.NodeJS' if WIN else 'brew install node@22') + (f'  (found {nv}, too old)' if nv else '')))
    ff = shutil.which('ffmpeg'); fp = shutil.which('ffprobe')
    rows.append(('ffmpeg + ffprobe', bool(ff and fp), ff or ('winget install Gyan.FFmpeg' if WIN else 'brew install ffmpeg')))
    wc = shutil.which('whisper-cli'); wm = find_whisper_model()
    whisper = 'whisper.cpp' if (wc and wm) else ('faster-whisper' if fw_ok else None)
    rows.append(('Transcription', bool(whisper), whisper and (f'{wc} + {wm}' if whisper == 'whisper.cpp' else 'faster-whisper (downloads the model on first use, ~1.6 GB)')
                 or 'run: python scripts/setup.py --install  (installs faster-whisper)'))
    npx = shutil.which('npx.cmd' if WIN else 'npx') or (str(Path(node).parent / 'npx') if node else None)
    env = dict(python=str(vpy()), node=node, npx=npx, ffmpeg=ff, whisper=whisper, whisper_cli=wc, whisper_model=wm,
               os=platform.system(), skill=str(Path(__file__).resolve().parent.parent))
    (HOME / 'env.json').write_text(json.dumps(env, indent=1))
    w = max(len(r[0]) for r in rows)
    for name, ok, note in rows:
        print(f"{'READY  ' if ok else 'MISSING'}  {name:<{w}}  {note}")
    ready = all(r[1] for r in rows)
    print('\nALL READY' if ready else '\nSomething is missing: install it (commands above), then run this check again.')
    print(f'settings -> {HOME / "env.json"}')
    sys.exit(0 if ready else 1)


if __name__ == '__main__':
    main()
