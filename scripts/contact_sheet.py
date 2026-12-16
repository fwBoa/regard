"""Stitch render_views.py output into one labelled contact sheet.

    python3 contact_sheet.py renders/            # reads manifest.json
    python3 contact_sheet.py a.png b.png --out sheet.png

A single image is one cheap look at the whole model; separate images cost one
read each and make it easy to skip a view. Labels keep the angles unambiguous.
"""

import argparse
import json
import os
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("Pillow not available: pip3 install pillow")


def font(size):
    candidates = [
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for c in candidates:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="*", help="manifest directory or image files")
    ap.add_argument("--out", default=None)
    ap.add_argument("--cols", type=int, default=0, help="0 = auto (2 for 3-4 views, 3 for 5+)")
    ap.add_argument("--tile", type=int, default=760, help="max tile long edge")
    ap.add_argument("--label", action="store_true", default=True)
    ap.add_argument("--no-label", dest="label", action="store_false")
    args = ap.parse_args()

    items = []
    base_dir = None
    if len(args.inputs) == 1 and os.path.isdir(args.inputs[0]):
        base_dir = os.path.abspath(args.inputs[0])
        with open(os.path.join(base_dir, "manifest.json"), encoding="utf-8") as f:
            man = json.load(f)
        for v in man["views"]:
            p = v["path"] if os.path.isabs(v["path"]) else os.path.join(base_dir, v["path"])
            items.append((v["name"], p))
        default_out = os.path.join(base_dir, "sheet.png")
    else:
        for p in args.inputs:
            items.append((os.path.splitext(os.path.basename(p))[0], p))
        default_out = os.path.join(os.path.dirname(os.path.abspath(args.inputs[0])), "sheet.png")

    if not items:
        sys.exit("nothing to stitch")
    missing = [p for _, p in items if not os.path.exists(p)]
    if missing:
        sys.exit("missing image(s): " + ", ".join(missing))

    cols = args.cols or (2 if len(items) <= 4 else 3)
    rows = (len(items) + cols - 1) // cols

    thumbs = []
    for name, p in items:
        im = Image.open(p).convert("RGB")
        scale = args.tile / max(im.size)
        if scale < 1:
            im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
        thumbs.append((name, im))

    tw = max(im.width for _, im in thumbs)
    th = max(im.height for _, im in thumbs)
    pad = 10
    label_h = 34 if args.label else 0
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + label_h) + (rows + 1) * pad),
                      (18, 19, 22))
    draw = ImageDraw.Draw(sheet)
    f = font(22)
    for i, (name, im) in enumerate(thumbs):
        r, c = divmod(i, cols)
        # Centre a short last row instead of leaving the empty cell on the right.
        in_row = min(cols, len(thumbs) - r * cols)
        offset = (cols - in_row) * (tw + pad) // 2
        x = pad + offset + c * (tw + pad) + (tw - im.width) // 2
        y = pad + r * (th + label_h + pad) + (th - im.height) // 2
        sheet.paste(im, (x, y))
        if args.label:
            ty = pad + r * (th + label_h + pad) + th + 6
            tx = pad + offset + c * (tw + pad) + (tw - draw.textlength(name, font=f)) // 2
            draw.text((tx, ty), name.upper(), fill=(232, 232, 232), font=f)

    out = args.out or default_out
    sheet.save(out)
    print("sheet:", out, sheet.size)


if __name__ == "__main__":
    main()
