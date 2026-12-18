"""pattern.py, info.py and threads.py end to end, plus the pattern math."""
import csv
import json
import os
import re
import tempfile
import unittest

from helpers import fx, run
import patternkit as pk
from colors import load_palette, de2000, rgb_to_lab, parse_color


def make(*args):
    d = tempfile.mkdtemp()
    code, out, err = run("pattern.py", *args, "-o", d, "--json")
    return code, (json.loads(out) if out.strip() else None), err, d


class Pattern(unittest.TestCase):
    def test_photo_default(self):
        code, r, err, d = make(fx("big-baseline.jpg"))
        self.assertEqual(code, 0, err)
        self.assertEqual((r["width"], r["height"]), (120, 90))
        self.assertLessEqual(r["colors"], 30)
        self.assertGreaterEqual(r["colors"], 10)
        self.assertEqual(r["stitches"], 120 * 90)
        self.assertEqual(r["decoded_scale"], "1/4")
        self.assertFalse(r["pixel_art"])
        for k in ("pattern_pdf", "preview_png", "threads_csv", "pattern_json"):
            self.assertTrue(os.path.getsize(r["files"][k]) > 100, k)
        with open(r["files"]["pattern_pdf"], "rb") as f:
            pdf = f.read()
        self.assertTrue(pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF"))
        self.assertEqual(len(re.findall(rb"/Type /Page\b", pdf)), r["pdf_pages"])
        # 120 x 90 on letter at 10 pt squares: 3 x 2 chart pages, plus cover and key
        self.assertEqual(r["chart_pages"], 6)
        self.assertEqual(r["pdf_pages"], 8)

    def test_counts_and_files_agree(self):
        code, r, err, d = make(fx("scene-baseline.jpg"), "--width", "60", "--colors", "12")
        self.assertEqual(code, 0, err)
        with open(r["files"]["pattern_json"]) as f:
            pat = json.load(f)
        self.assertEqual(len(pat["grid"]), r["height"])
        self.assertTrue(all(len(row) == 60 for row in pat["grid"]))
        tally = {}
        for row in pat["grid"]:
            for ch in row:
                tally[ch] = tally.get(ch, 0) + 1
        for t in pat["threads"]:
            self.assertEqual(tally["0123456789abcdefghijklmnopqrstuvwxyz"[t["index"]]], t["stitches"])
        with open(r["files"]["threads_csv"], newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([x["thread"] for x in rows], [t["code"] for t in r["threads"]])
        self.assertEqual(sum(int(x["stitches"]) for x in rows), r["stitches"])
        self.assertEqual(sorted((t["stitches"] for t in r["threads"]), reverse=True),
                         [t["stitches"] for t in r["threads"]])
        self.assertLessEqual(r["colors"], 12)
        self.assertEqual(len({t["symbol"] for t in r["threads"]}), r["colors"])

    def test_colors_are_real_threads_close_to_the_picture(self):
        code, r, err, d = make(fx("scene.png"), "--width", "50", "--colors", "8", "--min-stitches", "0")
        dmc = {t.code: t for t in load_palette()}
        for t in r["threads"]:
            self.assertIn(t["code"], dmc)
            self.assertEqual(t["hex"], dmc[t["code"]].hex)
        codes = [t["code"] for t in r["threads"]]
        # the red house wall should come out as a red thread
        reds = [c for c in codes if de2000(dmc[c].lab, rgb_to_lab((200, 60, 50))) < 15]
        self.assertTrue(reds, codes)

    def test_finished_size(self):
        code, r, err, d = make(fx("scene.png"), "--finished-width", "5in", "--count", "18")
        self.assertEqual(r["width"], 90)
        self.assertEqual(r["finished_in"][0], 5.0)
        code, r, err, d = make(fx("scene.png"), "--finished-height", "10cm", "--count", "14")
        self.assertEqual(r["height"], 55)

    def test_portrait_default_is_120_high(self):
        code, r, err, d = make(fx("rotated-exif6.jpg"))
        self.assertEqual((r["width"], r["height"]), (90, 120))

    def test_pixel_art_keeps_pixels_and_transparency(self):
        code, r, err, d = make(fx("sprite.png"))
        self.assertTrue(r["pixel_art"])
        self.assertEqual((r["width"], r["height"]), (24, 24))
        self.assertEqual(r["colors"], 3)
        self.assertEqual(r["confetti_fixed"], 0)
        self.assertIn(1, [t["stitches"] for t in r["threads"]])  # the single blue pixel survives
        self.assertGreater(r["unstitched"], 0)
        with open(r["files"]["pattern_json"]) as f:
            grid = json.load(f)["grid"]
        self.assertEqual(grid[0][0], ".")

    def test_background_auto(self):
        code, r, err, d = make(fx("logo-white-bg.jpg"), "--width", "60", "--colors", "6", "--background", "auto")
        self.assertEqual(code, 0, err)
        self.assertGreater(r["background_removed"], 60 * 40 * 0.3)
        self.assertNotIn(r["background_thread"], [t["code"] for t in r["threads"]])
        code, r2, err, d = make(fx("logo-white-bg.jpg"), "--width", "60", "--colors", "6", "--background", "white")
        self.assertEqual(r2["background_removed"], r["background_removed"])

    def test_replace_thread(self):
        code, r, err, d = make(fx("scene.png"), "--width", "40", "--colors", "10")
        first = r["threads"][0]["code"]
        target = "3371" if first != "3371" else "310"
        code, r2, err, d = make(fx("scene.png"), "--width", "40", "--colors", "10", "--replace", f"{first}={target}")
        codes = [t["code"] for t in r2["threads"]]
        self.assertNotIn(first, codes)
        self.assertIn(target, codes)
        code, r3, err, d = make(fx("scene.png"), "--width", "40", "--replace", "9999=310")
        self.assertEqual(code, 1)
        self.assertIn("9999", r3["error"])

    def test_cleanup_reduces_single_stitches(self):
        code, a, err, d = make(fx("scene.png"), "--width", "80", "--cleanup", "0", "--min-stitches", "0")
        code, b, err, d = make(fx("scene.png"), "--width", "80", "--cleanup", "2", "--min-stitches", "0")
        self.assertGreater(b["confetti_fixed"], 0)
        self.assertLess(b["single_stitches"], a["single_stitches"])

    def test_dither_and_bw_and_a4(self):
        code, r, err, d = make(fx("scene.png"), "--width", "70", "--dither", "--chart", "bw", "--paper", "a4",
                               "--cell-size", "14")
        self.assertEqual(code, 0, err)
        with open(r["files"]["pattern_pdf"], "rb") as f:
            self.assertIn(b"/MediaBox [0 0 595.28 841.89]", f.read())

    def test_refuses_to_overwrite(self):
        d = tempfile.mkdtemp()
        self.assertEqual(run("pattern.py", fx("sprite.png"), "-o", d)[0], 0)
        code, out, err = run("pattern.py", fx("sprite.png"), "-o", d)
        self.assertEqual(code, 1)
        self.assertIn("--overwrite", err)
        self.assertEqual(run("pattern.py", fx("sprite.png"), "-o", d, "--overwrite")[0], 0)

    def test_bad_inputs(self):
        code, out, err = run("pattern.py", fx("not-a-picture.jpg"), "-o", tempfile.mkdtemp())
        self.assertEqual(code, 1)
        self.assertIn("isn't a picture", err)
        code, out, err = run("pattern.py", fx("fake-heic.heic"), "-o", tempfile.mkdtemp(), "--no-converters")
        self.assertEqual(code, 1)
        self.assertIn("HEIC", err)
        self.assertEqual(run("pattern.py", fx("scene.png"), "--colors", "500")[0], 2)

    def test_markdown_report(self):
        d = tempfile.mkdtemp()
        code, out, err = run("pattern.py", fx("scene.png"), "-o", d, "--width", "40")
        self.assertEqual(code, 0, err)
        self.assertIn("| Symbol | Thread | Name | Stitches | Skeins |", out)
        self.assertIn("-pattern.pdf", out)


class FreshAgentFindings(unittest.TestCase):
    """Regression tests for the first real-input test round."""

    def test_small_picture_is_stretched_not_left_blank(self):
        import imgdecode as D
        img = D.load_image(fx("sprite.png"))
        img.alpha = None
        cells = pk.resample(img, 150, 100)
        self.assertEqual(sum(1 for c in cells if c is None), 0)
        code, r, err, d = make(fx("scene.png"), "--width", "450")  # picture is 200 wide
        self.assertEqual(r["unstitched"], 0)
        self.assertTrue(any("smaller than the pattern" in n for n in r["notes"]))

    def test_bigger_flat_logo_is_not_pixel_art(self):
        code, r, err, d = make(fx("logo-white-bg.jpg"))
        self.assertFalse(r["pixel_art"])
        self.assertEqual(r["width"], 120)

    def test_big_project_and_thin_strip_notes(self):
        code, r, err, d = make(fx("scene.png"), "--width", "400")
        self.assertTrue(any("big project" in n for n in r["notes"]))
        code, r, err, d = make(fx("scene.png"), "--height", "12", "--width", "200")
        self.assertTrue(any("thin" in n for n in r["notes"]), r["notes"])

    def test_conflicting_size_options_are_reported(self):
        code, r, err, d = make(fx("scene.png"), "--width", "150", "--finished-width", "8in")
        self.assertEqual(r["width"], 150)
        self.assertTrue(any("stitch count" in n for n in r["notes"]))

    def test_truncated_jpeg_leaves_missing_part_unstitched(self):
        code, r, err, d = make(fx("truncated.jpg"), "--width", "100")
        self.assertEqual(code, 0, err)
        self.assertTrue(any("cut off" in n for n in r["notes"]))
        self.assertGreater(r["transparent_unstitched"], 100 * 75 * 0.5)

    def test_unstitched_parts_add_up(self):
        for extra in (["--background", "auto"], ["--background", "white", "--cleanup", "3"]):
            code, r, err, d = make(fx("logo-white-bg.jpg"), "--width", "60", "--colors", "6", *extra)
            self.assertEqual(r["unstitched"], r["transparent_unstitched"] + r["background_removed"]
                             + r["confetti_unstitched"], extra)

    def test_no_look_alike_symbols(self):
        syms = set(pk.SYMBOLS)
        for a, b in ("Kk", "S5", "Z2", "B8", "g9", "6b", "bd", "pq", "Ss", "Oo", "Cc", "Uu", "Vv", "Ww", "Xx", "Zz"):
            self.assertFalse(a in syms and b in syms, (a, b))

    def test_info_finished_width_on_portrait_photo(self):
        code, out, err = run("info.py", fx("rotated-exif6.jpg"), "--finished-width", "10in", "--count", "18",
                             "--json")
        r = json.loads(out)
        self.assertEqual(r["plan"][0]["stitches"][0], 180)
        self.assertEqual(r["plan"][0]["inches"]["18"][0], 10.0)

    def test_info_pixel_art_lists_its_own_size_first(self):
        code, out, err = run("info.py", fx("sprite.png"), "--json")
        self.assertEqual(json.loads(out)["plan"][0]["stitches"], [24, 24])

    def test_threads_suggests_search_for_names(self):
        code, out, err = run("threads.py", "light pink")
        self.assertIn("--search", out)

    def test_scripts_do_not_write_bytecode(self):
        import os
        import shutil
        from helpers import SCRIPTS
        shutil.rmtree(os.path.join(SCRIPTS, "__pycache__"), ignore_errors=True)
        run("threads.py", "310")
        run("info.py", fx("sprite.png"))
        self.assertFalse(os.path.exists(os.path.join(SCRIPTS, "__pycache__")))


class Math(unittest.TestCase):
    def test_skeins(self):
        self.assertEqual(pk.skeins_needed(0), 0)
        self.assertEqual(pk.skeins_needed(1), 1)
        per = pk.stitches_per_skein(14, 2)
        self.assertTrue(1500 < per < 2400, per)  # published rules of thumb: about 1,600-2,000
        self.assertEqual(pk.skeins_needed(per + 1, 14, 2), 2)
        self.assertGreater(pk.stitches_per_skein(18, 2), per)
        self.assertLess(pk.stitches_per_skein(14, 3), per)

    def test_grid_size(self):
        self.assertEqual(pk.grid_size(1600, 1200, width=120), (120, 90))
        self.assertEqual(pk.grid_size(1200, 1600, height=120), (90, 120))
        self.assertEqual(pk.grid_size(1600, 1200, width=200, height=100), (133, 100))

    def test_parse_length(self):
        self.assertAlmostEqual(pk.parse_length("8in"), 8)
        self.assertAlmostEqual(pk.parse_length("25.4cm"), 10)
        self.assertAlmostEqual(pk.parse_length('5"'), 5)

    def test_symbols_unique_and_enough(self):
        self.assertEqual(len(set(pk.SYMBOLS)), len(pk.SYMBOLS))
        self.assertGreaterEqual(pk.MAX_COLORS, 60)
        for confusing in "IOl01":
            self.assertNotIn(confusing, pk.SYMBOLS)

    def test_palette(self):
        dmc = load_palette()
        self.assertEqual(len(dmc), 489)
        codes = {t.code for t in dmc}
        for c in ("310", "Blanc", "Ecru", "B5200", "3865", "321"):
            self.assertIn(c, codes)
        self.assertEqual(parse_color("#a0522d"), (160, 82, 45))
        self.assertEqual(parse_color("160, 82, 45"), (160, 82, 45))

    def test_de2000_reference_pairs(self):
        # Sharma, Wu & Dalal (2005) test data
        self.assertAlmostEqual(de2000((50, 2.6772, -79.7751), (50, 0, -82.7485)), 2.0425, places=3)
        self.assertAlmostEqual(de2000((50, -1.3802, -84.2814), (50, 0, -82.7485)), 1.0, places=3)
        self.assertAlmostEqual(de2000((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387)), 1.2644, places=3)


class OtherScripts(unittest.TestCase):
    def test_info(self):
        code, out, err = run("info.py", fx("big-progressive.jpg"), "--json")
        self.assertEqual(code, 0, err)
        r = json.loads(out)
        self.assertEqual((r["width"], r["height"]), (1600, 1200))
        self.assertEqual(r["plan"][3]["stitches"], [120, 90])
        self.assertEqual(r["plan"][3]["inches"]["14"], [8.6, 6.4])
        code, out, err = run("info.py", fx("sprite.png"))
        self.assertIn("pixel art", out.lower())
        code, out, err = run("info.py", fx("sprite.png"), fx("not-a-picture.jpg"))
        self.assertEqual(code, 3)

    def test_threads(self):
        code, out, err = run("threads.py", "#000000", "310", "--json")
        self.assertEqual(code, 0, err)
        r = json.loads(out)["results"]
        self.assertEqual(r[0]["threads"][0]["code"], "310")
        self.assertEqual(r[1]["thread"]["name"], "Black")
        code, out, err = run("threads.py", "--search", "sky blue")
        self.assertIn("519", out)
        self.assertEqual(run("threads.py", "nonsense")[0], 1)


if __name__ == "__main__":
    unittest.main()
