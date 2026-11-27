#!/usr/bin/env python3
"""Storyboard with real frames: one rendered still per shot + its time, join and caption cards.

  storyboard.py COMP_DIR OUT_DIR [--npx PATH]
Takes the frames with `npx hyperframes snapshot` (no render), then writes
  OUT_DIR/storyboard.png   panels: shot no., time, join type, the caption cards it carries
  OUT_DIR/storyboard.md    the same as a table (show it to the user with the image)
The user must OK the storyboard before any render (mreel.py render checks it).
"""
import argparse, json, os, shutil, subprocess, sys, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def font(sz):
    try:
        return ImageFont.load_default(size=sz)
    except TypeError:
        return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('comp'); ap.add_argument('out'); ap.add_argument('--npx')
    a = ap.parse_args()
    comp, out = Path(a.comp).resolve(), Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    S = json.loads((comp / 'scene.json').read_text(encoding='utf-8'))
    shots, caps, words = S['shots'], S.get('captions', []), S.get('words', [])
    times = []
    for sh in shots:
        d = sh['e'] - sh['s']
        times.append(round(sh['s'] + min(max(0.6, d * 0.55), max(0.05, d - 0.1)), 2))
    npx = a.npx or shutil.which('npx.cmd' if os.name == 'nt' else 'npx')
    fr = out / 'frames'
    if fr.exists():
        shutil.rmtree(fr)
    r = subprocess.run([npx, 'hyperframes', 'snapshot', str(comp), '--at', ','.join(map(str, times)), '--no-end', '-o', str(fr)],
                       capture_output=True, text=True)
    pngs = sorted(fr.glob('frame-*.png'))
    if len(pngs) < len(times):
        print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit('snapshot failed')
    wide = S.get('width', 1080) > S.get('height', 1920)
    pw = 560 if wide else 330; ph = int(pw * S.get('height', 1920) / S.get('width', 1080))
    cols = 2 if wide else 4; lab_h = 150
    rows = (len(shots) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (pw + 16) + 16, 70 + rows * (ph + lab_h + 16)), (24, 22, 20))
    d = ImageDraw.Draw(sheet)
    d.text((16, 18), f"STORYBOARD  {S.get('aspect', '9:16')}  {S['duration']} s  {len(shots)} shots  {len(caps)} caption cards", fill=(240, 230, 210), font=font(26))
    md = ['| # | time | join in | picture | caption cards |', '|---|---|---|---|---|']
    for k, (sh, p) in enumerate(zip(shots, pngs)):
        x = 16 + (k % cols) * (pw + 16); y = 70 + (k // cols) * (ph + lab_h + 16)
        sheet.paste(Image.open(p).convert('RGB').resize((pw, ph)), (x, y))
        cards = [' '.join(words[i]['w'] for i in c['words']) for c in caps if sh['s'] <= c['s'] < sh['e']]
        items = ', '.join(sorted({it['type'] for it in sh.get('items', [])}))
        d.text((x, y + ph + 6), f"#{k + 1}  {sh['s']:.1f}-{sh['e']:.1f} s  in: {sh.get('in', 'cut')}  sky: {sh.get('sky', 'amber')}", fill=(160, 244, 225), font=font(17))
        txt = ' / '.join(cards)
        for j, ln in enumerate(textwrap.wrap(txt, 40 if not wide else 66)[:6]):
            d.text((x, y + ph + 30 + j * 19), ln, fill=(235, 232, 225), font=font(16))
        md.append(f"| {k + 1} | {sh['s']:.1f}–{sh['e']:.1f} s | {sh.get('in', 'cut')} | {sh.get('sky', 'amber')}: {items} | {' / '.join(cards)} |")
    sheet.save(out / 'storyboard.png')
    (out / 'storyboard.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    print(f'storyboard -> {out / "storyboard.png"} and storyboard.md ({len(shots)} shots)')


if __name__ == '__main__':
    main()
