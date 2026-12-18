"""The standard-library picture decoder against Pillow's decoding of the same files."""
import unittest

from helpers import fx, mae
import imgdecode as D


class Jpeg(unittest.TestCase):
    def check(self, name, limit):
        got = D.load_image(fx(name))
        ref = D.load_image(fx(name.replace(".jpg", "-ref.png")))
        self.assertLess(mae(got, ref), limit, name)
        return got

    def test_baseline_420(self):
        img = self.check("scene-baseline.jpg", 2.0)  # nearest chroma upsampling vs Pillow's smooth one
        self.assertEqual((img.width, img.height, img.scale), (200, 150, 1))

    def test_baseline_444(self):
        self.check("scene-444.jpg", 0.5)

    def test_progressive(self):
        self.assertEqual(self.check("scene-progressive.jpg", 2.0).format, "JPEG (progressive)")

    def test_restart_markers(self):
        self.check("scene-restart.jpg", 2.0)

    def test_grayscale(self):
        self.check("scene-gray.jpg", 0.5)

    def test_cmyk(self):
        img = self.check("scene-cmyk.jpg", 1.0)
        self.assertTrue(any("CMYK" in n for n in img.notes))

    def test_exif_rotation(self):
        img = D.load_image(fx("rotated-exif6.jpg"))
        self.assertEqual((img.width, img.height), (150, 200))
        self.assertEqual(img.source_size, (150, 200))
        self.assertTrue(any("EXIF" in n for n in img.notes))

    def test_big_photos_are_read_at_reduced_scale(self):
        for name in ("big-baseline.jpg", "big-progressive.jpg"):
            for need, scale in ((150, 8), (300, 4)):
                img = D.load_image(fx(name), need=need)
                self.assertEqual(img.scale, scale, name)
                self.assertEqual(img.source_size, (1600, 1200))
                ref = D.load_image(fx(name.replace(".jpg", f"-ref{scale}.png")))
                self.assertLess(mae(img, ref), 3.0, (name, scale))

    def test_truncated_file_still_gives_a_picture(self):
        img = D.load_image(fx("truncated.jpg"))
        self.assertEqual((img.width, img.height), (200, 150))


class OtherFormats(unittest.TestCase):
    def test_png_bmp_gif_match(self):
        ref = D.load_image(fx("scene.png"))
        self.assertEqual(mae(D.load_image(fx("scene.bmp")), ref), 0)
        self.assertLess(mae(D.load_image(fx("scene.gif")), ref), 8)  # GIF has 128 colors
        self.assertLess(mae(D.load_image(fx("scene-palette.png")), ref), 10)
        g = D.load_image(fx("scene-gray.png"))
        self.assertEqual(g.rgb[0::3], g.rgb[1::3])

    def test_png_alpha(self):
        img = D.load_image(fx("sprite.png"))
        self.assertIsNotNone(img.alpha)
        self.assertEqual(img.alpha[0], 0)
        self.assertEqual(img.alpha[12 * 24 + 12], 255)

    def test_png_roundtrip(self):
        import os
        import tempfile
        ref = D.load_image(fx("scene.png"))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.png")
            D.write_png(p, ref.width, ref.height, ref.rgb)
            self.assertEqual(D.load_image(p).rgb, ref.rgb)

    def test_png_written_without_filters_and_interlace_by_us(self):
        # an Adam7-interlaced PNG built by hand: 3 x 3 pixels, every pass present
        import struct
        import zlib
        px = [[(r * 80, c * 80, 50) for c in range(3)] for r in range(3)]
        passes = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
        raw = b""
        for x0, y0, dx, dy in passes:
            rows = [y for y in range(y0, 3, dy)]
            cols = [x for x in range(x0, 3, dx)]
            if not rows or not cols:
                continue
            for y in rows:
                raw += b"\x00" + bytes(v for x in cols for v in px[y][x])

        def chunk(t, b):
            return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
        data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 3, 3, 8, 2, 0, 0, 1))
                + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
        img = D.decode_png(data)
        for y in range(3):
            for x in range(3):
                o = 3 * (y * 3 + x)
                self.assertEqual(tuple(img.rgb[o:o + 3]), px[y][x])


class Refusals(unittest.TestCase):
    def test_not_a_picture(self):
        with self.assertRaises(D.ImageError) as e:
            D.load_image(fx("not-a-picture.jpg"))
        self.assertIn("isn't a picture", str(e.exception))

    def test_heic_without_converter_explains_how_to_convert(self):
        with self.assertRaises(D.ImageError) as e:
            D.load_image(fx("fake-heic.heic"), converters=False)
        self.assertIn("iPhone HEIC", str(e.exception))
        self.assertIn("JPG", str(e.exception))

    def test_missing_file(self):
        with self.assertRaises(D.ImageError):
            D.load_image(fx("nope.jpg"))


if __name__ == "__main__":
    unittest.main()
