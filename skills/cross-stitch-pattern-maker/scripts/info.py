#!/usr/bin/env python3
"""Look at a picture before making a pattern: format, size, transparency, whether it's pixel art, and a size
planner (stitches wide and high, finished size on common fabric counts).

Examples:
  info.py dog.jpg
  info.py dog.jpg --count 18
  info.py dog.jpg --finished-width 8in
"""
import argparse
import json
import os
import sys

sys.dont_write_bytecode = True  # keep the skill folder clean
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from imgdecode import ImageError, load_image  # noqa: E402
import patternkit as pk  # noqa: E402

WIDTHS = (60, 80, 100, 120, 150, 200, 250)


def plan(img_w, img_h, count, sizes=None):
    """sizes: list of (gw, gh); default: the picture's long side at each of WIDTHS."""
    if sizes is None:
        sizes = [pk.grid_size(img_w, img_h, width=w) if img_w >= img_h else pk.grid_size(img_w, img_h, height=w)
                 for w in WIDTHS]
    rows = []
    for gw, gh in sizes:
        rows.append({"stitches": [gw, gh], "total": gw * gh,
                     "inches": {str(c): [round(gw / c, 1), round(gh / c, 1)] for c in sorted({11, 14, 16, 18, count})},
                     "cm": {str(c): [round(gw / c * 2.54, 1), round(gh / c * 2.54, 1)]
                            for c in sorted({11, 14, 16, 18, count})}})
    return rows


def inspect(path, count=14, finished_width=None, finished_height=None, converters=True):
    img = load_image(path, need=600, converters=converters)
    sw, sh = img.source_size
    r = {"file": path, "format": img.format, "width": sw, "height": sh,
         "megapixels": round(sw * sh / 1e6, 1), "transparent": img.alpha is not None,
         "pixel_art": pk.looks_like_pixel_art(img), "notes": img.notes, "count": count}
    if r["pixel_art"]:
        r["colors_in_picture"] = pk.unique_colors(img, 257)
    sizes = None
    if finished_width or finished_height:
        w = round(pk.parse_length(finished_width) * count) if finished_width else None
        h = round(pk.parse_length(finished_height) * count) if finished_height else None
        sizes = [pk.grid_size(sw, sh, w, h)]
    elif r["pixel_art"]:
        sizes = [(sw, sh)] + [s for s in (pk.grid_size(sw, sh, width=w) if sw >= sh else pk.grid_size(sw, sh, height=w)
                                          for w in WIDTHS) if s != (sw, sh)]
    r["plan"] = plan(sw, sh, count, sizes)
    tips = []
    if r["pixel_art"]:
        tips.append(f"Looks like pixel art ({r.get('colors_in_picture')} colors): pattern.py will use 1 pixel = 1 "
                    f"stitch ({sw} x {sh}) and keep its colors.")
    if max(sw, sh) < 150 and not r["pixel_art"]:
        tips.append("Small picture: a pattern bigger than the picture will look blocky; use a larger photo if you have it.")
    if r["transparent"]:
        tips.append("Has transparent areas: they will be left unstitched.")
    r["tips"] = tips
    return r


def render(rs):
    out = []
    for r in rs:
        if "error" in r:
            out.append(f"## {os.path.basename(r['file'])}\n\nCan't read it: {r['error']}\n")
            continue
        out.append(f"## {os.path.basename(r['file'])}\n")
        out.append(f"- Format: {r['format']}")
        out.append(f"- Size: {r['width']} x {r['height']} pixels ({r['megapixels']} MP)")
        out.append(f"- Transparent areas: {'yes' if r['transparent'] else 'no'}")
        out.append(f"- Pixel art: {'yes' if r['pixel_art'] else 'no'}")
        for n in r["notes"]:
            out.append(f"- Note: {n}")
        for t in r["tips"]:
            out.append(f"- Tip: {t}")
        counts = sorted({11, 14, 16, 18, r["count"]})
        out.append("")
        out.append("| Stitches (w x h) | " + " | ".join(f"**{c}-count**" if c == r["count"] else f"{c}-count"
                                                     for c in counts) + " |")
        out.append("|---|" + "---|" * len(counts))
        for p in r["plan"]:
            cells = [(f"**{p['inches'][str(c)][0]} x {p['inches'][str(c)][1]} in**" if c == r["count"] else
                      f"{p['inches'][str(c)][0]} x {p['inches'][str(c)][1]} in") for c in counts]
            out.append(f"| {p['stitches'][0]} x {p['stitches'][1]} | " + " | ".join(cells) + " |")
        out.append("")
        out.append("Finished size = stitches / fabric count. Add about 3 in (7.5 cm) of fabric on every side for "
                   "framing.\n")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="info.py", description="Inspect a picture and plan a cross stitch pattern size.")
    ap.add_argument("images", nargs="+", help="photos or pictures")
    ap.add_argument("--count", type=int, default=14, help="fabric count to plan for (default 14)")
    ap.add_argument("--finished-width", help="plan for this finished width, like 8in or 20cm")
    ap.add_argument("--finished-height", help="plan for this finished height, like 10in or 25cm")
    ap.add_argument("--no-converters", action="store_true", help="don't use sips or ImageMagick for HEIC/WebP")
    ap.add_argument("--json", action="store_true", help="JSON output")
    args = ap.parse_args(argv)
    if not 6 <= args.count <= 40:
        ap.error("--count must be between 6 and 40")
    rs = []
    for p in args.images:
        try:
            rs.append(inspect(p, args.count, args.finished_width, args.finished_height, not args.no_converters))
        except ImageError as e:
            rs.append({"file": p, "error": str(e)})
        except ValueError:
            ap.error("--finished-width/--finished-height must look like 8in, 20cm or 200mm")
    if args.json:
        print(json.dumps(rs if len(rs) > 1 else rs[0], indent=1))
    else:
        print("# Picture check\n")
        print(render(rs))
    bad = sum(1 for r in rs if "error" in r)
    return 0 if not bad else (1 if bad == len(rs) else 3)


if __name__ == "__main__":
    sys.exit(main())
