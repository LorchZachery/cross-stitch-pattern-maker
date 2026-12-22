#!/usr/bin/env python3
"""Turn a photo or picture into a printable cross stitch pattern.

Writes, into the output folder:
  NAME-pattern.pdf   cover with preview and sizes, thread key (DMC numbers, skeins), symbol chart pages
  NAME-preview.png   what the finished piece will look like
  NAME-threads.csv   shopping list: symbol, DMC number, name, color, stitches, skeins
  NAME-pattern.json  the stitch grid and thread list, for other apps

Examples:
  pattern.py dog.jpg                              # 120 stitches wide, up to 30 colors, 14-count
  pattern.py dog.jpg --width 150 --colors 40
  pattern.py dog.jpg --finished-width 8in --count 18
  pattern.py logo.png --background auto --colors 6
  pattern.py dog.jpg --replace 310=3371           # swap one thread for another
"""
import argparse
import csv
import json
import os
import sys

sys.dont_write_bytecode = True  # keep the skill folder clean
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from imgdecode import ImageError, load_image, write_png  # noqa: E402
from colors import PaletteError, find_code, load_palette, parse_color, rgb_to_lab, PALETTE_NAMES, de2000  # noqa: E402
import patternkit as pk  # noqa: E402
from pdfchart import build_pdf, PAPER  # noqa: E402

DEFAULT_WIDTH = 120
DEFAULT_COLORS = 30
OUR_SUFFIXES = ("-pattern.pdf", "-preview.png", "-threads.csv", "-pattern.json")


def _int_range(lo, hi, what):
    def f(s):
        try:
            v = int(s)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{what} must be a whole number")
        if not lo <= v <= hi:
            raise argparse.ArgumentTypeError(f"{what} must be between {lo} and {hi}")
        return v
    return f


def build_parser():
    ap = argparse.ArgumentParser(
        prog="pattern.py",
        description="Turn a photo or picture (JPG, PNG, GIF, BMP; HEIC/WebP when the computer can convert them) "
                    "into a printable cross stitch pattern: symbol chart PDF, DMC thread list with skein counts, "
                    "and a preview.",
        epilog="Exit codes: 0 done, 1 the picture couldn't be read or the options are wrong, 2 bad option.")
    ap.add_argument("image", help="the photo or picture")
    ap.add_argument("-o", "--out", default="cross-stitch-pattern", help="output folder (default: cross-stitch-pattern)")
    size = ap.add_argument_group("size")
    size.add_argument("--width", type=_int_range(10, 1000, "--width"), help="pattern width in stitches")
    size.add_argument("--height", type=_int_range(10, 1000, "--height"), help="pattern height in stitches")
    size.add_argument("--finished-width", help="finished width on the fabric, like 8in or 20cm (uses --count)")
    size.add_argument("--finished-height", help="finished height on the fabric, like 10in or 25cm")
    size.add_argument("--count", type=_int_range(6, 40, "--count"), default=14,
                      help="fabric count, stitches per inch (Aida 11, 14, 16, 18; 28-count evenweave over two = 14). "
                           "Default 14")
    col = ap.add_argument_group("colors")
    col.add_argument("--colors", type=_int_range(2, pk.MAX_COLORS, "--colors"),
                     help=f"most thread colors to use (default {DEFAULT_COLORS}; pixel art keeps its own colors)")
    col.add_argument("--palette", default="dmc", help="thread palette: dmc (default) or a CSV with code,name,hex")
    col.add_argument("--dither", action="store_true", help="mix neighboring colors for smoother shading "
                                                          "(more single stitches; off by default)")
    col.add_argument("--cleanup", type=_int_range(0, 3, "--cleanup"), default=None,
                     help="remove stray single stitches: 0 off, 1 lone stitches (default for photos), 2 and 3 stronger")
    col.add_argument("--min-stitches", type=_int_range(0, 100000, "--min-stitches"), default=None,
                     help="fold colors with fewer stitches than this into the nearest color (default 10 for photos, "
                          "0 for pixel art)")
    col.add_argument("--background", default="none",
                     help="leave the background unstitched: auto (the color filling the edges), a color like "
                          "white or #FFFFFF, a thread number like Blanc, or none (default). Transparent areas are "
                          "always left unstitched")
    col.add_argument("--replace", action="append", default=[], metavar="OLD=NEW",
                     help="swap a thread for another, like 310=3371 (repeatable)")
    col.add_argument("--pixel-art", choices=["auto", "yes", "no"], default="auto",
                     help="1 pixel = 1 stitch for small flat-color pictures (default auto)")
    out = ap.add_argument_group("output")
    out.add_argument("--title", help="title on the pattern (default: the file name)")
    out.add_argument("--chart", choices=["color", "bw"], default="color",
                     help="chart squares in thread colors with symbols (default) or black and white symbols only")
    out.add_argument("--paper", choices=sorted(PAPER), default="letter", help="paper size (default letter)")
    out.add_argument("--cell-size", type=float, default=10.0,
                     help="chart square size in points (default 10, about 3.5 mm; 14 for large print)")
    out.add_argument("--strands", type=_int_range(1, 6, "--strands"), default=2,
                     help="strands of floss per stitch, for the skein count (default 2)")
    out.add_argument("--fabric-color", default="white", help="fabric color for the preview (default white)")
    out.add_argument("--no-converters", action="store_true",
                     help="don't use sips or ImageMagick to read HEIC, WebP or TIFF")
    out.add_argument("--overwrite", action="store_true", help="replace an earlier pattern with the same name")
    out.add_argument("--json", action="store_true", help="print the report as JSON")
    return ap


def _stem(path):
    s = os.path.splitext(os.path.basename(path))[0]
    keep = "".join(c if c.isalnum() or c in "-_ ." else "-" for c in s).strip(" .") or "pattern"
    return keep[:80]


def _swap_threads(specs, grid, chosen, threads_all, palette_name, notes):
    """Apply each --replace OLD=NEW to the grid and the chosen threads. Returns [(old code, new code)]."""
    replaced = []
    for rep in specs:
        if "=" not in rep:
            raise SystemExit(f"error: --replace needs OLD=NEW, like 310=3371 (got {rep!r})")
        old, new = (s.strip() for s in rep.split("=", 1))
        if find_code(threads_all, old) is None:
            raise SystemExit(f"error: no thread {old!r} in the {palette_name} palette (threads.py --search helps)")
        to = find_code(threads_all, new)
        if to is None:
            raise SystemExit(f"error: no thread {new!r} in the {palette_name} palette (threads.py --search helps)")
        frm = [i for i, t in enumerate(chosen) if t.code.lower() == old.lower()]
        if not frm:
            notes.append(f"--replace {old}={new}: thread {old} isn't in this pattern, nothing swapped")
            continue
        if to in chosen:
            j = chosen.index(to)
            for row in grid:
                for x, v in enumerate(row):
                    if v == frm[0]:
                        row[x] = j
        else:
            chosen[frm[0]] = to
        replaced.append((old, to.code))
    return replaced


def _blank_background(bg, grid, chosen, threads_all, notes):
    """Apply --background. Returns (stitches removed, thread or None)."""
    bg_removed, bg_thread = 0, None
    if bg.lower() not in ("none", "no", "off", ""):
        if bg.lower() == "auto":
            bg_removed, bg_thread = pk.remove_background(grid, chosen, "auto")
            if not bg_removed:
                notes.append("--background auto: no single color fills the edges, so the background is stitched")
        else:
            t = find_code(chosen, bg) or find_code(threads_all, bg)
            if t is None:
                try:
                    rgb = parse_color(bg)
                except ValueError as e:
                    raise SystemExit(f"error: --background: {e}")
                lab = rgb_to_lab(rgb)
                t = min(chosen, key=lambda c: de2000(lab, c.lab))
                if de2000(lab, t.lab) > 12:
                    t = None
                    notes.append(f"--background {bg}: no thread in the pattern is close to that color")
            if t is not None and t in chosen:
                bg_removed, bg_thread = pk.remove_background(grid, chosen, chosen.index(t))
                if not bg_removed:
                    notes.append(f"--background {bg}: thread {t.code} doesn't touch the picture's edges, so nothing "
                                 "was removed")
            elif t is not None:
                notes.append(f"--background {bg}: that thread isn't in this pattern")
    return bg_removed, bg_thread


def make_pattern(args):
    notes = []
    threads_all = load_palette(args.palette)
    palette_name = PALETTE_NAMES.get(args.palette.lower(), os.path.basename(args.palette))
    if (args.finished_width and args.width) or (args.finished_height and args.height):
        notes.append("both a stitch count and a finished size were given; the stitch count (--width/--height) "
                     "was used")
    if args.finished_width or args.finished_height:
        try:
            if args.finished_width:
                args.width = args.width or max(10, round(pk.parse_length(args.finished_width) * args.count))
            if args.finished_height:
                args.height = args.height or max(10, round(pk.parse_length(args.finished_height) * args.count))
        except ValueError:
            raise SystemExit("error: --finished-width/--finished-height must be a size like 8in, 20cm or 200mm")
    want_long = max(args.width or 0, args.height or 0) or DEFAULT_WIDTH
    img = load_image(args.image, need=max(300, 3 * want_long), converters=not args.no_converters)
    pixel_art = args.pixel_art == "yes" or (args.pixel_art == "auto" and not args.width and not args.height
                                             and pk.looks_like_pixel_art(img))
    if pixel_art and not args.width and not args.height:
        gw, gh = img.source_size
    else:
        if not args.width and not args.height:
            args.width = DEFAULT_WIDTH if img.width >= img.height else None
            args.height = None if img.width >= img.height else DEFAULT_WIDTH
        gw, gh = pk.grid_size(img.width, img.height, args.width, args.height)
    if gw * gh > 400_000:
        raise SystemExit(f"error: {gw} x {gh} stitches is too big for one pattern (over 400,000 stitches)")
    if img.scale > 1 and max(img.width, img.height) < 3 * max(gw, gh):
        # the first read was too small for this pattern (a tall photo with only --width, or 1 pixel = 1 stitch)
        img = load_image(args.image, need=3 * max(gw, gh), converters=not args.no_converters)
    notes += img.notes
    if not pixel_art and max(gw, gh) > max(img.width, img.height):
        notes.append(f"the picture is only {img.width} x {img.height} pixels, smaller than the pattern: "
                     "expect a blocky look; a bigger photo gives more detail")
    ncolors = args.colors or (pk.MAX_COLORS if pixel_art else DEFAULT_COLORS)
    cells = pk.resample(img, gw, gh)
    chosen = pk.choose_threads(cells, threads_all, ncolors, exact=pixel_art)
    if not chosen:
        raise SystemExit("error: the picture is completely transparent, so there's nothing to stitch")
    grid = pk.assign(cells, gw, gh, chosen, dither=args.dither)
    cleanup = args.cleanup if args.cleanup is not None else (0 if pixel_art or args.dither else 1)
    min_st = args.min_stitches if args.min_stitches is not None else (0 if pixel_art else 10)
    replaced = _swap_threads(args.replace, grid, chosen, threads_all, palette_name, notes)
    bg_removed, bg_thread = _blank_background(args.background.strip(), grid, chosen, threads_all, notes)
    transparent = sum(1 for c in cells if c is None)
    confetti, confetti_blank = pk.cleanup_confetti(grid, chosen, cleanup)
    merged = pk.merge_rare(grid, chosen, min_st)
    threads, counts = pk.compact(grid, chosen)
    if not threads:
        raise SystemExit("error: nothing left to stitch (the whole picture was background)")
    symbols = pk.SYMBOLS[:len(threads)]

    os.makedirs(args.out, exist_ok=True)
    stem = _stem(args.image)
    paths = {k: os.path.join(args.out, stem + k) for k in OUR_SUFFIXES}
    if not args.overwrite:
        clash = [p for p in paths.values() if os.path.exists(p)]
        if clash:
            raise SystemExit(f"error: {os.path.basename(clash[0])} already exists in {args.out}; "
                             "use --overwrite or another -o folder")
    cell = max(6.0, min(20.0, args.cell_size))
    if cell != args.cell_size:
        notes.append(f"--cell-size {args.cell_size:g} is outside 6 to 20 points; used {cell:g}")
    fin_w, fin_h = gw / args.count, gh / args.count
    if max(fin_w, fin_h) > 24 or gw * gh > 60000:
        notes.append(f"this is a big project: {gw * gh:,} squares, {fin_w:.1f} x {fin_h:.1f} in on {args.count}-count. "
                     "A smaller --width or --finished-width makes it quicker to stitch")
    if min(fin_w, fin_h) < 1.5:
        notes.append(f"one side is only {min(fin_w, fin_h):.1f} in ({min(gw, gh)} stitches): a long thin picture "
                     "gives a thin strip; crop the picture or set --height")
    try:
        fabric = parse_color(args.fabric_color)
    except ValueError as e:
        raise SystemExit(f"error: --fabric-color: {e}")
    title = args.title or stem.replace("_", " ").replace("-", " ").strip() or "Cross stitch pattern"
    pdf_info = build_pdf(paths["-pattern.pdf"], grid, threads, counts, symbols, {
        "title": title, "paper": args.paper, "palette": palette_name, "count": args.count, "strands": args.strands,
        "chart": args.chart, "cell": cell, "fabric": fabric})
    _preview(paths["-preview.png"], grid, threads, fabric)
    skeins = [pk.skeins_needed(c, args.count, args.strands) for c in counts]
    with open(paths["-threads.csv"], "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "thread", "name", "hex", "stitches", "skeins"])
        for s, t, c, k in zip(symbols, threads, counts, skeins):
            w.writerow([pk.symbol_text(s), t.code, t.name, t.hex, c, k])
    pattern = {
        "title": title, "width": gw, "height": gh, "fabric_count": args.count, "strands": args.strands,
        "palette": palette_name,
        "threads": [{"index": i, "symbol": pk.symbol_text(s), "code": t.code, "name": t.name, "hex": t.hex,
                     "stitches": c, "skeins": k}
                    for i, (s, t, c, k) in enumerate(zip(symbols, threads, counts, skeins))],
        "grid": ["".join(_cellchar(v) for v in row) for row in grid],
        "grid_legend": "one character per stitch: '.' is unstitched; otherwise the thread index in base 62 "
                       "(0-9, a-z, A-Z), then threads index 62+ as other characters in order",
    }
    with open(paths["-pattern.json"], "w", encoding="utf-8") as f:
        json.dump(pattern, f, indent=1)
    total = sum(counts)
    report = {
        "image": args.image, "image_format": img.format, "image_size": list(img.source_size),
        "decoded_scale": f"1/{img.scale}" if img.scale > 1 else "full",
        "pixel_art": pixel_art, "width": gw, "height": gh, "colors": len(threads), "colors_requested": ncolors,
        "stitches": total, "unstitched": gw * gh - total, "fabric_count": args.count,
        "finished_in": [round(gw / args.count, 2), round(gh / args.count, 2)],
        "finished_cm": [round(gw / args.count * 2.54, 1), round(gh / args.count * 2.54, 1)],
        "skeins_total": sum(skeins), "strands": args.strands, "palette": palette_name,
        "confetti_fixed": confetti, "confetti_unstitched": confetti_blank, "transparent_unstitched": transparent,
        "merged_colors": [{"from": a.code, "into": b.code, "stitches": n} for a, b, n in merged],
        "replaced": [{"from": a, "into": b} for a, b in replaced],
        "background_removed": bg_removed, "background_thread": bg_thread.code if bg_thread else None,
        "pdf_pages": pdf_info["pages"], "chart_pages": pdf_info["chart_pages"], "key_pages": pdf_info["key_pages"],
        "threads": pattern["threads"],
        "files": {k.strip("-").replace(".", "_"): v for k, v in paths.items()},
        "notes": notes,
    }
    single = sum(1 for j, row in enumerate(grid) for i, v in enumerate(row)
                 if v >= 0 and not any(0 <= i + dx < gw and 0 <= j + dy < gh and grid[j + dy][i + dx] == v
                                       for dx, dy in pk._N8))
    report["single_stitches"] = single
    return report


_B62 = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ" + "!#$%&()*+,-/:;<=>?@[]^_{|}~"


def _cellchar(v):
    return "." if v < 0 else _B62[v]


def _preview(path, grid, threads, fabric):
    gh, gw = len(grid), len(grid[0])
    s = max(3, min(12, 1200 // max(gw, gh)))
    gap = 1 if s >= 6 else 0
    W, H = gw * s, gh * s
    rgb = bytearray(W * H * 3)
    fab = bytes(fabric)
    shade = bytes(max(0, c - 18) for c in fabric)
    for j, row in enumerate(grid):
        for i, v in enumerate(row):
            col = bytes(threads[v].rgb) if v >= 0 else fab
            for yy in range(s):
                o = ((j * s + yy) * W + i * s) * 3
                if gap and v >= 0 and (yy == s - 1):
                    rgb[o:o + 3 * s] = shade * s
                else:
                    line = col * (s - gap) + (shade * gap if v >= 0 else fab * gap)
                    rgb[o:o + 3 * s] = line
    write_png(path, W, H, rgb)


def render_markdown(r):
    lines = [f"# Cross stitch pattern: {os.path.basename(r['image'])}", ""]
    lines.append(f"- Size: **{r['width']} x {r['height']} stitches**, finished **{r['finished_in'][0]} x "
                 f"{r['finished_in'][1]} in** ({r['finished_cm'][0]} x {r['finished_cm'][1]} cm) on "
                 f"{r['fabric_count']}-count fabric")
    lines.append(f"- Colors: **{r['colors']}** {r['palette']} threads"
                 + (f" (asked for up to {r['colors_requested']})" if r['colors'] < r['colors_requested'] and
                    not r['pixel_art'] else ""))
    blank = []
    if r["transparent_unstitched"]:
        blank.append(f"{r['transparent_unstitched']:,} transparent")
    if r["background_removed"]:
        blank.append(f"{r['background_removed']:,} background")
    if r["confetti_unstitched"]:
        blank.append(f"{r['confetti_unstitched']:,} stray")
    lines.append(f"- Stitches: {r['stitches']:,}" + (f", {r['unstitched']:,} squares left unstitched"
                                                       + (f" ({', '.join(blank)})" if blank else "")
                                                       if r['unstitched'] else ""))
    lines.append(f"- Thread: about {r['skeins_total']} skeins in all ({r['strands']} strands)")
    src = f"{r['image_format']}, {r['image_size'][0]} x {r['image_size'][1]} pixels"
    if r["decoded_scale"] != "full":
        src += f", read at {r['decoded_scale']} size"
    lines.append(f"- Picture: {src}" + ("; treated as pixel art" if r["pixel_art"] else "")
                 + (" (1 pixel = 1 stitch)" if r["pixel_art"] and r["image_size"] == [r["width"], r["height"]] else ""))
    cl = []
    if r["confetti_fixed"]:
        cl.append(f"{r['confetti_fixed']} stray single stitches merged into their neighbors"
                  + (f" ({r['confetti_unstitched']} of them into blank background)" if r["confetti_unstitched"]
                     else ""))
    if r["merged_colors"]:
        cl.append("rare colors folded in: " + ", ".join(f"{m['from']} into {m['into']} ({m['stitches']})"
                                                        for m in r["merged_colors"]))
    if r["background_removed"]:
        cl.append(f"background left unstitched ({r['background_removed']:,} squares"
                  + (f", thread {r['background_thread']})" if r["background_thread"] else ")"))
    if r["replaced"]:
        cl.append("swapped: " + ", ".join(f"{x['from']} for {x['into']}" for x in r["replaced"]))
    if cl:
        lines.append("- Cleanup: " + "; ".join(cl))
    lines.append(f"- Single stitches left (no same-color stitch among the 8 around it): {r['single_stitches']:,}")
    lines += ["", "| Symbol | Thread | Name | Stitches | Skeins |", "|---|---|---|---:|---:|"]
    for t in r["threads"]:
        lines.append(f"| {t['symbol']} | {t['code']} | {t['name']} | {t['stitches']:,} | {t['skeins']} |")
    lines += ["", "Files:"]
    f = r["files"]
    kp = r["key_pages"]
    lines.append(f"- `{f['pattern_pdf']}` ({r['pdf_pages']} pages: cover, thread key"
                 + (f" ({kp} pages)" if kp > 1 else "")
                 + f", {r['chart_pages']} chart page{'s' if r['chart_pages'] != 1 else ''})")
    lines.append(f"- `{f['preview_png']}` (preview)")
    lines.append(f"- `{f['threads_csv']}` (shopping list)")
    lines.append(f"- `{f['pattern_json']}` (stitch grid)")
    if r["notes"]:
        lines += ["", "Notes:"] + [f"- {n}" for n in r["notes"]]
    return "\n".join(lines) + "\n"


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        report = make_pattern(args)
    except ImageError as e:
        msg = f"Can't read {os.path.basename(args.image)}: {e}"
    except PaletteError as e:
        msg = f"error: {e}"
    except OSError as e:
        msg = f"error: can't write to {args.out}: {e.strerror or e}"
    except SystemExit as e:
        msg = e.code
    else:
        if args.json:
            print(json.dumps(report, indent=1))
        else:
            sys.stdout.write(render_markdown(report))
        return 0
    if args.json:
        print(json.dumps({"error": msg.replace("error: ", "", 1)}))
    else:
        print(msg, file=sys.stderr)
    return 1


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252, which can't print emoji
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
