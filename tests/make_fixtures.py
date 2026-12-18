"""Regenerate the test pictures (needs Pillow; the skill itself doesn't). Run from the repo root:

    python3 tests/make_fixtures.py

Every picture is drawn here (no outside photos), so the fixtures are MIT like the rest of the repo.
Each JPEG has a -ref.png next to it: Pillow's own decoding, which the tests compare ours against.
"""
import os
import random

from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def scene(w, h, seed=1):
    """A photo-like picture: sky gradient, sun, hills, a house, soft blur and grain."""
    rnd = random.Random(seed)
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            t = y / h
            px[x, y] = (int(90 + 120 * t), int(150 + 70 * t), int(235 - 40 * t))
    d = ImageDraw.Draw(im)
    s = w / 200
    d.ellipse((140 * s, 15 * s, 175 * s, 50 * s), fill=(255, 214, 60))
    d.polygon([(0, h), (0, 0.62 * h), (0.35 * w, 0.48 * h), (0.7 * w, 0.66 * h), (w, 0.55 * h), (w, h)],
              fill=(70, 140, 60))
    d.rectangle((40 * s, 0.55 * h, 85 * s, 0.8 * h), fill=(200, 60, 50))
    d.polygon([(35 * s, 0.55 * h), (62 * s, 0.4 * h), (90 * s, 0.55 * h)], fill=(110, 60, 40))
    d.rectangle((55 * s, 0.66 * h, 68 * s, 0.8 * h), fill=(60, 40, 30))
    im = im.filter(ImageFilter.GaussianBlur(max(1, s * 0.6)))
    px = im.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            n = rnd.randint(-6, 6)
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    small = scene(200, 150)
    big = scene(1600, 1200, seed=2)
    jobs = {
        "scene-baseline.jpg": (small, dict(quality=90)),
        "scene-444.jpg": (small, dict(quality=92, subsampling=0)),
        "scene-progressive.jpg": (small, dict(quality=90, progressive=True)),
        "scene-restart.jpg": (small, dict(quality=90, restart_marker_blocks=5)),
        "scene-gray.jpg": (small.convert("L"), dict(quality=90)),
        "scene-cmyk.jpg": (small.convert("CMYK"), dict(quality=92)),
        "big-baseline.jpg": (big, dict(quality=88)),
        "big-progressive.jpg": (big, dict(quality=88, progressive=True)),
    }
    for name, (im, kw) in jobs.items():
        path = os.path.join(OUT, name)
        im.save(path, **kw)
        ref = Image.open(path).convert("RGB")
        if name.startswith("big"):  # big ones are read at 1/8 and 1/4 size; keep small references
            ref.reduce(8).save(path.replace(".jpg", "-ref8.png"))
            ref.reduce(4).save(path.replace(".jpg", "-ref4.png"))
        else:
            ref.save(path.replace(".jpg", "-ref.png"))
    ex = Image.Exif()
    ex[0x0112] = 6
    small.save(os.path.join(OUT, "rotated-exif6.jpg"), quality=90, exif=ex)
    small.save(os.path.join(OUT, "scene.png"))
    small.convert("P", palette=Image.ADAPTIVE, colors=64).save(os.path.join(OUT, "scene-palette.png"))
    small.convert("L").save(os.path.join(OUT, "scene-gray.png"))
    small.save(os.path.join(OUT, "scene.bmp"))
    small.convert("P", palette=Image.ADAPTIVE, colors=128).save(os.path.join(OUT, "scene.gif"))
    # sprite: pixel art with transparency
    sp = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(sp)
    d.ellipse((2, 2, 21, 21), fill=(220, 30, 40, 255))
    d.rectangle((9, 9, 14, 14), fill=(255, 220, 0, 255))
    d.point((5, 16), fill=(20, 40, 200, 255))
    sp.save(os.path.join(OUT, "sprite.png"))
    # logo on a white background (for --background)
    lg = Image.new("RGB", (300, 200), (255, 255, 255))
    d = ImageDraw.Draw(lg)
    d.ellipse((60, 30, 240, 170), fill=(30, 90, 170))
    d.rectangle((120, 80, 180, 120), fill=(250, 200, 40))
    lg.save(os.path.join(OUT, "logo-white-bg.jpg"), quality=85)
    # not pictures
    with open(os.path.join(OUT, "not-a-picture.jpg"), "wb") as f:
        f.write(b"this is just text pretending to be a photo\n")
    with open(os.path.join(OUT, "fake-heic.heic"), "wb") as f:
        f.write(b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + b"\x00" * 64)
    with open(os.path.join(OUT, "truncated.jpg"), "wb") as f:
        f.write(open(os.path.join(OUT, "scene-baseline.jpg"), "rb").read()[:3000])


if __name__ == "__main__":
    main()
