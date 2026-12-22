#!/usr/bin/env python3
"""Look up embroidery floss colors: the closest DMC numbers to a color, a thread by number, or search by name.

Examples:
  threads.py "#A0522D"            # closest 5 DMC threads to this color
  threads.py 160,82,45 --nearest 10
  threads.py 310 3371 Blanc        # details for these thread numbers
  threads.py --search "sky blue"
  threads.py --list                # every thread in the palette
"""
import argparse
import json
import os
import sys

sys.dont_write_bytecode = True  # keep the skill folder clean
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from colors import PaletteError, de2000, find_code, load_palette, parse_color, rgb_to_lab, PALETTE_NAMES  # noqa


def _t(t, extra=None):
    d = {"code": t.code, "name": t.name, "hex": t.hex, "rgb": list(t.rgb)}
    if extra:
        d.update(extra)
    return d


def closeness(de):
    if de < 2:
        return "almost identical"
    if de < 5:
        return "very close"
    if de < 10:
        return "close"
    if de < 20:
        return "noticeably different"
    return "far off"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="threads.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("queries", nargs="*", help="colors (#RRGGBB or R,G,B) or thread numbers")
    ap.add_argument("--query", action="append", default=[], help="same as a positional query (repeatable)")
    ap.add_argument("--nearest", type=int, default=5, help="how many close threads to list per color (default 5)")
    ap.add_argument("--search", help="find threads whose name contains these words")
    ap.add_argument("--list", action="store_true", help="list every thread")
    ap.add_argument("--palette", default="dmc", help="dmc (default) or a CSV with code,name,hex")
    ap.add_argument("--json", action="store_true", help="JSON output")
    args = ap.parse_args(argv)
    args.queries = list(args.queries) + list(args.query)
    if not 1 <= args.nearest <= 50:
        ap.error("--nearest must be between 1 and 50")
    try:
        threads = load_palette(args.palette)
    except PaletteError as e:
        print(json.dumps({"error": str(e)}) if args.json else f"error: {e}",
              file=sys.stdout if args.json else sys.stderr)
        return 1
    pal = PALETTE_NAMES.get(args.palette.lower(), os.path.basename(args.palette))
    if not args.queries and not args.search and not args.list:
        ap.error("give a color, a thread number, --search or --list")
    results = []
    missing = 0
    if args.list:
        results.append({"query": "--list", "threads": [_t(t) for t in threads]})
    if args.search:
        words = args.search.lower().split()
        hits = [t for t in threads if all(w in (t.name + " " + t.code).lower() for w in words)]
        results.append({"query": f"--search {args.search}", "threads": [_t(t) for t in hits]})
        if not hits:
            missing += 1
    for q in args.queries:
        t = find_code(threads, q)
        if t is not None:
            near = sorted((x for x in threads if x is not t), key=lambda x: de2000(t.lab, x.lab))[:3]
            results.append({"query": q, "thread": _t(t),
                            "similar": [_t(x, {"delta_e": round(de2000(t.lab, x.lab), 1)}) for x in near]})
            continue
        try:
            rgb = parse_color(q)
        except ValueError:
            results.append({"query": q, "error": f"not a {pal} number or a color (#RRGGBB or R,G,B); to find "
                                                 f"threads by name use --search \"{q}\""})
            missing += 1
            continue
        lab = rgb_to_lab(rgb)
        near = sorted(threads, key=lambda x: de2000(lab, x.lab))[:max(1, args.nearest)]
        results.append({"query": q, "color": "#%02X%02X%02X" % rgb,
                        "threads": [_t(x, {"delta_e": round(de2000(lab, x.lab), 1),
                                           "match": closeness(de2000(lab, x.lab))}) for x in near]})
    if args.json:
        print(json.dumps({"palette": pal, "results": results}, indent=1))
    else:
        print(f"# Thread colors ({pal})\n")
        for r in results:
            print(f"## {r['query']}\n")
            if "error" in r:
                print(r["error"] + "\n")
                continue
            if "thread" in r:
                t = r["thread"]
                print(f"**{t['code']}** {t['name']}, {t['hex']}\n")
                print("Closest other threads: " + ", ".join(f"{x['code']} {x['name']} (difference {x['delta_e']})"
                                                           for x in r["similar"]) + "\n")
                continue
            if "color" in r:
                print(f"Closest threads to {r['color']} (difference: under 2 almost identical, under 5 very close):\n")
                print("| Thread | Name | Color | Difference | Match |\n|---|---|---|---:|---|")
                for t in r["threads"]:
                    print(f"| {t['code']} | {t['name']} | {t['hex']} | {t['delta_e']} | {t['match']} |")
                print()
                continue
            if not r["threads"]:
                print("No thread names match.\n")
            else:
                print("| Thread | Name | Color |\n|---|---|---|")
                for t in r["threads"]:
                    print(f"| {t['code']} | {t['name']} | {t['hex']} |")
                print()
        print("Screen colors are approximate: compare with a real floss color card before buying.")
    if missing and missing == len(results):
        return 1
    return 3 if missing else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252, which can't print emoji
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
