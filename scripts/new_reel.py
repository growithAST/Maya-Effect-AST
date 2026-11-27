#!/usr/bin/env python3
"""Create or refresh a puppet-stage HyperFrames composition from scene.json.

  new_reel.py COMP_DIR [--scene scene.json]
- First run: copies templates/starter into COMP_DIR (fonts, gsap, engine).
- Every run: copies the current engine, writes assets/scene.js from the scene JSON
  (default COMP_DIR/scene.json), sets the duration and the <audio> tags (voice, mix).
The folder never gets a render.js / *.mjs (VideoHub render button needs the plain HyperFrames path).
"""
import argparse, json, re, shutil
from pathlib import Path

SK = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('comp'); ap.add_argument('--scene')
    a = ap.parse_args()
    comp = Path(a.comp); comp.mkdir(parents=True, exist_ok=True)
    if not (comp / 'index.html').exists():
        shutil.copytree(SK / 'templates' / 'starter', comp, dirs_exist_ok=True)
    (comp / '.maya').mkdir(exist_ok=True)
    (comp / '.maya' / 'index.template.html').write_text((SK / 'templates' / 'starter' / 'index.html').read_text(encoding='utf-8'), encoding='utf-8')
    hf = comp / '.hyperframes'; hf.mkdir(exist_ok=True)
    (hf / 'credit-limit.json').write_text('{"credits": 0}\n')   # never spend cloud credits
    shutil.copy(SK / 'scripts' / 'stage_engine.js', comp / 'assets' / 'stage_engine.js')
    scene_path = Path(a.scene) if a.scene else comp / 'scene.json'
    S = json.loads(scene_path.read_text(encoding='utf-8'))
    dur = round(float(S['duration']), 3)
    (comp / 'assets' / 'scene.js').write_text('window.SCENE = ' + json.dumps(S, ensure_ascii=False) + ';\n', encoding='utf-8')
    W, H = int(S.get('width', 1080)), int(S.get('height', 1920))
    html = (comp / '.maya' / 'index.template.html').read_text().replace('__DUR__', str(dur)).replace('__W__', str(W)).replace('__H__', str(H))
    tags = []
    if S.get('mix'):
        tags.append(f'<audio id="mix" class="clip" src="{S["mix"]}" data-start="0" data-duration="{dur}" data-track-index="2"></audio>')
    elif S.get('voice'):
        tags.append(f'<audio id="voice" class="clip" src="{S["voice"]}" data-start="0" data-duration="{dur}" data-track-index="2"></audio>')
    html = html.replace('<!--AUDIO-->', '\n  '.join(tags))
    (comp / 'index.html').write_text(html, encoding='utf-8')
    for bad in list(comp.glob('render.js')) + list(comp.glob('*.mjs')):
        bad.unlink()
    print(f'composition ready: {comp}  ({W}x{H}, {dur} s, {len(S.get("shots", []))} shots, {len(S.get("captions", []))} captions)')


if __name__ == '__main__':
    main()
