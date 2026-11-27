#!/usr/bin/env python3
"""Match the caption font by pixel overlap (IoU) against a binarised reference crop.

  fontmatch.py STILL.png "Exact caption text" x0 y0 x1 y1 --fonts F1.ttf F2.ttf ... --out OVERLAY.png
Glyph mask of the crop = bright (white / cyan / grey-text) pixels inside the dark outline.
Each font is rendered over a grid of sizes, tracking and (variable fonts) weights; the bbox-aligned IoU
is the score. Writes an overlay sheet: reference mask (white), best render (red), overlap (yellow).
"""
import argparse, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def ref_mask(path, box):
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.int16)
    x0, y0, x1, y1 = box
    c = im[y0:y1, x0:x1]
    mn, mx = c.min(2), c.max(2)
    m = (mn > 120) & ((mx - mn < 40) | ((c[..., 1] > 150) & (c[..., 0] < c[..., 1] - 40)))
    ys, xs = np.where(m)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def render(font_path, text, size, track, wght=None):
    f = ImageFont.truetype(font_path, size)
    if wght is not None:
        try:
            f.set_variation_by_axes([wght])
        except Exception:
            return None
    W = int(size * len(text) * 1.2 + 40); H = int(size * 2)
    im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im); x = 10
    for ch in text:
        d.text((x, 10), ch, font=f, fill=255)
        x += f.getlength(ch) + track
    a = np.asarray(im) > 127
    ys, xs = np.where(a)
    if not len(ys):
        return None
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def iou(a, b):
    H, W = max(a.shape[0], b.shape[0]), max(a.shape[1], b.shape[1])
    A = np.zeros((H, W), bool); B = np.zeros((H, W), bool)
    A[:a.shape[0], :a.shape[1]] = a; B[:b.shape[0], :b.shape[1]] = b
    return (A & B).sum() / max(1, (A | B).sum()), A, B


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('still'); ap.add_argument('text')
    ap.add_argument('box', nargs=4, type=int); ap.add_argument('--fonts', nargs='+', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    R = ref_mask(a.still, a.box)
    results = []
    for fp in a.fonts:
        wghts = [None]
        try:
            ImageFont.truetype(fp, 20).get_variation_axes(); wghts = [400, 500, 600, 700, 800, 900]
        except Exception:
            pass
        best = (0,)
        for w in wghts:
            for size in range(30, 62, 1):
                for tr in (-1, 0, 1, 2, 3, 4, 5, 6):
                    r = render(fp, a.text, size, tr, w)
                    if r is None or abs(r.shape[0] - R.shape[0]) > 4 or abs(r.shape[1] - R.shape[1]) > 30:
                        continue
                    # resize to the reference box so only glyph shapes are compared
                    rr = np.asarray(Image.fromarray(r.astype(np.uint8) * 255).resize((R.shape[1], R.shape[0]))) > 127
                    s, A, B = iou(R, rr)
                    if s > best[0]:
                        best = (s, size, tr, w, A, B)
        if len(best) > 1:
            results.append(dict(font=fp.split('/')[-1], iou=round(float(best[0]), 4), size=best[1], tracking=best[2], wght=best[3], A=best[4], B=best[5]))
    results.sort(key=lambda r: -r['iou'])
    rows = []
    for r in results:
        A, B = r['A'], r['B']
        img = np.zeros(A.shape + (3,), np.uint8)
        img[A & ~B] = (255, 255, 255); img[B & ~A] = (230, 40, 40); img[A & B] = (255, 220, 0)
        lab = Image.new('RGB', (img.shape[1], 22), (30, 30, 30))
        ImageDraw.Draw(lab).text((4, 4), f"{r['font']}  IoU {r['iou']}  size {r['size']} track {r['tracking']} wght {r['wght']}", fill=(255, 255, 255))
        rows += [np.asarray(lab), img, np.full((6, img.shape[1], 3), 60, np.uint8)]
    Wm = max(x.shape[1] for x in rows)
    rows = [np.pad(x, ((0, 0), (0, Wm - x.shape[1]), (0, 0))) for x in rows]
    Image.fromarray(np.vstack(rows)).resize((Wm * 2, sum(x.shape[0] for x in rows) * 2), Image.NEAREST).save(a.out)
    print(json.dumps([{k: v for k, v in r.items() if k not in 'AB'} for r in results], indent=1))


if __name__ == '__main__':
    main()
