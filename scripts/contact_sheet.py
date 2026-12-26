"""Stitch render_views.py output into one labelled contact sheet.

    python3 contact_sheet.py renders/            # reads manifest.json
    python3 contact_sheet.py a.png b.png --out sheet.png

A single image is one cheap look at the whole model; separate images cost one
read each and make it easy to skip a view. Labels keep the angles unambiguous.
"""

import argparse
import json
import os
import re
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("Pillow not available: %s -m pip install pillow" % sys.executable)


def font(size):
    candidates = [
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial.ttf",
        # Bare names: Pillow looks them up in the Windows and Linux font folders.
        "arial.ttf",
        "DejaVuSans.ttf",
        "LiberationSans-Regular.ttf",
        "NotoSans-Regular.ttf",
    ]
    for c in candidates:
        try:
            return ImageFont.truetype(c, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size)
    except TypeError:  # Pillow < 10.1: fixed size only
        return ImageFont.load_default()


def mm_label(metres):
    """500 mm for whole millimetres, 12.5 mm otherwise."""
    value = round(metres * 1000.0, 1)
    return ("%d" % value) if value == int(value) else ("%.1f" % value)


def dims_line(man):
    size = man.get("size")
    if not size or len(size) != 3:
        return ""
    parts = " × ".join(mm_label(v) for v in size)
    tris = man.get("triangles")
    line = "%s mm (X × Y × Z)" % parts
    if man.get("frame"):
        line = "%s: %s" % (man["frame"], line)
    if tris:
        line += "  ·  %d tris" % tris
    return line


def plan_footer(text, width, pad):
    """Fit the footer in the sheet width: one line, split on '·', smaller font, drop axis note, clip."""
    dummy = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    avail = max(width - 2 * pad, 20)
    for size in (20, 16, 13, 11, 9):
        ff = font(size)
        if dummy.textlength(text, font=ff) <= avail:
            line_h = size + 6
            return [text], ff, line_h, line_h + 6
    lines = [part.strip() for part in text.split("·") if part.strip()]
    for size in (20, 16, 13, 11, 9):
        ff = font(size)
        if all(dummy.textlength(line, font=ff) <= avail for line in lines):
            line_h = size + 6
            return lines, ff, line_h, len(lines) * line_h + 6
    lines = [re.sub(r"\s*\([^)]*\)", "", line) for line in lines]
    for size in (16, 13, 11, 9):
        ff = font(size)
        if all(dummy.textlength(line, font=ff) <= avail for line in lines):
            line_h = size + 6
            return lines, ff, line_h, len(lines) * line_h + 6
    ff = font(9)
    fitted = []
    for line in lines:
        while len(line) > 1 and dummy.textlength(line + "…", font=ff) > avail:
            line = line[:-1]
        fitted.append(line if dummy.textlength(line, font=ff) <= avail else line.rstrip() + "…")
    return fitted, ff, 13, len(fitted) * 13 + 6


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="*", help="manifest directory or image files")
    ap.add_argument("--out", default=None)
    ap.add_argument("--cols", type=int, default=0, help="0 = auto (2 for 3-4 views, 3 for 5+)")
    ap.add_argument("--tile", type=int, default=760, help="max tile long edge")
    ap.add_argument("--label", action="store_true", default=True)
    ap.add_argument("--no-label", dest="label", action="store_false")
    ap.add_argument("--dims", action="store_true", default=True,
                    help="print the model dimensions under the sheet (manifest input)")
    ap.add_argument("--no-dims", dest="dims", action="store_false")
    args = ap.parse_args()

    items = []
    base_dir = None
    footer = ""
    if len(args.inputs) == 1 and os.path.isdir(args.inputs[0]):
        base_dir = os.path.abspath(args.inputs[0])
        with open(os.path.join(base_dir, "manifest.json"), encoding="utf-8") as f:
            man = json.load(f)
        for v in man["views"]:
            p = v["path"] if os.path.isabs(v["path"]) else os.path.join(base_dir, v["path"])
            items.append((v["name"], p))
        default_out = os.path.join(base_dir, "sheet.png")
        if args.dims:
            footer = dims_line(man)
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
    sheet_w = cols * tw + (cols + 1) * pad
    footer_layout = plan_footer(footer, sheet_w, pad) if footer else None
    footer_h = footer_layout[3] if footer_layout else 0
    sheet = Image.new("RGB", (sheet_w, rows * (th + label_h) + (rows + 1) * pad + footer_h),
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
    if footer_layout:
        footer_lines, ff, line_h, _ = footer_layout
        fy = rows * (th + label_h) + (rows + 1) * pad + 6
        for line in footer_lines:
            fx = (sheet.width - draw.textlength(line, font=ff)) // 2
            draw.text((fx, fy), line, fill=(170, 176, 186), font=ff)
            fy += line_h

    out = args.out or default_out
    sheet.save(out)
    if hasattr(sys.stdout, "reconfigure"):  # folder names outside the console's code page (Windows)
        sys.stdout.reconfigure(errors="replace")
    print("sheet:", out, sheet.size)


if __name__ == "__main__":
    main()
