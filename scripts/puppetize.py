#!/usr/bin/env python3
"""Turn an image (the user's own art, or one made free/locally) into folk cut-out puppet parts.

  puppetize.py IMAGE OUT_DIR [--rig rig.json] [--bg auto|rembg|alpha] [--scale 1.0]

1. Background removal: keeps an existing alpha channel; else rembg ($REMBG) if present; else colour-key
   from the 4 corners.
2. Folk cut-out finish on every part: posterise to flat fills (6 levels/channel), dark contour
   (#2A2018, 5.5 px outer, measured), slight parchment warmth.
3. Optional rig: rig.json = {"parts": [{"name": "body", "box": [x0,y0,x1,y1], "pivot": [px,py]},
     {"name": "armF", "box": [...], "pivot": [shoulder x,y], "parent": "body", "at": [x,y in parent px]}, ...]}
   Boxes/pivots are in source-image pixels. Each part is cut by its box (overlaps allowed: paint the arm
   in the box, body behind it), saved as OUT_DIR/<name>.png, and a "cutout" item for scene.json is
   written to OUT_DIR/item.json with pins at every child pivot and rods on the hands.
Never feed it frames from the reference videos: use only art the user owns or makes.
"""
import argparse, json, os, shutil, subprocess, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

INK = (42, 32, 24)


def remove_bg(src, mode):
    im = Image.open(src).convert('RGBA')
    a = np.asarray(im)
    if mode in ('auto', 'alpha') and a[..., 3].min() < 250:
        return im
    exe = os.environ.get('REMBG') or shutil.which('rembg')
    if mode in ('auto', 'rembg') and exe:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / 'o.png'
            subprocess.run([exe, 'i', str(src), str(out)], check=True)
            return Image.open(out).convert('RGBA')
    rgb = a[..., :3].astype(int)
    corners = np.array([rgb[0, 0], rgb[0, -1], rgb[-1, 0], rgb[-1, -1]]).mean(0)
    d = np.sqrt(((rgb - corners) ** 2).sum(2))
    alpha = (np.clip((d - 30) / 20, 0, 1) * 255).astype(np.uint8)
    out = a.copy(); out[..., 3] = alpha
    return Image.fromarray(out)


def folk_finish(im, outline=5.5):
    a = np.asarray(im).astype(np.float32)
    rgb, al = a[..., :3], a[..., 3]
    rgb = np.round(rgb / 255 * 5) / 5 * 255                       # flat fills
    rgb = rgb * np.array([1.0, 0.97, 0.9]) + np.array([6, 4, 0])   # parchment warmth
    mask = Image.fromarray((al > 128).astype(np.uint8) * 255)
    r = int(round(outline))
    grown = mask.filter(ImageFilter.MaxFilter(2 * r + 1))
    g = np.asarray(grown) > 0; m = np.asarray(mask) > 0
    out = np.zeros(a.shape, np.float32)
    out[g] = [*INK, 255]
    out[m, :3] = rgb[m]; out[m, 3] = 255
    pad = r + 2
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    return img, pad


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('image'); ap.add_argument('out'); ap.add_argument('--rig')
    ap.add_argument('--bg', default='auto'); ap.add_argument('--scale', type=float, default=1.0)
    a = ap.parse_args(); o = Path(a.out); o.mkdir(parents=True, exist_ok=True)
    im = remove_bg(a.image, a.bg)
    if a.scale != 1:
        im = im.resize((int(im.width * a.scale), int(im.height * a.scale)), Image.LANCZOS)
    rig = json.loads(Path(a.rig).read_text()) if a.rig else {'parts': [{'name': 'body', 'box': [0, 0, im.width, im.height], 'pivot': [im.width / 2, im.height]}]}
    S = a.scale
    parts, names = [], [p['name'] for p in rig['parts']]
    for p in rig['parts']:
        x0, y0, x1, y1 = [int(v * (S if a.rig else 1)) for v in p['box']]
        pad = 10
        crop = Image.new('RGBA', (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad))
        crop.paste(im.crop((x0, y0, x1, y1)), (pad, pad))
        fin, _ = folk_finish(crop)
        fn = o / f"{p['name']}.png"; fin.save(fn)
        px, py = [v * (S if a.rig else 1) for v in p['pivot']]
        part = dict(name=p['name'], src=f"assets/img/{o.name}/{fn.name}", pivot=[round((px - x0 + pad) / fin.width, 4), round((py - y0 + pad) / fin.height, 4)])
        if p.get('parent'):
            par = next(q for q in rig['parts'] if q['name'] == p['parent'])
            pbx = [v * (S if a.rig else 1) for v in par['box']]; ppv = [v * (S if a.rig else 1) for v in par['pivot']]
            part['parent'] = names.index(p['parent'])
            part['at'] = [round(px - ppv[0], 1), round(py - ppv[1], 1)]
        else:
            part['at'] = [0, 0]
        if p.get('idle'):
            part['idle'] = p['idle']
        parts.append(part)
    item = dict(type='cutout', x=540, y=1560, scale=1.0, parts=parts, rods=bool(rig.get('hands')), hands=rig.get('hands', []))
    (o / 'item.json').write_text(json.dumps(item, indent=1))
    print(f'{len(parts)} parts -> {o}  (copy the folder into COMP/assets/img/ and paste item.json into a shot)')


if __name__ == '__main__':
    main()
