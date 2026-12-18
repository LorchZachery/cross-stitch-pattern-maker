"""Write the printable pattern PDF (standard library only): a cover with a preview and sizes, the thread key,
and the symbol chart split over pages with 10-stitch grid lines, row and column numbers and center marks.

Uses only the PDF base fonts (Helvetica), so nothing is embedded and every PDF reader shows it the same.
"""
import math
import zlib

from patternkit import SHAPES, text_on, COUNTS, skeins_needed

PAPER = {"letter": (612, 792), "a4": (595.28, 841.89)}

_W = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278] + [556] * 10 + \
     [278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722,
      778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500,
      556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500,
      500, 500, 334, 260, 334, 584]


def text_width(s, size, bold=False):
    w = 0
    for ch in s:
        o = ord(ch)
        w += _W[o - 32] if 32 <= o <= 126 else 556
    return w * size / 1000 * (1.06 if bold else 1.0)


def _esc(s):
    b = s.encode("cp1252", "replace")
    return b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def _n(v):
    return ("%.2f" % v).rstrip("0").rstrip(".")


class Page:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.ops = []
        self.images = []

    def raw(self, s):
        self.ops.append(s if isinstance(s, bytes) else s.encode("latin-1"))

    def color(self, rgb, stroke=False):
        r, g, b = (c / 255 for c in rgb)
        self.raw(f"{_n(r)} {_n(g)} {_n(b)} {'RG' if stroke else 'rg'}")

    def rect(self, x, y, w, h, fill=None, stroke=None, lw=0.5):
        if fill is not None:
            self.color(fill)
        if stroke is not None:
            self.color(stroke, True)
            self.raw(f"{_n(lw)} w")
        op = "B" if fill is not None and stroke is not None else "f" if fill is not None else "S"
        self.raw(f"{_n(x)} {_n(y)} {_n(w)} {_n(h)} re {op}")

    def line(self, x1, y1, x2, y2, lw=0.5, rgb=(0, 0, 0)):
        self.color(rgb, True)
        self.raw(f"{_n(lw)} w {_n(x1)} {_n(y1)} m {_n(x2)} {_n(y2)} l S")

    def text(self, x, y, s, size=10, bold=False, rgb=(0, 0, 0), align="left"):
        if align != "left":
            w = text_width(s, size, bold)
            x -= w if align == "right" else w / 2
        self.color(rgb)
        self.raw(b"BT /" + (b"F2" if bold else b"F1") + f" {_n(size)} Tf {_n(x)} {_n(y)} Td (".encode()
                 + _esc(s) + b") Tj ET")

    def image(self, name, x, y, w, h):
        self.images.append(name)
        self.raw(f"q {_n(w)} 0 0 {_n(h)} {_n(x)} {_n(y)} cm /{name} Do Q")

    def symbol(self, sym, cx, cy, size, rgb):
        """Draw a chart symbol centered at (cx, cy); size is the cell size."""
        if sym in SHAPES:
            self._shape(sym, cx, cy, size * 0.62, rgb)
        else:
            fs = size * 0.78
            w = text_width(sym, fs)
            self.text(cx - w / 2, cy - fs * 0.35, sym, fs, False, rgb)

    def _shape(self, sym, cx, cy, s, rgb):
        r = s / 2
        if sym.endswith("-dot"):
            self._shape(sym[:-4], cx, cy, s, rgb)
            self.raw(f"{_n(cx - s * 0.12)} {_n(cy - s * 0.12)} {_n(s * 0.24)} {_n(s * 0.24)} re f")
            return
        filled = sym.endswith("-filled")
        base = sym[:-7] if filled else sym
        self.color(rgb)
        self.color(rgb, True)
        self.raw(f"{_n(max(0.45, s * 0.09))} w 1 J 1 j")
        if base == "circle":
            k = 0.5523 * r
            p = (f"{_n(cx + r)} {_n(cy)} m {_n(cx + r)} {_n(cy + k)} {_n(cx + k)} {_n(cy + r)} {_n(cx)} {_n(cy + r)} c "
                 f"{_n(cx - k)} {_n(cy + r)} {_n(cx - r)} {_n(cy + k)} {_n(cx - r)} {_n(cy)} c "
                 f"{_n(cx - r)} {_n(cy - k)} {_n(cx - k)} {_n(cy - r)} {_n(cx)} {_n(cy - r)} c "
                 f"{_n(cx + k)} {_n(cy - r)} {_n(cx + r)} {_n(cy - k)} {_n(cx + r)} {_n(cy)} c h")
        elif base == "square":
            q = r * 0.85
            p = f"{_n(cx - q)} {_n(cy - q)} {_n(2 * q)} {_n(2 * q)} re"
        elif base in ("triangle-up", "triangle-down"):
            d = 1 if base == "triangle-up" else -1
            p = (f"{_n(cx)} {_n(cy + d * r)} m {_n(cx - r)} {_n(cy - d * r * 0.8)} l "
                 f"{_n(cx + r)} {_n(cy - d * r * 0.8)} l h")
        elif base == "diamond":
            p = (f"{_n(cx)} {_n(cy + r)} m {_n(cx + r * 0.8)} {_n(cy)} l {_n(cx)} {_n(cy - r)} l "
                 f"{_n(cx - r * 0.8)} {_n(cy)} l h")
        elif base == "star":
            pts = []
            for i in range(10):
                ang = math.pi / 2 + i * math.pi / 5
                rr = r if i % 2 == 0 else r * 0.45
                pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
            p = f"{_n(pts[0][0])} {_n(pts[0][1])} m " + " ".join(f"{_n(x)} {_n(y)} l" for x, y in pts[1:]) + " h"
        elif base == "plus":
            self.raw(f"{_n(cx - r)} {_n(cy)} m {_n(cx + r)} {_n(cy)} l {_n(cx)} {_n(cy - r)} m {_n(cx)} {_n(cy + r)} l S")
            return
        elif base == "cross":
            q = r * 0.8
            self.raw(f"{_n(cx - q)} {_n(cy - q)} m {_n(cx + q)} {_n(cy + q)} l {_n(cx - q)} {_n(cy + q)} m "
                     f"{_n(cx + q)} {_n(cy - q)} l S")
            return
        else:
            return
        self.raw(p + (" f" if filled else " S"))


class PDF:
    def __init__(self, paper="letter", title=""):
        self.pw, self.ph = PAPER[paper]
        self.pages = []
        self.images = {}
        self.title = title

    def new_page(self):
        p = Page(self.pw, self.ph)
        self.pages.append(p)
        return p

    def add_image(self, name, width, height, rgb):
        self.images[name] = (width, height, bytes(rgb))

    def save(self, path):
        objs = []

        def add(b):
            objs.append(b)
            return len(objs)
        cat = add(None)
        pages_id = add(None)
        f1 = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        f2 = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        img_ids = {}
        for name, (w, h, data) in self.images.items():
            comp = zlib.compress(data, 9)
            img_ids[name] = add(f"<< /Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace /DeviceRGB "
                                f"/BitsPerComponent 8 /Interpolate false /Filter /FlateDecode /Length {len(comp)} >>"
                                .encode() + b"\nstream\n" + comp + b"\nendstream")
        kids = []
        for p in self.pages:
            content = zlib.compress(b"\n".join(p.ops), 6)
            cid = add(f"<< /Length {len(content)} /Filter /FlateDecode >>".encode() + b"\nstream\n" + content
                      + b"\nendstream")
            xo = " ".join(f"/{n} {img_ids[n]} 0 R" for n in sorted(set(p.images)))
            res = f"<< /Font << /F1 {f1} 0 R /F2 {f2} 0 R >>" + (f" /XObject << {xo} >>" if xo else "") + " >>"
            kids.append(add(f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {_n(self.pw)} {_n(self.ph)}] "
                            f"/Resources {res} /Contents {cid} 0 R >>".encode()))
        objs[pages_id - 1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>" \
            .encode()
        objs[cat - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode()
        info = add(b"<< /Title (" + _esc(self.title) + b") /Producer (Cross Stitch Pattern Maker, lorchlabs.com) >>")
        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offs = []
        for i, b in enumerate(objs, 1):
            offs.append(len(out))
            out += f"{i} 0 obj\n".encode() + b + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
        for o in offs:
            out += f"{o:010d} 00000 n \n".encode()
        out += f"trailer\n<< /Size {len(objs) + 1} /Root {cat} 0 R /Info {info} 0 R >>\nstartxref\n{xref}\n%%EOF\n" \
            .encode()
        with open(path, "wb") as f:
            f.write(out)


# ---------------------------------------------------------------- the pattern document

def chart_pages(gw, gh, pw, ph, cell, margin=36):
    """Columns and rows of stitches per page (multiples of 10 where they fit)."""
    usable_w = pw - 2 * margin - 2 * 22
    usable_h = ph - 2 * margin - 2 * 22 - 22
    cols = max(10, int(usable_w // cell))
    rows = max(10, int(usable_h // cell))
    if cols >= 20:
        cols -= cols % 10
    if rows >= 20:
        rows -= rows % 10
    cols, rows = min(cols, gw), min(rows, gh)
    nx = -(-gw // cols)
    ny = -(-gh // rows)
    # spread the stitches evenly over the pages (120 wide on 50-wide pages: 40 + 40 + 40, not 50 + 50 + 20),
    # keeping page edges on the 10-stitch lines where possible
    for n, cap, total, which in ((nx, cols, gw, "c"), (ny, rows, gh, "r")):
        even = -(-total // n)
        even10 = -(-even // 10) * 10
        per = even10 if even10 <= cap and -(-total // even10) == n else even
        if which == "c":
            cols = per
        else:
            rows = per
    return cols, rows, nx, ny


def build_pdf(path, grid, threads, counts, symbols, opts):
    """opts: title, paper, count, strands, chart ('color' or 'bw'), cell (pt), fabric (rgb), source, notes."""
    gh = len(grid)
    gw = len(grid[0])
    pdf = PDF(opts.get("paper", "letter"), opts.get("title", "Cross stitch pattern"))
    pw, ph = pdf.pw, pdf.ph
    m = 36
    count = opts.get("count", 14)
    strands = opts.get("strands", 2)
    cell = opts.get("cell", 10.0)
    color_chart = opts.get("chart", "color") == "color"
    fabric = opts.get("fabric", (255, 255, 255))
    cols, rows, nx, ny = chart_pages(gw, gh, pw, ph, cell, m)
    n_key_pages = -(-len(threads) // 38)
    total_pages = 1 + n_key_pages + nx * ny
    total_stitches = sum(counts)
    footer = "Made with the free Cross Stitch Pattern Maker skill - lorchlabs.com"

    def foot(p, n):
        p.text(m, 20, footer, 7, rgb=(120, 120, 120))
        p.text(pw - m, 20, f"Page {n} of {total_pages}", 7, rgb=(120, 120, 120), align="right")

    # preview image (1 pixel per stitch)
    img = bytearray(gw * gh * 3)
    for j, row in enumerate(grid):
        for i, v in enumerate(row):
            o = 3 * (j * gw + i)
            img[o:o + 3] = bytes(threads[v].rgb if v >= 0 else fabric)
    pdf.add_image("Prev", gw, gh, img)

    # ---- cover
    p = pdf.new_page()
    title = opts.get("title") or "Cross stitch pattern"
    p.text(m, ph - m - 18, title[:70], 20, bold=True)
    sub = f"{gw} x {gh} stitches  -  {len(threads)} colors  -  {total_stitches:,} stitches"
    p.text(m, ph - m - 38, sub, 11, rgb=(60, 60, 60))
    box_w, box_h = pw - 2 * m, ph * 0.42
    sc = min(box_w / gw, box_h / gh)
    iw, ih = gw * sc, gh * sc
    ix, iy = m + (box_w - iw) / 2, ph - m - 52 - ih
    p.rect(ix - 0.5, iy - 0.5, iw + 1, ih + 1, stroke=(180, 180, 180), lw=0.5)
    p.image("Prev", ix, iy, iw, ih)
    y = iy - 26
    p.text(m, y, "Finished size", 12, bold=True)
    y -= 16
    head = ["Fabric", "Design size", "Cut fabric (3 in / 7.5 cm extra each side)"]
    xs = [m, m + 120, m + 280]
    for x, h in zip(xs, head):
        p.text(x, y, h, 8.5, bold=True, rgb=(80, 80, 80))
    y -= 13
    rows_sz = sorted(set(COUNTS) | {count})
    for c in rows_sz:
        wi, hi = gw / c, gh / c
        mark = c == count
        label = f"{c}-count" + ("  (chosen)" if mark else "")
        p.text(xs[0], y, label, 9, bold=mark)
        p.text(xs[1], y, f"{wi:.1f} x {hi:.1f} in  ({wi * 2.54:.1f} x {hi * 2.54:.1f} cm)", 9, bold=mark)
        p.text(xs[2], y, f"{wi + 6:.1f} x {hi + 6:.1f} in  ({wi * 2.54 + 15:.0f} x {hi * 2.54 + 15:.0f} cm)", 9,
               bold=mark)
        y -= 12
    y -= 10
    p.text(m, y, "How to use this pattern", 12, bold=True)
    y -= 14
    tips = [
        f"Each square on the chart is one cross stitch. Use {strands} strand{'s' if strands != 1 else ''} of floss "
        f"on {count}-count fabric.",
        "Bold lines mark every 10 stitches; the arrows on the chart edges point to the center row and column.",
        "Start in the middle of the fabric at the center of the chart, or count in from a corner.",
        "Blank squares are not stitched (the fabric shows). Thread numbers are DMC floss color numbers.",
        "Screen and printer colors differ from real floss: check the threads against a real color card.",
    ]
    if opts.get("notes"):
        tips += opts["notes"][:3]
    for t in tips:
        for ln in _wrap(t, 9, pw - 2 * m - 10):
            p.text(m + 8, y, ln, 9)
            y -= 11.5
        y -= 2
    # page map
    if nx * ny > 1 and y > m + 60:
        y -= 6
        p.text(m, y, "Chart pages", 12, bold=True)
        y -= 8
        avail_h = y - m - 20
        s = min((pw - 2 * m) / nx, avail_h / ny, 46)
        for b in range(ny):
            for a in range(nx):
                x0 = m + a * s
                y0 = y - (b + 1) * s
                p.rect(x0, y0, s, s, fill=(245, 245, 245), stroke=(120, 120, 120), lw=0.6)
                n = 2 + n_key_pages + b * nx + a
                p.text(x0 + s / 2, y0 + s / 2 - 3, str(n), min(10, s * 0.35), align="center")
    foot(p, 1)

    # ---- key
    page_no = 1
    per = 38
    for k in range(n_key_pages):
        page_no += 1
        p = pdf.new_page()
        p.text(m, ph - m - 16, "Thread key" + (f" (continued)" if k else ""), 16, bold=True)
        p.text(m, ph - m - 32, f"{len(threads)} colors, DMC six-strand floss numbers. "
                               f"Skeins assume {strands} strand{'s' if strands != 1 else ''} on {count}-count "
                               f"(about {_spk(count, strands):,} stitches per skein).", 9, rgb=(60, 60, 60))
        y = ph - m - 56
        cx = [m, m + 40, m + 100, m + 330, m + 410]
        for x, h in zip(cx, ["Symbol", "Number", "Color name", "Stitches", "Skeins"]):
            p.text(x, y, h, 9, bold=True)
        y -= 6
        p.line(m, y, pw - m, y, 0.6, (120, 120, 120))
        y -= 15
        for idx in range(k * per, min(len(threads), (k + 1) * per)):
            t = threads[idx]
            sz = 13
            if color_chart:
                p.rect(cx[0] + 4, y - 3, sz, sz, fill=t.rgb, stroke=(60, 60, 60), lw=0.4)
                p.symbol(symbols[idx], cx[0] + 4 + sz / 2, y - 3 + sz / 2, sz, text_on(t.rgb))
            else:
                p.rect(cx[0] + 4, y - 3, sz, sz, stroke=(60, 60, 60), lw=0.4)
                p.symbol(symbols[idx], cx[0] + 4 + sz / 2, y - 3 + sz / 2, sz, (0, 0, 0))
                p.rect(cx[0] + 22, y - 3, 8, sz, fill=t.rgb, stroke=(60, 60, 60), lw=0.3)
            p.text(cx[1], y, t.code, 10, bold=True)
            p.text(cx[2], y, t.name[:38], 10)
            p.text(cx[3] + 40, y, f"{counts[idx]:,}", 10, align="right")
            p.text(cx[4] + 25, y, str(skeins_needed(counts[idx], count, strands)), 10, align="right")
            y -= 17
        if k == n_key_pages - 1:
            tot = sum(skeins_needed(c, count, strands) for c in counts)
            p.line(m, y + 10, pw - m, y + 10, 0.6, (120, 120, 120))
            p.text(cx[2], y - 4, "Total", 10, bold=True)
            p.text(cx[3] + 40, y - 4, f"{total_stitches:,}", 10, bold=True, align="right")
            p.text(cx[4] + 25, y - 4, str(tot), 10, bold=True, align="right")
        foot(p, page_no)

    # ---- chart pages
    lab = 22
    for b in range(ny):
        for a in range(nx):
            page_no += 1
            p = pdf.new_page()
            c0, r0 = a * cols, b * rows
            c1, r1 = min(gw, c0 + cols), min(gh, r0 + rows)
            ncol, nrow = c1 - c0, r1 - r0
            gx = m + lab
            gy_top = ph - m - 22 - lab
            p.text(m, ph - m - 12, f"Chart {a + 1 + b * nx} of {nx * ny}:  columns {c0 + 1}-{c1},  rows {r0 + 1}-{r1}",
                   10, bold=True)
            p.text(pw - m, ph - m - 12, f"{title[:40]}", 8, rgb=(110, 110, 110), align="right")
            # cells
            if color_chart:
                for j in range(nrow):
                    row = grid[r0 + j]
                    y = gy_top - (j + 1) * cell
                    i = 0
                    while i < ncol:
                        v = row[c0 + i]
                        run = 1
                        while i + run < ncol and row[c0 + i + run] == v:
                            run += 1
                        if v >= 0:
                            p.rect(gx + i * cell, y, run * cell, cell, fill=threads[v].rgb)
                        i += run
            for j in range(nrow):
                row = grid[r0 + j]
                cy = gy_top - (j + 0.5) * cell
                for i in range(ncol):
                    v = row[c0 + i]
                    if v >= 0:
                        rgb = text_on(threads[v].rgb) if color_chart else (0, 0, 0)
                        p.symbol(symbols[v], gx + (i + 0.5) * cell, cy, cell, rgb)
            # grid lines
            gw_pt, gh_pt = ncol * cell, nrow * cell
            for i in range(ncol + 1):
                col = c0 + i
                bold = col % 10 == 0 or i in (0, ncol)
                p.line(gx + i * cell, gy_top, gx + i * cell, gy_top - gh_pt, 1.1 if bold else 0.25,
                       (0, 0, 0) if bold else (150, 150, 150))
                if col % 10 == 0 and col:
                    p.text(gx + i * cell, gy_top + 3, str(col), 7, align="center")
                    p.text(gx + i * cell, gy_top - gh_pt - 10, str(col), 7, align="center")
            for j in range(nrow + 1):
                rw = r0 + j
                bold = rw % 10 == 0 or j in (0, nrow)
                p.line(gx, gy_top - j * cell, gx + gw_pt, gy_top - j * cell, 1.1 if bold else 0.25,
                       (0, 0, 0) if bold else (150, 150, 150))
                if rw % 10 == 0 and rw:
                    p.text(gx - 4, gy_top - j * cell - 2.5, str(rw), 7, align="right")
                    p.text(gx + gw_pt + 3, gy_top - j * cell - 2.5, str(rw), 7)
            # center arrows
            mc, mr = gw / 2, gh / 2
            if c0 <= mc <= c1:
                x = gx + (mc - c0) * cell
                _arrow(p, x, gy_top + 17, "down")
                _arrow(p, x, gy_top - gh_pt - 19, "up")
            if r0 <= mr <= r1:
                yy = gy_top - (mr - r0) * cell
                _arrow(p, gx - 19, yy, "right")
                _arrow(p, gx + gw_pt + 22, yy, "left")
            foot(p, page_no)
    pdf.save(path)
    return {"pages": len(pdf.pages), "chart_pages": nx * ny, "key_pages": n_key_pages, "columns_per_page": cols, "rows_per_page": rows}


def _spk(count, strands):
    from patternkit import stitches_per_skein
    return stitches_per_skein(count, strands)


def _arrow(p, x, y, d):
    s = 4.5
    p.color((200, 30, 30))
    if d == "down":
        pts = (x - s, y + s, x + s, y + s, x, y - s)
    elif d == "up":
        pts = (x - s, y - s, x + s, y - s, x, y + s)
    elif d == "right":
        pts = (x - s, y + s, x - s, y - s, x + s, y)
    else:
        pts = (x + s, y + s, x + s, y - s, x - s, y)
    p.raw(f"{_n(pts[0])} {_n(pts[1])} m {_n(pts[2])} {_n(pts[3])} l {_n(pts[4])} {_n(pts[5])} l h f")


def _wrap(text, size, width):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_width(t, size) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines
