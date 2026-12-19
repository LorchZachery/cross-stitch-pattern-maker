"""Regression tests for the code review: damaged files, HEIC rotation, sizes, backgrounds, palettes, symbols."""
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import time
import unittest
import zlib

from helpers import fx, mae, run
import imgdecode as D
import patternkit as pk
import pdfchart
from colors import PaletteError, load_palette, parse_color


def make(*args):
    code, out, err = run("pattern.py", *args, "-o", tempfile.mkdtemp(), "--json")
    return code, json.loads(out) if out.strip() else None, err


def tmp(name, data):
    p = os.path.join(tempfile.mkdtemp(), name)
    with open(p, "wb") as f:
        f.write(data)
    return p


def read(name):
    with open(fx(name), "rb") as f:
        return f.read()


def pdf_text(path):
    with open(path, "rb") as f:
        data = f.read()
    pages = [zlib.decompress(s) for s in re.findall(rb"/Filter /FlateDecode >>\nstream\n(.*?)\nendstream", data, re.S)]
    return b"\n".join(b" ".join(re.findall(rb"\((.*?)\) Tj", p)) for p in pages).decode("cp1252")


def png(w, h, raw, depth=8, ctype=2, extra=b""):
    def chunk(t, b):
        return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, ctype, 0, 0, 0)) + extra
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class DamagedFiles(unittest.TestCase):
    def test_cut_or_garbled_files_give_a_message_not_a_traceback(self):
        gif, bmp, jpg = read("scene.gif"), read("scene.bmp"), read("scene-baseline.jpg")
        for name, data in (("a.gif", gif[:9]), ("a.bmp", bmp[:5000]), ("b.bmp", bmp[:20]),
                           ("a.ppm", b"P6 40 40 255\n" + bytes(300)), ("b.ppm", b"P5 4 4 0\n" + bytes(16)),
                           ("a.jpg", jpg[:30] + b"\xff\xda\x00\x00")):
            with self.assertRaises(D.ImageError, msg=name):
                D.load_image(tmp(name, data))
        code, out, err = run("info.py", tmp("a.gif", gif[:9]))
        self.assertEqual(code, 1)
        self.assertIn("damaged", out)

    def test_cut_gif_says_so(self):
        img = D.load_image(tmp("a.gif", read("scene.gif")[:8000]))
        self.assertTrue(any("cut off" in n for n in img.notes))

    def test_jpeg_cut_at_a_restart_marker_is_reported(self):
        data = read("scene-restart.jpg")
        marks = [m.start() for m in re.finditer(rb"\xff[\xd0-\xd7]", data)]
        img = D.load_image(tmp("a.jpg", data[:marks[len(marks) // 2]]))
        self.assertTrue(any("cut off" in n for n in img.notes))
        self.assertEqual(img.alpha[-1], 0)

    def test_tiny_files_claiming_huge_sizes_are_refused(self):
        gif = bytearray(read("scene.gif"))
        gif[6:10] = struct.pack("<HH", 60000, 60000)
        bmp = bytearray(read("scene.bmp"))
        bmp[18:26] = struct.pack("<ii", 60000, 60000)
        jpg = bytearray(read("scene-baseline.jpg"))
        sof = jpg.index(b"\xff\xc0")
        jpg[sof + 5:sof + 9] = struct.pack(">HH", 60000, 60000)
        for name, data in (("a.gif", gif), ("a.bmp", bmp), ("a.jpg", jpg), ("a.ppm", b"P6 60000 60000 255\n")):
            with self.assertRaises(D.ImageError, msg=name) as e:
                D.load_image(tmp(name, bytes(data)))
            self.assertIn("too big", str(e.exception), name)

    def test_png_bomb_is_not_unpacked(self):
        import tracemalloc
        data = png(2, 2, bytes(50_000_000))
        tracemalloc.start()
        D.decode_png(data)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        self.assertLess(peak, 5_000_000)


class Reading(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("sips"), "needs macOS sips")
    def test_portrait_heic_is_upright(self):
        # rotated-exif6.jpg saved as HEIC with the rotation tag, the way iPhones store portrait photos
        img = D.load_image(fx("portrait-exif6.heic"))
        self.assertEqual((img.width, img.height), (150, 200))
        self.assertLess(mae(img, D.load_image(fx("rotated-exif6.jpg"))), 6)

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("sips"), "needs macOS sips")
    def test_damaged_heic_does_not_blame_a_missing_converter(self):
        with self.assertRaises(D.ImageError) as e:
            D.load_image(fx("fake-heic.heic"))
        self.assertNotIn("no converter", str(e.exception))

    def test_video_is_named(self):
        with self.assertRaises(D.ImageError) as e:
            D.load_image(tmp("a.mov", struct.pack(">I", 20) + b"ftypqt  " + bytes(50)))
        self.assertIn("video", str(e.exception))

    def test_big_gif_data_is_read_in_linear_time(self):
        # 9-bit codes: clear, then 250 literals, repeated (never grows the code size)
        codes = ([256] + [7] + [i % 256 for i in range(249)]) * 1200
        acc = nbits = 0
        out = bytearray()
        for c in codes:
            acc |= c << nbits
            nbits += 9
            while nbits >= 8:
                out.append(acc & 255)
                acc >>= 8
                nbits -= 8
        out.append(acc & 255)
        t = time.process_time()
        got = D._lzw(bytes(out), 8, 250 * 1200)
        self.assertLess(time.process_time() - t, 2)  # the quadratic version took far longer
        self.assertEqual(len(got), 250 * 1200)
        self.assertEqual(got[:3], bytes((7, 0, 1)))

    def test_bmp_565_colors(self):
        head = struct.pack("<IiiHHIIiiII", 40, 1, 1, 1, 16, 3, 4, 0, 0, 0, 0)
        masks = struct.pack("<III", 0xF800, 0x7E0, 0x1F)
        data = b"BM" + struct.pack("<IHHI", 70, 0, 0, 66) + head + masks + struct.pack("<HH", 0x07E0, 0)
        self.assertEqual(tuple(D.load_image(tmp("a.bmp", data)).rgb), (0, 255, 0))


    def test_png_depths_and_transparent_color(self):
        self.assertEqual(D.decode_png(png(4, 1, b"\0\xa0", 1, 0)).rgb[0::3], bytes((255, 0, 255, 0)))
        self.assertEqual(D.decode_png(png(4, 1, b"\0\x1b", 2, 0)).rgb[0::3], bytes((0, 85, 170, 255)))
        img = D.decode_png(png(1, 1, b"\0" + bytes((200, 1, 100, 2, 50, 3, 255, 4)), 16, 6))
        self.assertEqual(tuple(img.rgb), (200, 100, 50))
        trns = struct.pack(">I", 6) + b"tRNS" + struct.pack(">HHH", 1, 2, 3) + bytes(4)
        img = D.decode_png(png(2, 1, b"\0\1\2\3\4\5\6", extra=trns))
        self.assertEqual(tuple(img.alpha), (0, 255))

    def test_interlaced_gif_rows_are_in_order(self):
        rows = [0, 4, 2, 1, 3]  # the order a 5-row interlaced GIF stores them
        codes, acc, data = [8] + [c for r in rows for c in (r, 8)] + [9], 0, b""  # 4-bit codes, clear after each
        for i, c in enumerate(codes):
            acc |= c << 4 * i
        data = acc.to_bytes(len(codes) // 2 + 1, "little")
        table = b"".join(bytes((i * 10, 0, 0)) for i in range(8))
        gif = (b"GIF89a" + struct.pack("<HHBBB", 1, 5, 0x82, 0, 0) + table + b"," + struct.pack("<HHHHB", 0, 0, 1, 5, 0x40)
               + b"\x03" + bytes((len(data),)) + data + b"\0;")
        self.assertEqual(D.decode_gif(gif).rgb[0::3], bytes((0, 10, 20, 30, 40)))

    def test_bmp_palette_and_alpha(self):
        def bmp(bpp, pal, px):
            off = 54 + len(pal)
            return (b"BM" + struct.pack("<IHHI", off + len(px), 0, 0, off)
                    + struct.pack("<IiiHHIIiiII", 40, 2, -1, 1, bpp, 0, len(px), 0, 0, len(pal) // 4, 0) + pal + px)
        img = D.decode_bmp(bmp(8, bytes((1, 2, 3, 0, 4, 5, 6, 0)), bytes((1, 0, 0, 0))))
        self.assertEqual(tuple(img.rgb), (6, 5, 4, 3, 2, 1))
        img = D.decode_bmp(bmp(32, b"", bytes((1, 2, 3, 0, 4, 5, 6, 255))))
        self.assertEqual((tuple(img.rgb), tuple(img.alpha)), ((3, 2, 1, 6, 5, 4), (0, 255)))


class Sizes(unittest.TestCase):
    def test_tall_photo_with_only_a_width_is_read_big_enough(self):
        # big-baseline.jpg turned on its side by its EXIF tag: 1200 wide, 1600 high
        jpg = read("big-baseline.jpg")
        exif = b"Exif\0\0II*\0\x08\0\0\0\x01\0" + struct.pack("<HHIHH", 0x112, 3, 1, 6, 0) + bytes(4)
        path = tmp("a.jpg", jpg[:2] + b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif + jpg[2:])
        code, r, err = make(path, "--width", "130")
        self.assertEqual((r["width"], r["height"]), (130, 173))
        self.assertEqual(r["decoded_scale"], "1/2")  # 1/4 is only 400 px for 173 stitches

    def test_forced_pixel_art_uses_the_real_pixels(self):
        code, r, err = make(fx("big-baseline.jpg"), "--pixel-art", "yes")
        self.assertEqual(code, 1)  # 1600 x 1200 stitches, not a quarter-size 400 x 300
        self.assertIn("1600 x 1200", r["error"])
        code, out, err = run("pattern.py", fx("sprite.png"), "--pixel-art", "yes", "--width", "48", "-o",
                             tempfile.mkdtemp())
        self.assertNotIn("1 pixel = 1 stitch", out)

    def test_sprite_with_more_than_30_colors_keeps_them(self):
        threads = load_palette()[::12][:40]
        rgb = b"".join(bytes(t.rgb) * 40 for t in threads)
        path = os.path.join(tempfile.mkdtemp(), "a.png")
        D.write_png(path, 40, 40, rgb)
        code, r, err = make(path)
        self.assertTrue(r["pixel_art"])
        self.assertEqual({t["code"] for t in r["threads"]}, {t.code for t in threads})

    def test_impossible_finished_sizes(self):
        for bad in ("inf", "nan", "0in", "-8in"):
            for script in ("pattern.py", "info.py"):
                extra = ["-o", tempfile.mkdtemp()] if script == "pattern.py" else []
                code, out, err = run(script, fx("sprite.png"), "--finished-width=" + bad, *extra)
                self.assertIn("8in", err, (script, bad))
                self.assertNotIn("Traceback", err)
                self.assertNotEqual(code, 0)


class Stitches(unittest.TestCase):
    def test_transparent_pinhole_stays_blank(self):
        grid = [[0] * 9 for _ in range(9)]
        grid[4][4] = -1
        self.assertEqual(pk.cleanup_confetti(grid, load_palette()[:2], 3), (0, 0))
        self.assertEqual(grid[4][4], -1)

    def test_background_that_touches_no_edge_is_reported(self):
        w = h = 40
        rgb = bytearray(b"\xff" * (w * h * 3))
        for y in range(10, 30):
            rgb[3 * (y * w + 10):3 * (y * w + 30)] = bytes((0, 0, 0)) * 20
        path = os.path.join(tempfile.mkdtemp(), "a.png")
        D.write_png(path, w, h, rgb)
        code, r, err = make(path, "--background", "black")
        self.assertEqual(r["background_removed"], 0)
        self.assertTrue(any("edges" in n for n in r["notes"]), r["notes"])

    def test_cross_shape_and_letter_x_are_not_both_used(self):
        self.assertIn("cross", pk.SYMBOLS)
        self.assertNotIn("X", pk.SYMBOLS)
        self.assertEqual(pk.MAX_COLORS, 69)  # the docs and the MCP tool say 69


class PalettesAndErrors(unittest.TestCase):
    def test_mistyped_thread_number_is_not_read_as_a_gray(self):
        self.assertEqual(run("threads.py", "999")[0], 1)
        self.assertEqual(parse_color("#999"), (153, 153, 153))

    def test_bad_palettes(self):
        for data in (b"code,name,r,g,b\n1,a,300,0,0\n2,b,0,0,0\n", b"code,name,hex\n1,caf\xe9,#fff\n2,b,#000\n"):
            with self.assertRaises(PaletteError):
                load_palette(tmp("p.csv", data))
        code, r, err = make(fx("sprite.png"), "--palette", "nope.csv")
        self.assertEqual(code, 1)
        self.assertIn("nope.csv", r["error"])

    def test_own_palette_is_not_called_dmc_in_the_pdf(self):
        path = tmp("mine.csv", b"code,name,hex\nA1,White,#ffffff\nA2,Black,#000000\nA3,Red,#cc2222\n")
        code, r, err = make(fx("sprite.png"), "--palette", path)
        self.assertEqual(code, 0, err)
        text = pdf_text(r["files"]["pattern_pdf"])
        self.assertIn("mine.csv", text)
        self.assertNotIn("DMC", text)
        code, r, err = make(fx("sprite.png"))
        self.assertIn("DMC six-strand", pdf_text(r["files"]["pattern_pdf"]))

    def test_output_folder_that_is_a_file(self):
        code, out, err = run("pattern.py", fx("sprite.png"), "-o", tmp("out", b"x"))
        self.assertEqual(code, 1)
        self.assertIn("can't write", err)
        self.assertNotIn("Traceback", err)

    def test_long_title_fits_the_page(self):
        sizes = []
        real = pdfchart.Page.text

        def spy(self, x, y, s, size=10, bold=False, **kw):
            if s.startswith("WWWW"):
                sizes.append(x + pdfchart.text_width(s, size, bold))
            return real(self, x, y, s, size, bold, **kw)
        pdfchart.Page.text = spy
        try:
            pdfchart.build_pdf(os.path.join(tempfile.mkdtemp(), "a.pdf"), [[0] * 10] * 10, load_palette()[:1], [100],
                               ["circle"], {"title": "W" * 70, "paper": "letter", "palette": "x", "count": 14,
                                            "strands": 2, "chart": "color", "cell": 10.0, "fabric": (255, 255, 255)})
        finally:
            pdfchart.Page.text = real
        self.assertLessEqual(sizes[0], 612 - 35)


if __name__ == "__main__":
    unittest.main()
