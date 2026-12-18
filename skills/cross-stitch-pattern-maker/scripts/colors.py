"""Thread palettes and color math (standard library only).

Colors are compared in CIE Lab: CIEDE2000 when picking which threads to use, plain Lab distance when
assigning thousands of stitches (fast, and close enough once the few threads are chosen).
"""
import csv
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PALETTES = {"dmc": os.path.join(HERE, "palettes", "dmc.csv")}
PALETTE_NAMES = {"dmc": "DMC six-strand embroidery floss"}

_LIN = [((c / 255) / 12.92) if c <= 10 else (((c / 255) + 0.055) / 1.055) ** 2.4 for c in range(256)]


def _f(t):
    return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116


def rgb_to_lab(rgb):
    r, g, b = _LIN[rgb[0]], _LIN[rgb[1]], _LIN[rgb[2]]
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883
    fx, fy, fz = _f(x), _f(y), _f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def lab_to_rgb(lab):
    L, a, b = lab
    fy = (L + 16) / 116
    fx, fz = fy + a / 500, fy - b / 200

    def inv(t):
        return t ** 3 if t ** 3 > 216 / 24389 else (116 * t - 16) / (24389 / 27)
    x, y, z = inv(fx) * 0.95047, inv(fy), inv(fz) * 1.08883
    r = 3.2404542 * x - 1.5371385 * y - 0.4985314 * z
    g = -0.9692660 * x + 1.8760108 * y + 0.0415560 * z
    bb = 0.0556434 * x - 0.2040259 * y + 1.0572252 * z

    def enc(c):
        c = max(0.0, min(1.0, c))
        c = 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
        return int(round(c * 255))
    return (enc(r), enc(g), enc(bb))


def de76(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def de2000(lab1, lab2):
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    C1 = math.hypot(a1, b1)
    C2 = math.hypot(a2, b2)
    Cb = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360
    dLp = L2 - L1
    dCp = C2p - C1p
    if C1p * C2p == 0:
        dhp = 0
    elif abs(h2p - h1p) <= 180:
        dhp = h2p - h1p
    elif h2p - h1p > 180:
        dhp = h2p - h1p - 360
    else:
        dhp = h2p - h1p + 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2))
    Lbp = (L1 + L2) / 2
    Cbp = (C1p + C2p) / 2
    if C1p * C2p == 0:
        hbp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hbp = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        hbp = (h1p + h2p + 360) / 2
    else:
        hbp = (h1p + h2p - 360) / 2
    T = (1 - 0.17 * math.cos(math.radians(hbp - 30)) + 0.24 * math.cos(math.radians(2 * hbp))
         + 0.32 * math.cos(math.radians(3 * hbp + 6)) - 0.20 * math.cos(math.radians(4 * hbp - 63)))
    dtheta = 30 * math.exp(-(((hbp - 275) / 25) ** 2))
    Rc = 2 * math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / math.sqrt(20 + (Lbp - 50) ** 2)
    Sc = 1 + 0.045 * Cbp
    Sh = 1 + 0.015 * Cbp * T
    Rt = -math.sin(math.radians(2 * dtheta)) * Rc
    return math.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


class Thread:
    __slots__ = ("code", "name", "rgb", "lab")

    def __init__(self, code, name, rgb):
        self.code, self.name, self.rgb = code, name, tuple(rgb)
        self.lab = rgb_to_lab(self.rgb)

    @property
    def hex(self):
        return "#%02X%02X%02X" % self.rgb

    def __repr__(self):
        return f"Thread({self.code!r}, {self.name!r}, {self.hex})"


class PaletteError(Exception):
    pass


def parse_color(text):
    """'#a0522d', 'a0522d', 'rgb(160,82,45)', '160,82,45' or a CSS basic name -> (r, g, b)."""
    t = text.strip().lower()
    names = {"white": (255, 255, 255), "black": (0, 0, 0), "red": (255, 0, 0), "green": (0, 128, 0),
             "blue": (0, 0, 255), "yellow": (255, 255, 0), "gray": (128, 128, 128), "grey": (128, 128, 128),
             "cream": (255, 253, 208), "ivory": (255, 255, 240), "navy": (0, 0, 128), "pink": (255, 192, 203),
             "brown": (139, 69, 19), "orange": (255, 165, 0), "purple": (128, 0, 128)}
    if t in names:
        return names[t]
    m = re.fullmatch(r"#?([0-9a-f]{6})", t)
    if m:
        h = m.group(1)
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    m = re.fullmatch(r"#?([0-9a-f]{3})", t)
    if m:
        h = m.group(1)
        return tuple(int(c * 2, 16) for c in h)
    m = re.fullmatch(r"(?:rgb\()?\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*\)?", t)
    if m and all(int(v) <= 255 for v in m.groups()):
        return tuple(int(v) for v in m.groups())
    raise ValueError(f"not a color: {text!r} (use #RRGGBB, like #A0522D, or 160,82,45)")


def load_palette(spec="dmc"):
    """Load a palette by name ('dmc') or from a CSV file with columns code,name,hex (or code,name,r,g,b)."""
    path = PALETTES.get(spec.lower(), spec)
    if not os.path.exists(path):
        raise PaletteError(f"no palette {spec!r}: use dmc or a CSV file with code,name,hex columns")
    threads = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if not rows:
        raise PaletteError(f"{path} is empty")
    head = [h.strip().lower() for h in rows[0]]
    has_head = "code" in head or "hex" in head or "name" in head
    body = rows[1:] if has_head else rows
    if not has_head:
        head = ["code", "name", "hex"]
    ix = {h: i for i, h in enumerate(head)}
    for n, row in enumerate(body, 2 if has_head else 1):
        if not row or not any(c.strip() for c in row):
            continue
        if ix.get("discontinued") is not None and len(row) > ix["discontinued"] \
                and row[ix["discontinued"]].strip().lower() in ("true", "yes", "1"):
            continue
        code = row[ix["code"]].strip() if "code" in ix and ix["code"] < len(row) else str(n)
        name = " ".join(row[ix["name"]].split()) if "name" in ix and ix["name"] < len(row) else ""
        try:
            if "r" in ix and "g" in ix and "b" in ix and len(row) > max(ix["r"], ix["g"], ix["b"]) \
                    and row[ix["r"]].strip():
                rgb = (int(row[ix["r"]]), int(row[ix["g"]]), int(row[ix["b"]]))
            else:
                rgb = parse_color(row[ix["hex"]])
        except (ValueError, KeyError, IndexError):
            raise PaletteError(f"{os.path.basename(path)} line {n}: can't read the color")
        threads.append(Thread(code, name, rgb))
    if len(threads) < 2:
        raise PaletteError(f"{os.path.basename(path)} has fewer than 2 colors")
    return threads


def nearest(threads, lab, n=1, metric=de2000):
    scored = sorted(threads, key=lambda t: metric(lab, t.lab))
    return scored[:n]


def find_code(threads, code):
    c = str(code).strip().lower()
    for t in threads:
        if t.code.lower() == c:
            return t
    return None


def luminance(rgb):
    return 0.2126 * _LIN[rgb[0]] + 0.7152 * _LIN[rgb[1]] + 0.0722 * _LIN[rgb[2]]
