"""Read pictures with the Python standard library only: JPEG (baseline and progressive), PNG, GIF, BMP
and PPM/PGM. Other formats (HEIC, WebP, TIFF, AVIF) are converted first with a tool the computer already
has (macOS `sips` or ImageMagick), when one is there.

Big photos are decoded at a reduced size straight from the JPEG data (1/2, 1/4 or 1/8 scale), which is
all a stitch chart needs and keeps a 12-megapixel phone photo to a few seconds.

    img = load_image("photo.jpg", need=400)   # long side of at least ~400 px is enough
    img.width, img.height, img.rgb (bytearray, 3 bytes per pixel), img.alpha (bytearray or None)
"""
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib


class ImageError(Exception):
    """The file isn't a picture we can read; the message says why in plain words."""


class Image:
    def __init__(self, width, height, rgb, alpha=None, fmt="", notes=None, source_size=None, scale=1):
        self.width, self.height = width, height
        self.rgb = rgb
        self.alpha = alpha
        self.format = fmt
        self.notes = notes or []
        self.source_size = source_size or (width, height)
        self.scale = scale


# ---------------------------------------------------------------- sniffing

def sniff(head):
    if head[:3] == b"\xff\xd8\xff":
        return "JPEG"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "PNG"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "GIF"
    if head[:2] == b"BM":
        return "BMP"
    if head[:2] in (b"P2", b"P3", b"P5", b"P6"):
        return "PPM"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "WEBP"
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in (b"qt  ", b"isom", b"iso2", b"mp41", b"mp42", b"M4V ", b"avc1", b"3gp4", b"3gp5"):
            return "VIDEO"
        if brand in (b"avif", b"avis"):
            return "AVIF"
        return "HEIC"
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return "TIFF"
    if head[:4] == b"%PDF":
        return "PDF"
    if head[:4] == b"8BPS":
        return "PSD"
    return None


NATIVE = ("JPEG", "PNG", "GIF", "BMP", "PPM")
EXTERNAL = ("HEIC", "WEBP", "TIFF", "AVIF", "PSD")


def load_image(path, need=0, converters=True):
    """Decode `path`. `need` is the long side (pixels) the caller wants at least; JPEGs bigger than that are
    decoded at 1/2, 1/4 or 1/8 scale. Raises ImageError with a plain-words reason."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        raise ImageError(f"can't open the file ({e.strerror or e})")
    if not data:
        raise ImageError("the file is empty")
    kind = sniff(data[:32])
    try:
        img = _decode(path, data, kind, need, converters)
    except (struct.error, LookupError, ValueError, TypeError, ArithmeticError):  # cut off or garbled inside
        raise ImageError("the file is damaged or incomplete; use the original, or open it in a photo app and save "
                         "it as a new JPG or PNG")
    if img.width < 1 or img.height < 1:
        raise ImageError("the picture has no pixels")
    return img


def _decode(path, data, kind, need, converters):
    if kind == "JPEG":
        img = decode_jpeg(data, need)
    elif kind == "PNG":
        img = decode_png(data)
    elif kind == "GIF":
        img = decode_gif(data)
    elif kind == "BMP":
        img = decode_bmp(data)
    elif kind == "PPM":
        img = decode_ppm(data)
    elif kind in EXTERNAL:
        img = _convert_external(path, kind, need, converters)
    elif kind == "PDF":
        raise ImageError("this is a PDF, not a picture. Export the page as a JPG or PNG first "
                         "(on a Mac: open it in Preview, File > Export, Format JPEG)")
    elif kind == "VIDEO":
        raise ImageError("this is a video, not a picture. Pause it on a good frame, take a screenshot and use that")
    else:
        raise ImageError("this isn't a picture file we recognise (JPG, PNG, GIF, BMP, HEIC or WebP)")
    return img


def _check_size(w, h, limit=60_000_000):
    """Refuse before allocating: a tiny damaged or hostile file can claim billions of pixels."""
    if w * h > limit:
        raise ImageError(f"the picture is {w} x {h} pixels, too big; save a smaller copy first")


def _convert_external(path, kind, need, converters):
    how = {"HEIC": "an iPhone HEIC photo", "WEBP": "a WebP picture", "TIFF": "a TIFF picture",
           "AVIF": "an AVIF picture", "PSD": "a Photoshop file"}[kind]
    tip = ("Save it as JPG or PNG first: on a Mac open it in Preview and choose File > Export > JPEG; on Windows "
           "open it in Photos or Paint and Save as JPG; on iPhone, share it to Files after setting Settings > "
           "Camera > Formats > Most Compatible")
    if not converters:
        raise ImageError(f"this is {how}, which needs converting first. {tip}")
    tmpdir = tempfile.mkdtemp(prefix="xstitch-")
    # HEIC goes through JPEG: sips keeps the rotation tag there (in a PNG it's lost and portrait photos come out
    # sideways), and big JPEGs are read at reduced size. The others can be transparent, so they need PNG.
    ext = "jpg" if kind == "HEIC" else "png"
    out = os.path.join(tmpdir, "converted." + ext)
    path = os.path.abspath(path)  # a name starting with "-" must not be read as an option
    cmds = []
    if sys.platform == "darwin" and shutil.which("sips"):
        cmds.append(["sips", "-s", "format", "jpeg" if ext == "jpg" else "png", path, "--out", out])
    for exe in ("magick", "convert"):
        if shutil.which(exe):
            cmds.append([exe, path + "[0]", "-auto-orient", out])
            break
    try:
        for cmd in cmds:
            try:
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120, check=True)
            except (OSError, subprocess.SubprocessError):
                continue
            if os.path.exists(out) and os.path.getsize(out) > 0:
                img = load_image(out, need)
                img.format = f"{kind} (converted with {os.path.basename(cmd[0])})"
                return img
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    if cmds:
        raise ImageError(f"this is {how}, but it couldn't be converted (the file may be damaged). {tip}")
    raise ImageError(f"this is {how}, and this computer has no converter for it. {tip}")


# ---------------------------------------------------------------- JPEG

ZIGZAG = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6,
          7, 14, 21, 28, 35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31,
          39, 46, 53, 60, 61, 54, 47, 55, 62, 63]


def _extend(v, s):
    return v - (1 << s) + 1 if s and v < (1 << (s - 1)) else v


class _Huff:
    """A Huffman table as 65536-entry lookups on the next 16 bits.
    raw[i] = (code length, symbol); dc[i] / ac[i] also fold in the value bits when they fit."""

    def __init__(self, counts, symbols):
        raw = [None] * 65536
        code, k = 0, 0
        self.codes = []
        for length in range(1, 17):
            for _ in range(counts[length - 1]):
                if k >= len(symbols):
                    raise ImageError("the JPEG has a damaged Huffman table")
                sym = symbols[k]
                k += 1
                if code >= (1 << length):
                    raise ImageError("the JPEG has a damaged Huffman table")
                self.codes.append((code, length, sym))
                base = code << (16 - length)
                entry = (length, sym)
                raw[base:base + (1 << (16 - length))] = [entry] * (1 << (16 - length))
                code += 1
            code <<= 1
        self.raw = raw
        self._dc = self._ac = None

    @property
    def dc(self):
        if self._dc is None:
            t = [None] * 65536
            for code, length, s in self.codes:
                base = code << (16 - length)
                n = 1 << (16 - length)
                if s == 0:
                    t[base:base + n] = [(length, 0, 0)] * n
                elif length + s <= 16:
                    sh = 16 - length - s
                    m = (1 << s) - 1
                    t[base:base + n] = [(length + s, _extend((j >> sh) & m, s), 0) for j in range(n)]
                else:
                    t[base:base + n] = [(length, 0, s)] * n
            self._dc = t
        return self._dc

    @property
    def ac(self):
        if self._ac is None:
            t = [None] * 65536
            for code, length, sym in self.codes:
                base = code << (16 - length)
                n = 1 << (16 - length)
                r, s = sym >> 4, sym & 15
                if s == 0:
                    t[base:base + n] = [(length, 64 if r != 15 else 15, 0, 0)] * n  # EOB / ZRL
                elif length + s <= 16:
                    sh = 16 - length - s
                    m = (1 << s) - 1
                    t[base:base + n] = [(length + s, r, _extend((j >> sh) & m, s), 0) for j in range(n)]
                else:
                    t[base:base + n] = [(length, r, 0, s)] * n
            self._ac = t
        return self._ac


def _scan_end(data, pos):
    """Index of the marker that ends the entropy-coded data starting at pos."""
    n = len(data)
    while True:
        i = data.find(b"\xff", pos)
        if i < 0 or i + 1 >= n:
            return n
        nb = data[i + 1]
        if nb == 0 or 0xD0 <= nb <= 0xD7 or nb == 0xFF:
            pos = i + 1 if nb == 0xFF else i + 2
            continue
        return i


_RST = re.compile(rb"\xff[\xd0-\xd7]")


def _chunks(seg):
    out = []
    for c in _RST.split(seg):
        c = c.replace(b"\xff\x00", b"\xff")
        out.append((c + b"\x00" * 8, len(c) * 8))
    return out


def _exif_orientation(app1):
    if not app1.startswith(b"Exif\x00\x00"):
        return 1
    t = app1[6:]
    if len(t) < 8:
        return 1
    e = "<" if t[:2] == b"II" else ">"
    try:
        off = struct.unpack(e + "I", t[4:8])[0]
        cnt = struct.unpack(e + "H", t[off:off + 2])[0]
        for i in range(cnt):
            p = off + 2 + 12 * i
            tag, typ = struct.unpack(e + "HH", t[p:p + 4])
            if tag == 0x0112:
                v = struct.unpack(e + "H", t[p + 8:p + 10])[0]
                return v if 1 <= v <= 8 else 1
    except (struct.error, IndexError):
        return 1
    return 1


def decode_jpeg(data, need=0):
    pos = 2
    n = len(data)
    qt = {}
    hts = {}
    frame = None
    comps = []
    ri = 0
    adobe = None
    orientation = 1
    progressive = False
    scale = 1
    eob_state = {}
    cut_rows = 1 << 30
    detail_cut = False
    notes = []
    while pos < n:
        if data[pos] != 0xFF:
            nxt = data.find(b"\xff", pos)
            if nxt < 0:
                break
            pos = nxt
            continue
        marker = data[pos + 1] if pos + 1 < n else 0xD9
        pos += 2
        if marker == 0xFF:
            pos -= 1
            continue
        if marker == 0xD9:
            break
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            continue
        if pos + 2 > n:
            break
        seglen = struct.unpack(">H", data[pos:pos + 2])[0]
        seg = data[pos + 2:pos + seglen]
        pos += seglen
        if marker == 0xE1 and orientation == 1:
            orientation = _exif_orientation(seg)
        elif marker == 0xEE and seg[:5] == b"Adobe" and len(seg) >= 12:
            adobe = seg[11]
        elif marker == 0xDB:
            i = 0
            while i < len(seg):
                pq, tq = seg[i] >> 4, seg[i] & 15
                i += 1
                if pq:
                    vals = struct.unpack(">64H", seg[i:i + 128])
                    i += 128
                else:
                    vals = tuple(seg[i:i + 64])
                    i += 64
                q = [0] * 64
                for k in range(64):
                    q[ZIGZAG[k]] = vals[k]
                qt[tq] = q
        elif marker == 0xC4:
            i = 0
            while i + 17 <= len(seg):
                tc, th = seg[i] >> 4, seg[i] & 15
                counts = list(seg[i + 1:i + 17])
                total = sum(counts)
                syms = list(seg[i + 17:i + 17 + total])
                hts[(tc, th)] = _Huff(counts, syms)
                i += 17 + total
        elif marker == 0xDD:
            ri = struct.unpack(">H", seg[:2])[0]
        elif marker in (0xC0, 0xC1, 0xC2):
            progressive = marker == 0xC2
            prec, H, W, nc = struct.unpack(">BHHB", seg[:6])
            if prec != 8:
                raise ImageError(f"this is a {prec}-bit JPEG (medical or scientific); save it as a normal JPG or PNG")
            if H == 0:
                raise ImageError("the JPEG doesn't say its height (DNL files aren't supported)")
            _check_size(W, H, 250_000_000)  # 200 MP phone photos are fine: they're read at reduced size
            comps = []
            for c in range(nc):
                cid, hv, tq = seg[6 + 3 * c:9 + 3 * c]
                comps.append({"id": cid, "h": max(1, hv >> 4), "v": max(1, hv & 15), "tq": tq, "pred": 0})
            hmax = max(c["h"] for c in comps)
            vmax = max(c["v"] for c in comps)
            mcux = -(-W // (8 * hmax))
            mcuy = -(-H // (8 * vmax))
            for c in comps:
                c["bw"] = mcux * c["h"]
                c["bh"] = mcuy * c["v"]
                c["bwn"] = -(-(-(-W * c["h"] // hmax)) // 8)
                c["bhn"] = -(-(-(-H * c["v"] // vmax)) // 8)
            frame = (W, H, hmax, vmax, mcux, mcuy)
            long_side = max(W, H)
            for s in (8, 4, 2):
                if need and long_side // s >= need:
                    scale = s
                    break
            for c in comps:
                c["coef"] = [0 if scale == 8 else None] * (c["bw"] * c["bh"])
        elif marker in (0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            kind = "arithmetic-coded" if marker >= 0xC9 else "lossless or hierarchical"
            raise ImageError(f"this is a rare {kind} JPEG; open it in any photo app and save it as a normal JPG")
        elif marker == 0xDA:
            if frame is None:
                raise ImageError("the JPEG is damaged (picture data before the header)")
            ns = seg[0]
            scomps = []
            for i in range(ns):
                cid, t = seg[1 + 2 * i], seg[2 + 2 * i]
                c = next((c for c in comps if c["id"] == cid), None)
                if c is None:
                    raise ImageError("the JPEG is damaged (unknown color channel)")
                scomps.append((c, t >> 4, t & 15))
            Ss, Se, Ah, Al = seg[1 + 2 * ns], seg[2 + 2 * ns], seg[3 + 2 * ns] >> 4, seg[3 + 2 * ns] & 15
            end = _scan_end(data, pos)
            body = data[pos:end]
            pos = end
            if progressive and scale == 8 and Ss > 0:
                continue  # 1/8 scale needs only the DC values
            if progressive and scale != 8 and Ss > 0 and Ss >= _needed_k(scale):
                continue  # only fine detail we don't need at this scale
            eob_state["ui"] = 0
            eob_state["cut"] = False
            try:
                _decode_scan(body, frame, scomps, hts, ri, progressive, Ss, Se, Ah, Al, scale, eob_state)
            except (IndexError, TypeError):
                eob_state["cut"] = True
            if eob_state["cut"] and (not progressive or (Ss == 0 and Ah == 0)):
                ui = eob_state["ui"]
                if len(scomps) == 1:
                    c = scomps[0][0]
                    rows = (ui // max(1, c["bwn"])) * 8 * vmax // c["v"]
                else:
                    rows = (ui // mcux) * 8 * vmax
                cut_rows = min(cut_rows, rows)
            elif eob_state["cut"]:
                detail_cut = True
    if frame is None:
        raise ImageError("the JPEG is damaged or incomplete (no picture header)")
    W, H, hmax, vmax, mcux, mcuy = frame
    for c in comps:
        if c["tq"] not in qt:
            raise ImageError("the JPEG is missing a quantization table")
    img = _jpeg_pixels(frame, comps, qt, scale, adobe)
    if cut_rows < H:
        keep = -(-cut_rows // scale)
        if img.alpha is None:
            img.alpha = bytearray(b"\xff" * (img.width * img.height))
        img.alpha[keep * img.width:] = bytes(len(img.alpha) - keep * img.width)
        pct = round(100 * (H - cut_rows) / H)
        notes.append(f"the JPEG file is cut off (incomplete download or copy?): the bottom {pct}% of the picture "
                     "is missing and is left unstitched; use the complete file if you have it")
    elif detail_cut:
        notes.append("the end of the JPEG file is missing, so part of the picture has less detail")
    if orientation != 1:
        img = _orient(img, orientation)
        notes.append(f"turned upright using the photo's EXIF orientation ({orientation})")
    img.notes = notes + img.notes
    img.source_size = (W, H) if orientation < 5 else (H, W)
    img.scale = scale
    img.format = "JPEG (progressive)" if progressive else "JPEG"
    return img


def _needed_k(scale):
    """Smallest zigzag index we can ignore at this scale (all coefs with u,v < 8/scale come before it)."""
    nn = 8 // scale
    need = [k for k in range(64) if ZIGZAG[k] % 8 < nn and ZIGZAG[k] // 8 < nn]
    return max(need) + 1


def _decode_scan(body, frame, scomps, hts, ri, progressive, Ss, Se, Ah, Al, scale, st):
    W, H, hmax, vmax, mcux, mcuy = frame
    chunks = _chunks(body)
    single = len(scomps) == 1
    if single:
        c0 = scomps[0][0]
        units = [(bx, by) for by in range(c0["bhn"]) for bx in range(c0["bwn"])]
    else:
        units = [(mx, my) for my in range(mcuy) for mx in range(mcux)]
    total = len(units)
    interval = ri if ri else total
    for c, _, _ in scomps:
        c["pred"] = 0
    dc_only = scale == 8
    kneed = _needed_k(scale) if scale != 1 else 64
    p1 = 1 << Al
    m1 = -1 << Al
    ui = 0
    check_end = not progressive or Ss == 0  # AC scans can code many blocks in zero bits (EOB runs)
    for d, lim in chunks:
        if ui >= total:
            break
        p = 0
        for c, _, _ in scomps:
            c["pred"] = 0
        eobrun = 0
        stop = min(total, ui + interval)
        while ui < stop:
            if check_end and p >= lim:  # ran out of data: the file is cut off
                st["ui"] = ui
                st["cut"] = True
                return
            st["ui"] = ui
            ux, uy = units[ui]
            ui += 1
            if single:
                blocks = ((c0, scomps[0][1], scomps[0][2], uy * c0["bw"] + ux),)
            else:
                blocks = []
                for c, td, ta in scomps:
                    for v in range(c["v"]):
                        row = (uy * c["v"] + v) * c["bw"] + ux * c["h"]
                        for h in range(c["h"]):
                            blocks.append((c, td, ta, row + h))
            for c, td, ta, bi in blocks:
                coef = c["coef"]
                if not progressive:
                    dct = hts[(0, td)].dc
                    b = p >> 3
                    ln, diff, pend = dct[((d[b] << 16 | d[b + 1] << 8 | d[b + 2]) >> (8 - (p & 7))) & 0xFFFF]
                    p += ln
                    if pend:
                        b = p >> 3
                        v = ((d[b] << 24 | d[b + 1] << 16 | d[b + 2] << 8 | d[b + 3]) >> (32 - (p & 7) - pend)) \
                            & ((1 << pend) - 1)
                        p += pend
                        diff = _extend(v, pend)
                    c["pred"] += diff
                    act = hts[(1, ta)].ac
                    if dc_only:
                        coef[bi] = c["pred"]
                        k = 1
                        while k < 64:
                            b = p >> 3
                            ln, run, val, pend = act[((d[b] << 16 | d[b + 1] << 8 | d[b + 2]) >> (8 - (p & 7)))
                                                     & 0xFFFF]
                            p += ln + pend
                            k += run + 1
                    else:
                        blk = [0] * kneed
                        blk[0] = c["pred"]
                        k = 1
                        while k < 64:
                            b = p >> 3
                            ln, run, val, pend = act[((d[b] << 16 | d[b + 1] << 8 | d[b + 2]) >> (8 - (p & 7)))
                                                     & 0xFFFF]
                            p += ln
                            if run == 64:
                                break
                            k += run
                            if pend:
                                b = p >> 3
                                v = ((d[b] << 24 | d[b + 1] << 16 | d[b + 2] << 8 | d[b + 3])
                                     >> (32 - (p & 7) - pend)) & ((1 << pend) - 1)
                                p += pend
                                val = _extend(v, pend)
                            if k < kneed:
                                blk[k] = val
                            k += 1
                        if kneed == 64:  # full size: natural order like progressive blocks
                            nat = [0] * 64
                            for kk, x in enumerate(blk):
                                if x:
                                    nat[ZIGZAG[kk]] = x
                            blk = nat
                        coef[bi] = blk
                    continue
                # ---- progressive
                if Ss == 0:
                    if Ah == 0:
                        dct = hts[(0, td)].dc
                        b = p >> 3
                        ln, diff, pend = dct[((d[b] << 16 | d[b + 1] << 8 | d[b + 2]) >> (8 - (p & 7))) & 0xFFFF]
                        p += ln
                        if pend:
                            b = p >> 3
                            v = ((d[b] << 24 | d[b + 1] << 16 | d[b + 2] << 8 | d[b + 3]) >> (32 - (p & 7) - pend)) \
                                & ((1 << pend) - 1)
                            p += pend
                            diff = _extend(v, pend)
                        c["pred"] += diff
                        val = c["pred"] << Al
                        if dc_only:
                            coef[bi] = val
                        else:
                            blk = coef[bi]
                            if blk is None:
                                blk = coef[bi] = [0] * 64
                            blk[0] = val
                    else:
                        b = p >> 3
                        bit = (d[b] >> (7 - (p & 7))) & 1
                        p += 1
                        if bit:
                            if dc_only:
                                coef[bi] |= p1
                            else:
                                blk = coef[bi]
                                if blk is None:
                                    blk = coef[bi] = [0] * 64
                                blk[0] |= p1
                    continue
                blk = coef[bi]
                if blk is None:
                    blk = coef[bi] = [0] * 64
                raw = hts[(1, ta)].raw
                if Ah == 0:
                    if eobrun > 0:
                        eobrun -= 1
                        continue
                    k = Ss
                    while k <= Se:
                        b = p >> 3
                        ln, sym = raw[((d[b] << 16 | d[b + 1] << 8 | d[b + 2]) >> (8 - (p & 7))) & 0xFFFF]
                        p += ln
                        r, s = sym >> 4, sym & 15
                        if s == 0:
                            if r < 15:
                                eobrun = (1 << r) - 1
                                if r:
                                    b = p >> 3
                                    eobrun += ((d[b] << 24 | d[b + 1] << 16 | d[b + 2] << 8 | d[b + 3])
                                               >> (32 - (p & 7) - r)) & ((1 << r) - 1)
                                    p += r
                                break
                            k += 16
                            continue
                        k += r
                        b = p >> 3
                        v = ((d[b] << 24 | d[b + 1] << 16 | d[b + 2] << 8 | d[b + 3]) >> (32 - (p & 7) - s)) \
                            & ((1 << s) - 1)
                        p += s
                        if k < 64:
                            blk[ZIGZAG[k]] = _extend(v, s) * p1
                        k += 1
                else:
                    k = Ss
                    if eobrun <= 0:
                        while k <= Se:
                            b = p >> 3
                            ln, sym = raw[((d[b] << 16 | d[b + 1] << 8 | d[b + 2]) >> (8 - (p & 7))) & 0xFFFF]
                            p += ln
                            r, s = sym >> 4, sym & 15
                            if s:
                                b = p >> 3
                                bit = (d[b] >> (7 - (p & 7))) & 1
                                p += 1
                                s = p1 if bit else m1
                            elif r != 15:
                                eobrun = 1 << r
                                if r:
                                    b = p >> 3
                                    eobrun += ((d[b] << 24 | d[b + 1] << 16 | d[b + 2] << 8 | d[b + 3])
                                               >> (32 - (p & 7) - r)) & ((1 << r) - 1)
                                    p += r
                                break
                            while k <= Se:
                                z = ZIGZAG[k]
                                cv = blk[z]
                                if cv != 0:
                                    b = p >> 3
                                    bit = (d[b] >> (7 - (p & 7))) & 1
                                    p += 1
                                    if bit and (cv & p1) == 0:
                                        blk[z] = cv + p1 if cv >= 0 else cv + m1
                                else:
                                    r -= 1
                                    if r < 0:
                                        break
                                k += 1
                            if s and k <= Se:
                                blk[ZIGZAG[k]] = s
                            k += 1
                    if eobrun > 0:
                        while k <= Se:
                            z = ZIGZAG[k]
                            cv = blk[z]
                            if cv != 0:
                                b = p >> 3
                                bit = (d[b] >> (7 - (p & 7))) & 1
                                p += 1
                                if bit and (cv & p1) == 0:
                                    blk[z] = cv + p1 if cv >= 0 else cv + m1
                            k += 1
                        eobrun -= 1
    if ui < total:  # cut off exactly at a restart marker: whole intervals are missing
        st["ui"] = ui
        st["cut"] = True


def _jpeg_pixels(frame, comps, qt, scale, adobe):
    W, H, hmax, vmax, mcux, mcuy = frame
    nn = 8 // scale
    ow, oh = -(-W // scale), -(-H // scale)
    planes = []
    if nn > 1:
        # libjpeg's scaled IDCT: the 8-point normalisation evaluated at nn points (DC -> F0/8)
        basis = [[((1 / math.sqrt(2)) if u == 0 else 1.0) / 2 * math.cos((2 * x + 1) * u * math.pi / (2 * nn))
                  for u in range(nn)] for x in range(nn)]
    for c in comps:
        q = qt[c["tq"]]
        bw, bh = c["bw"], c["bh"]
        pw = bw * nn
        plane = bytearray(pw * bh * nn)
        coef = c["coef"]
        if nn == 1:
            q0 = q[0]
            for i, dc in enumerate(coef):
                v = int(dc * q0 / 8 + 128.5) if dc is not None else 128
                plane[i] = 0 if v < 0 else 255 if v > 255 else v
        else:
            for bi, blk in enumerate(coef):
                by, bx = divmod(bi, bw)
                if blk is None:
                    vals = [128] * (nn * nn)
                else:
                    F = [[0.0] * nn for _ in range(nn)]
                    if len(blk) == 64:  # natural order (progressive)
                        for v in range(nn):
                            row = v * 8
                            for u in range(nn):
                                x = blk[row + u]
                                if x:
                                    F[v][u] = x * q[row + u]
                    else:  # zigzag order, truncated (baseline)
                        for k, x in enumerate(blk):
                            if x:
                                z = ZIGZAG[k]
                                v, u = divmod(z, 8)
                                if u < nn and v < nn:
                                    F[v][u] = x * q[z]
                    # rows: for each v, out over x
                    tmp = []
                    for v in range(nn):
                        Fv = F[v]
                        if not any(Fv):
                            tmp.append(None)
                            continue
                        tmp.append([sum(basis[x][u] * Fv[u] for u in range(nn) if Fv[u]) for x in range(nn)])
                    vals = []
                    for y in range(nn):
                        by_ = basis[y]
                        for x in range(nn):
                            s = 0.0
                            for v in range(nn):
                                t = tmp[v]
                                if t is not None:
                                    s += by_[v] * t[x]
                            vals.append(s)
                    vals = [int(s + 128.5) if s > -128.5 else 0 for s in vals]
                base = by * nn * pw + bx * nn
                for y in range(nn):
                    rowv = vals[y * nn:(y + 1) * nn]
                    plane[base + y * pw:base + y * pw + nn] = bytes(0 if v < 0 else 255 if v > 255 else v
                                                                     for v in rowv)
        planes.append((plane, pw, c["h"], c["v"]))
    # sample each plane at output pixels
    nc = len(comps)
    out = bytearray(ow * oh * 3)
    samp = []
    for plane, pw, h, v in planes:
        xs = [x * h // hmax for x in range(ow)]
        samp.append((plane, pw, xs, v))
    if nc == 1:
        plane, pw, xs, v = samp[0]
        for y in range(oh):
            row = plane[(y * v // vmax) * pw:]
            line = bytes(row[x] for x in xs) if xs != list(range(ow)) else bytes(row[:ow])
            o = y * ow * 3
            out[o:o + ow * 3:3] = line
            out[o + 1:o + ow * 3:3] = line
            out[o + 2:o + ow * 3:3] = line
        return Image(ow, oh, out)
    if nc not in (3, 4):
        raise ImageError(f"the JPEG has {nc} color channels, which isn't a normal photo")
    transform = adobe if adobe is not None else (1 if nc == 3 else 2)
    if nc == 3 and adobe is None and [c["id"] for c in comps] == [82, 71, 66]:
        transform = 0  # 'R','G','B' ids
    crr = [int(1.402 * (i - 128) * 65536) for i in range(256)]
    cbg = [int(-0.344136 * (i - 128) * 65536) for i in range(256)]
    crg = [int(-0.714136 * (i - 128) * 65536) for i in range(256)]
    cbb = [int(1.772 * (i - 128) * 65536) for i in range(256)]
    for y in range(oh):
        rows = []
        for plane, pw, xs, v in samp:
            r0 = (y * v // vmax) * pw
            rows.append([plane[r0 + x] for x in xs])
        o = y * ow * 3
        if nc == 3:
            A, B, C = rows
            if transform == 0:
                out[o:o + ow * 3:3] = bytes(A)
                out[o + 1:o + ow * 3:3] = bytes(B)
                out[o + 2:o + ow * 3:3] = bytes(C)
                continue
            line = bytearray(ow * 3)
            for x in range(ow):
                Yv = A[x] << 16
                cb, cr = B[x], C[x]
                r = (Yv + crr[cr] + 32768) >> 16
                g = (Yv + cbg[cb] + crg[cr] + 32768) >> 16
                b = (Yv + cbb[cb] + 32768) >> 16
                line[3 * x] = 0 if r < 0 else 255 if r > 255 else r
                line[3 * x + 1] = 0 if g < 0 else 255 if g > 255 else g
                line[3 * x + 2] = 0 if b < 0 else 255 if b > 255 else b
            out[o:o + ow * 3] = line
        else:
            A, B, C, K = rows
            line = bytearray(ow * 3)
            for x in range(ow):
                if transform == 2:  # YCCK
                    Yv = A[x] << 16
                    cb, cr = B[x], C[x]
                    r = 255 - ((Yv + crr[cr] + 32768) >> 16)
                    g = 255 - ((Yv + cbg[cb] + crg[cr] + 32768) >> 16)
                    b = 255 - ((Yv + cbb[cb] + 32768) >> 16)
                    cc = 0 if r < 0 else 255 if r > 255 else r
                    mm = 0 if g < 0 else 255 if g > 255 else g
                    yy = 0 if b < 0 else 255 if b > 255 else b
                else:
                    cc, mm, yy = A[x], B[x], C[x]
                k = K[x]
                # Adobe CMYK JPEGs store inverted values: 255 = no ink
                line[3 * x] = cc * k // 255
                line[3 * x + 1] = mm * k // 255
                line[3 * x + 2] = yy * k // 255
            out[o:o + ow * 3] = line
    img = Image(ow, oh, out)
    if nc == 4:
        img.notes.append("CMYK print JPEG: colors were converted to screen colors and may look a little off")
    return img


def _orient(img, o):
    w, h, src, a = img.width, img.height, img.rgb, img.alpha
    swap = o >= 5
    nw, nh = (h, w) if swap else (w, h)
    out = bytearray(nw * nh * 3)
    aout = bytearray(nw * nh) if a is not None else None
    for y in range(h):
        for x in range(w):
            if o == 2:
                nx, ny = w - 1 - x, y
            elif o == 3:
                nx, ny = w - 1 - x, h - 1 - y
            elif o == 4:
                nx, ny = x, h - 1 - y
            elif o == 5:
                nx, ny = y, x
            elif o == 6:
                nx, ny = h - 1 - y, x
            elif o == 7:
                nx, ny = h - 1 - y, w - 1 - x
            else:  # 8
                nx, ny = y, w - 1 - x
            si = (y * w + x)
            di = (ny * nw + nx)
            out[3 * di:3 * di + 3] = src[3 * si:3 * si + 3]
            if aout is not None:
                aout[di] = a[si]
    img2 = Image(nw, nh, out, aout, img.format, img.notes, img.source_size, img.scale)
    return img2


# ---------------------------------------------------------------- PNG

def _unfilter(raw, width, height, bpp_bits, channels):
    """Undo PNG row filters. Returns list of row bytes."""
    stride = (width * bpp_bits + 7) // 8
    bpp = max(1, bpp_bits // 8)
    rows = []
    prev = bytearray(stride)
    i = 0
    for _ in range(height):
        if i >= len(raw):
            raise ImageError("the PNG is cut off (incomplete download?)")
        ft = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        if len(line) < stride:
            line.extend(b"\x00" * (stride - len(line)))
        i += 1 + stride
        if ft == 1:
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 255
        elif ft == 2:
            line = bytearray((a + b) & 255 for a, b in zip(line, prev))
        elif ft == 3:
            for x in range(stride):
                left = line[x - bpp] if x >= bpp else 0
                line[x] = (line[x] + ((left + prev[x]) >> 1)) & 255
        elif ft == 4:
            for x in range(stride):
                if x >= bpp:
                    a, c = line[x - bpp], prev[x - bpp]
                else:
                    a = c = 0
                b = prev[x]
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[x] = (line[x] + pr) & 255
        elif ft != 0:
            raise ImageError("the PNG is damaged (unknown row filter)")
        rows.append(line)
        prev = line
    return rows, i


def _samples(row, width, depth, nsamp):
    if depth == 8:
        return row
    if depth == 16:
        return row[0::2]  # high bytes
    out = bytearray(width * nsamp)
    per = 8 // depth
    mask = (1 << depth) - 1
    for i in range(width * nsamp):
        byte = row[i // per]
        shift = 8 - depth * (i % per + 1)
        out[i] = (byte >> shift) & mask
    return out


def decode_png(data):
    pos = 8
    ihdr = None
    plte = None
    trns = None
    idat = []
    n = len(data)
    while pos + 8 <= n:
        ln, typ = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body[:13])
        elif typ == b"PLTE":
            plte = body
        elif typ == b"tRNS":
            trns = body
        elif typ == b"IDAT":
            idat.append(body)
        elif typ == b"IEND":
            break
    if ihdr is None:
        raise ImageError("the PNG is damaged (no header)")
    W, H, depth, ctype, _, _, interlace = ihdr
    _check_size(W, H)
    nsamp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if nsamp is None:
        raise ImageError("the PNG has an unknown color type")
    bits = depth * nsamp
    try:  # never unpack more than the pixels need (plus filter bytes and interlace padding)
        raw = zlib.decompressobj().decompress(b"".join(idat), W * H * bits // 8 + 4 * (H + 8))
    except zlib.error:
        raise ImageError("the PNG data is damaged")
    rgb = bytearray(W * H * 3)
    alpha = None
    has_alpha = ctype in (4, 6) or trns is not None
    if has_alpha:
        alpha = bytearray(b"\xff" * (W * H))
    maxv = (1 << depth) - 1 if depth < 8 else 255

    def put(x, y, s, i):
        o = y * W + x
        if ctype == 3:
            idx = s[i]
            if plte is None or 3 * idx + 2 >= len(plte):
                r = g = b = 0
            else:
                r, g, b = plte[3 * idx:3 * idx + 3]
            rgb[3 * o:3 * o + 3] = bytes((r, g, b))
            if trns is not None and idx < len(trns):
                alpha[o] = trns[idx]
        elif ctype in (0, 4):
            v = s[i * nsamp] * 255 // maxv
            rgb[3 * o:3 * o + 3] = bytes((v, v, v))
            if ctype == 4:
                alpha[o] = s[i * nsamp + 1]
            elif trns is not None and len(trns) >= 2:
                if s[i] == (struct.unpack(">H", trns[:2])[0] >> (8 if depth == 16 else 0)):
                    alpha[o] = 0
        else:
            rgb[3 * o:3 * o + 3] = s[i * nsamp:i * nsamp + 3]
            if ctype == 6:
                alpha[o] = s[i * nsamp + 3]

    if not interlace:
        rows, _ = _unfilter(raw, W, H, bits, nsamp)
        for y, row in enumerate(rows):
            s = _samples(row, W, depth, nsamp)
            if ctype == 2 and trns is None:
                rgb[y * W * 3:(y + 1) * W * 3] = bytes(s[:W * 3])
            elif ctype == 6:
                o = y * W
                rgb[3 * o:3 * o + 3 * W:3] = s[0:4 * W:4]
                rgb[3 * o + 1:3 * o + 3 * W:3] = s[1:4 * W:4]
                rgb[3 * o + 2:3 * o + 3 * W:3] = s[2:4 * W:4]
                alpha[o:o + W] = s[3:4 * W:4]
            else:
                for x in range(W):
                    put(x, y, s, x)
    else:
        passes = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
        off = 0
        for x0, y0, dx, dy in passes:
            pw = (W - x0 + dx - 1) // dx if W > x0 else 0
            ph = (H - y0 + dy - 1) // dy if H > y0 else 0
            if pw == 0 or ph == 0:
                continue
            rows, used = _unfilter(raw[off:], pw, ph, bits, nsamp)
            off += used
            for j, row in enumerate(rows):
                s = _samples(row, pw, depth, nsamp)
                for i in range(pw):
                    put(x0 + i * dx, y0 + j * dy, s, i)
    if ctype == 2 and trns is not None and len(trns) >= 6:
        tr = struct.unpack(">HHH", trns[:6])
        if depth == 16:
            tr = tuple(v >> 8 for v in tr)
        key = bytes(tr)
        for o in range(W * H):
            if rgb[3 * o:3 * o + 3] == key:
                alpha[o] = 0
    if alpha is not None and min(alpha) == 255:
        alpha = None
    return Image(W, H, rgb, alpha, "PNG")


# ---------------------------------------------------------------- GIF

def _lzw(data, min_size, npix):
    clear = 1 << min_size
    eoi = clear + 1
    size = min_size + 1
    dic = [bytes((i,)) for i in range(clear)] + [b"", b""]
    out = bytearray()
    prev = None
    acc = nbits = pos = 0
    while len(out) < npix:
        while nbits < size and pos < len(data):
            acc |= data[pos] << nbits
            nbits += 8
            pos += 1
        if nbits < size:
            break
        code = acc & ((1 << size) - 1)
        acc >>= size
        nbits -= size
        if code == clear:
            size = min_size + 1
            dic = dic[:clear + 2]
            prev = None
            continue
        if code == eoi:
            break
        if prev is None:
            if code >= len(dic):
                break
            entry = dic[code]
            out += entry
            prev = entry
            continue
        if code < len(dic):
            entry = dic[code]
            dic.append(prev + entry[:1])
        elif code == len(dic):
            entry = prev + prev[:1]
            dic.append(entry)
        else:
            break
        out += entry
        prev = entry
        if len(dic) == (1 << size) and size < 12:
            size += 1
    return out


def decode_gif(data):
    W, H, flags, _, _ = struct.unpack("<HHBBB", data[6:13])
    _check_size(W, H)
    pos = 13
    gct = None
    if flags & 0x80:
        n = 3 << ((flags & 7) + 1)
        gct = data[pos:pos + n]
        pos += n
    transparent = None
    while pos < len(data):
        b = data[pos]
        if b == 0x21:
            label = data[pos + 1]
            pos += 2
            if label == 0xF9 and data[pos] >= 4:
                if data[pos + 1] & 1:
                    transparent = data[pos + 4]
            while data[pos]:
                pos += data[pos] + 1
            pos += 1
        elif b == 0x2C:
            x0, y0, w, h, f = struct.unpack("<HHHHB", data[pos + 1:pos + 10])
            _check_size(w, h)
            pos += 10
            ct = gct
            if f & 0x80:
                n = 3 << ((f & 7) + 1)
                ct = data[pos:pos + n]
                pos += n
            min_size = data[pos]
            if not 1 <= min_size <= 8:
                raise ImageError("the GIF is damaged")
            pos += 1
            buf = bytearray()
            while pos < len(data) and data[pos]:
                buf += data[pos + 1:pos + 1 + data[pos]]
                pos += data[pos] + 1
            idx = _lzw(bytes(buf), min_size, w * h)
            if f & 0x40:  # interlaced
                order = list(range(0, h, 8)) + list(range(4, h, 8)) + list(range(2, h, 4)) + list(range(1, h, 2))
            else:
                order = list(range(h))
            rgb = bytearray(b"\xff" * (W * H * 3))
            alpha = bytearray(W * H)
            if ct is None:
                ct = bytes(range(256)) * 3
            ct += bytes(768 - len(ct))  # color numbers past the end of a short table are black
            for j, yy in enumerate(order):
                for i in range(w):
                    k = j * w + i
                    if k >= len(idx):
                        break
                    c = idx[k]
                    X, Y = x0 + i, y0 + yy
                    if X >= W or Y >= H or c == transparent:
                        continue
                    o = Y * W + X
                    rgb[3 * o:3 * o + 3] = ct[3 * c:3 * c + 3]
                    alpha[o] = 255
            img = Image(W, H, rgb, alpha if min(alpha) < 255 else None, "GIF")
            if b"NETSCAPE2.0" in data[:pos] or data.count(b"\x21\xf9\x04") > 1:
                img.notes.append("animated GIF: the first frame was used")
            if len(idx) < w * h:
                img.notes.append("the GIF file is cut off: the missing part is left unstitched; use the complete file "
                                 "if you have it")
            return img
        elif b == 0x3B:
            break
        else:
            break
    raise ImageError("the GIF has no picture in it")


# ---------------------------------------------------------------- BMP

def decode_bmp(data):
    off = struct.unpack("<I", data[10:14])[0]
    hsize = struct.unpack("<I", data[14:18])[0]
    if hsize == 12:
        W, H, _, bpp = struct.unpack("<HHHH", data[18:26])
        comp = 0
        pal_entry = 3
    else:
        W, H, _, bpp, comp = struct.unpack("<iiHHI", data[18:34])
        pal_entry = 4
    if comp not in (0, 3):
        raise ImageError("this BMP is compressed (RLE); open it in Paint and save it as PNG")
    flip = H > 0
    H = abs(H)
    _check_size(W, H)
    green_bits = 5
    if comp == 3:  # the file says which bits hold red, green and blue
        masks = struct.unpack("<III", data[54:66])
        if bpp == 16 and masks == (0xF800, 0x7E0, 0x1F):
            green_bits = 6
        elif masks != ((0x7C00, 0x3E0, 0x1F) if bpp == 16 else (0xFF0000, 0xFF00, 0xFF)):
            raise ImageError("this BMP has an unusual color layout; open it in Paint and save it as PNG")
    ncol = 0
    if bpp <= 8:
        ncol = struct.unpack("<I", data[46:50])[0] if hsize >= 40 else 0
        ncol = ncol or (1 << bpp)
    pal = data[14 + hsize:14 + hsize + ncol * pal_entry]
    stride = ((W * bpp + 31) // 32) * 4
    rgb = bytearray(W * H * 3)
    alpha = None
    if bpp == 32:
        alpha = bytearray(W * H)
    for y in range(H):
        sy = H - 1 - y if flip else y
        row = data[off + sy * stride:off + (sy + 1) * stride]
        o = y * W * 3
        if bpp == 24:
            rgb[o:o + 3 * W:3] = row[2:3 * W:3]
            rgb[o + 1:o + 3 * W:3] = row[1:3 * W:3]
            rgb[o + 2:o + 3 * W:3] = row[0:3 * W:3]
        elif bpp == 32:
            rgb[o:o + 3 * W:3] = row[2:4 * W:4]
            rgb[o + 1:o + 3 * W:3] = row[1:4 * W:4]
            rgb[o + 2:o + 3 * W:3] = row[0:4 * W:4]
            alpha[y * W:(y + 1) * W] = row[3:4 * W:4]
        elif bpp in (1, 4, 8):
            s = _samples(row, W, bpp, 1)
            for x in range(W):
                i = s[x] * pal_entry
                rgb[o + 3 * x:o + 3 * x + 3] = bytes((pal[i + 2], pal[i + 1], pal[i])) if i + 2 < len(pal) else b"\0\0\0"
        elif bpp == 16:
            for x in range(W):
                v = row[2 * x] | row[2 * x + 1] << 8
                gmax = (1 << green_bits) - 1
                r, g, b = (v >> (5 + green_bits)) & 31, (v >> 5) & gmax, v & 31
                rgb[o + 3 * x:o + 3 * x + 3] = bytes((r * 255 // 31, g * 255 // gmax, b * 255 // 31))
        else:
            raise ImageError(f"this BMP uses {bpp} bits per pixel, which isn't supported")
    if alpha is not None and (max(alpha) == 0 or min(alpha) == 255):
        alpha = None
    return Image(W, H, rgb, alpha, "BMP")


# ---------------------------------------------------------------- PPM / PGM

def decode_ppm(data):
    m = re.match(rb"(P[2356])\s+(?:#[^\n]*\s+)*(\d+)\s+(?:#[^\n]*\s+)*(\d+)\s+(?:#[^\n]*\s+)*(\d+)\s", data)
    if not m:
        raise ImageError("the PPM/PGM header is damaged")
    kind, W, H, maxv = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
    _check_size(W, H)
    body = data[m.end():]
    ch = 3 if kind in (b"P3", b"P6") else 1
    if kind in (b"P2", b"P3"):
        vals = [int(v) * 255 // maxv for v in body.split()[:W * H * ch]]
    elif maxv > 255:
        vals = [struct.unpack(">H", body[i:i + 2])[0] * 255 // maxv for i in range(0, W * H * ch * 2, 2)]
    else:
        vals = body[:W * H * ch]
        if maxv != 255:
            vals = [v * 255 // maxv for v in vals]
    vals = bytes(vals)
    if len(vals) < W * H * ch:
        raise ImageError("the PPM/PGM file is cut off")
    if ch == 1:
        rgb = bytearray(W * H * 3)
        rgb[0::3] = vals
        rgb[1::3] = vals
        rgb[2::3] = vals
    else:
        rgb = bytearray(vals)
    return Image(W, H, rgb, None, "PPM")


# ---------------------------------------------------------------- PNG writer

def write_png(path, width, height, rgb, alpha=None):
    def chunk(t, b):
        return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xFFFFFFFF)
    if alpha is None:
        stride = width * 3
        raw = b"".join(b"\x00" + bytes(rgb[y * stride:(y + 1) * stride]) for y in range(height))
        ctype = 2
    else:
        rows = []
        for y in range(height):
            line = bytearray(width * 4)
            line[0::4] = rgb[y * width * 3:(y + 1) * width * 3:3]
            line[1::4] = rgb[y * width * 3 + 1:(y + 1) * width * 3:3]
            line[2::4] = rgb[y * width * 3 + 2:(y + 1) * width * 3:3]
            line[3::4] = alpha[y * width:(y + 1) * width]
            rows.append(b"\x00" + bytes(line))
        raw = b"".join(rows)
        ctype = 6
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, ctype, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
