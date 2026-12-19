"""Turn a decoded picture into a stitch grid: resize to the stitch count, pick thread colors, clean up
stray single stitches, leave the background blank, and count thread.

A grid is a list of rows; each cell is an index into the chosen thread list, or -1 for "not stitched".
"""
import math
import random

from colors import de2000, de76, rgb_to_lab, luminance

COUNTS = (11, 14, 16, 18, 22)
SKEIN_CM = 800          # a six-strand skein is 8 m
STRANDS_PER_SKEIN = 6
WASTE = 0.30            # starting/ending tails, travel on the back, mistakes


# ---------------------------------------------------------------- sizing

def parse_length(text):
    """'8in', '8"', '20cm', '200mm' or a bare number (inches) -> inches."""
    t = str(text).strip().lower().replace(" ", "")
    for suf, mul in (("inches", 1), ("inch", 1), ("in", 1), ('"', 1), ("cm", 1 / 2.54), ("mm", 1 / 25.4)):
        if t.endswith(suf):
            t = t[:-len(suf)]
            break
    else:
        mul = 1
    inches = float(t) * mul
    if not 0 < inches < 10_000:  # also catches nan and inf
        raise ValueError("not a usable length")
    return inches


def grid_size(img_w, img_h, width=None, height=None):
    """Keep the picture's shape. One of width/height in stitches, or both (picture is fitted inside)."""
    aspect = img_h / img_w
    if width and height:
        if width * aspect <= height:
            return width, max(1, round(width * aspect))
        return max(1, round(height / aspect)), height
    if width:
        return width, max(1, round(width * aspect))
    if height:
        return max(1, round(height / aspect)), height
    raise ValueError("width or height needed")


def stitches_per_skein(count=14, strands=2):
    s = 2.54 / count                       # stitch side in cm
    per_stitch = (2 * math.sqrt(2) + 2) * s * strands   # two diagonals on top, two moves on the back
    return int(SKEIN_CM * STRANDS_PER_SKEIN * (1 - WASTE) / per_stitch)


def skeins_needed(stitches, count=14, strands=2):
    return math.ceil(stitches / stitches_per_skein(count, strands))


# ---------------------------------------------------------------- picture analysis

def unique_colors(img, limit=1025):
    seen = set()
    rgb, a = img.rgb, img.alpha
    for i in range(img.width * img.height):
        if a is not None and a[i] < 128:
            continue
        seen.add(bytes(rgb[3 * i:3 * i + 3]))
        if len(seen) >= limit:
            break
    return len(seen)


PIXEL_ART_MAX = 200


def looks_like_pixel_art(img):
    """Small pictures with few flat colors (sprites, pixel art, charts drawn in a paint app).
    Logos and clip art are usually bigger or anti-aliased, and get the normal photo treatment."""
    if max(img.width, img.height) > PIXEL_ART_MAX or unique_colors(img, 65) > 64:
        return False
    # flat areas: most pixels match their right-hand neighbor (dithered photos saved as GIF don't)
    rgb, w = img.rgb, img.width
    same = total = 0
    for y in range(0, img.height, max(1, img.height // 64)):
        row = rgb[3 * y * w:3 * (y + 1) * w]
        for x in range(w - 1):
            total += 1
            if row[3 * x:3 * x + 3] == row[3 * x + 3:3 * x + 6]:
                same += 1
    return total == 0 or same >= 0.6 * total


def resample(img, gw, gh):
    """Average the picture into gw x gh cells. Returns a list of (r, g, b) or None (mostly transparent)."""
    W, H, rgb, a = img.width, img.height, img.rgb, img.alpha
    # each cell covers its own share of the picture; when the pattern is bigger than the picture, cells
    # share pixels (the picture is stretched, blocky) instead of running past its edge
    xr = []
    for i in range(gw):
        x0 = min(W - 1, i * W // gw)
        xr.append((x0, max(x0 + 1, min(W, (i + 1) * W // gw))))
    yr = []
    for j in range(gh):
        y0 = min(H - 1, j * H // gh)
        yr.append((y0, max(y0 + 1, min(H, (j + 1) * H // gh))))
    cells = []
    for j in range(gh):
        y0, y1 = yr[j]
        for i in range(gw):
            x0, x1 = xr[i]
            sr = sg = sb = 0
            n = 0
            nt = 0
            for y in range(y0, y1):
                base = y * W
                if a is None:
                    seg = rgb[3 * (base + x0):3 * (base + x1)]
                    sr += sum(seg[0::3])
                    sg += sum(seg[1::3])
                    sb += sum(seg[2::3])
                    n += x1 - x0
                else:
                    for x in range(x0, x1):
                        o = base + x
                        if a[o] < 128:
                            nt += 1
                            continue
                        sr += rgb[3 * o]
                        sg += rgb[3 * o + 1]
                        sb += rgb[3 * o + 2]
                        n += 1
            if n == 0 or nt > n:
                cells.append(None)
            else:
                cells.append((round(sr / n), round(sg / n), round(sb / n)))
    return cells


# ---------------------------------------------------------------- color choice

def _kmeans(points, weights, k, rnd, iters=12):
    """Weighted k-means in Lab with k-means++ seeding. points: list of Lab tuples."""
    n = len(points)
    if n <= k:
        return list(points)
    # k-means++
    total = sum(weights)
    r = rnd.random() * total
    acc = 0
    first = 0
    for i, w in enumerate(weights):
        acc += w
        if acc >= r:
            first = i
            break
    centers = [points[first]]
    d2 = [((p[0] - centers[0][0]) ** 2 + (p[1] - centers[0][1]) ** 2 + (p[2] - centers[0][2]) ** 2)
          for p in points]
    while len(centers) < k:
        tot = sum(d * w for d, w in zip(d2, weights))
        if tot <= 0:
            break
        r = rnd.random() * tot
        acc = 0
        pick = n - 1
        for i in range(n):
            acc += d2[i] * weights[i]
            if acc >= r:
                pick = i
                break
        c = points[pick]
        centers.append(c)
        for i, p in enumerate(points):
            d = (p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2 + (p[2] - c[2]) ** 2
            if d < d2[i]:
                d2[i] = d
    for _ in range(iters):
        sums = [[0.0, 0.0, 0.0, 0.0] for _ in centers]
        for p, w in zip(points, weights):
            best, bd = 0, 1e18
            for ci, c in enumerate(centers):
                d = (p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2 + (p[2] - c[2]) ** 2
                if d < bd:
                    bd, best = d, ci
            s = sums[best]
            s[0] += p[0] * w
            s[1] += p[1] * w
            s[2] += p[2] * w
            s[3] += w
        moved = 0.0
        new = []
        for c, s in zip(centers, sums):
            if s[3]:
                nc = (s[0] / s[3], s[1] / s[3], s[2] / s[3])
                moved = max(moved, de76(c, nc))
                new.append(nc)
            else:
                new.append(c)
        centers = new
        if moved < 0.5:
            break
    return centers


def choose_threads(cells, threads, ncolors, exact=False):
    """Pick up to ncolors threads for the cells. Returns the list of chosen Thread objects."""
    counts = {}
    for c in cells:
        if c is None:
            continue
        key = c if exact else (c[0] >> 2 << 2, c[1] >> 2 << 2, c[2] >> 2 << 2)
        counts[key] = counts.get(key, 0) + 1
    if not counts:
        return []
    keys = list(counts)
    labs = [rgb_to_lab(k) for k in keys]
    weights = [counts[k] for k in keys]
    if len(keys) <= ncolors:
        chosen = []
        for lab in labs:
            t = min(threads, key=lambda t: de2000(lab, t.lab))
            if t not in chosen:
                chosen.append(t)
        return chosen
    rnd = random.Random(7)
    k = ncolors
    chosen = []
    for _ in range(4):
        centers = _kmeans(labs, weights, k, rnd)
        chosen = []
        for c in centers:
            t = min(threads, key=lambda t: de2000(c, t.lab))
            if t not in chosen:
                chosen.append(t)
        if len(chosen) >= ncolors or k >= len(keys):
            break
        k = min(len(keys), k + (ncolors - len(chosen)))
    if len(chosen) > ncolors:
        chosen = _reduce(chosen, labs, weights, ncolors)
    return chosen


def _reduce(chosen, labs, weights, n):
    """Drop the least-used threads until n remain."""
    while len(chosen) > n:
        use = [0] * len(chosen)
        for lab, w in zip(labs, weights):
            i = min(range(len(chosen)), key=lambda j: de76(lab, chosen[j].lab))
            use[i] += w
        chosen.pop(use.index(min(use)))
    return chosen


def assign(cells, gw, gh, chosen, dither=False):
    """Map each cell to the nearest chosen thread (Lab distance). Optional Floyd-Steinberg dithering."""
    labs = [t.lab for t in chosen]
    grid = [[-1] * gw for _ in range(gh)]
    if not chosen:
        return grid
    cache = {}
    if not dither:
        for j in range(gh):
            row = grid[j]
            for i in range(gw):
                c = cells[j * gw + i]
                if c is None:
                    continue
                idx = cache.get(c)
                if idx is None:
                    lab = rgb_to_lab(c)
                    idx = min(range(len(labs)), key=lambda k: (lab[0] - labs[k][0]) ** 2 + (lab[1] - labs[k][1]) ** 2
                              + (lab[2] - labs[k][2]) ** 2)
                    cache[c] = idx
                row[i] = idx
        return grid
    err = [[None if cells[j * gw + i] is None else list(rgb_to_lab(cells[j * gw + i])) for i in range(gw)]
           for j in range(gh)]
    for j in range(gh):
        for i in range(gw):
            cur = err[j][i]
            if cur is None:
                continue
            idx = min(range(len(labs)), key=lambda k: (cur[0] - labs[k][0]) ** 2 + (cur[1] - labs[k][1]) ** 2
                      + (cur[2] - labs[k][2]) ** 2)
            grid[j][i] = idx
            e = [cur[0] - labs[idx][0], cur[1] - labs[idx][1], cur[2] - labs[idx][2]]
            for di, dj, f in ((1, 0, 7 / 16), (-1, 1, 3 / 16), (0, 1, 5 / 16), (1, 1, 1 / 16)):
                x, y = i + di, j + dj
                if 0 <= x < gw and y < gh and err[y][x] is not None:
                    t = err[y][x]
                    t[0] += e[0] * f * 0.75
                    t[1] += e[1] * f * 0.75
                    t[2] += e[2] * f * 0.75
    return grid


# ---------------------------------------------------------------- cleanup

_N8 = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))


def cleanup_confetti(grid, chosen, level=1):
    """Replace stray single stitches with the most common neighbor color.
    level 1: stitches with no same-color neighbor (of 8); level 2: at most 1; level 3: at most 2.
    Returns (stitches changed, how many of them became unstitched)."""
    if level <= 0:
        return 0, 0
    gh = len(grid)
    gw = len(grid[0]) if gh else 0
    limit = level - 1
    changed = 0
    blanked = 0
    for _ in range(2):
        new = [row[:] for row in grid]
        n_pass = 0
        for j in range(gh):
            for i in range(gw):
                v = grid[j][i]
                if v < 0:  # blank squares stay blank: transparent areas and background are never filled in
                    continue
                same = 0
                tally = {}
                nb = 0
                for di, dj in _N8:
                    x, y = i + di, j + dj
                    if 0 <= x < gw and 0 <= y < gh:
                        u = grid[y][x]
                        nb += 1
                        if u == v:
                            same += 1
                        else:
                            tally[u] = tally.get(u, 0) + 1
                if nb < 3 or same > limit or not tally:
                    continue
                best = max(tally.values())
                if best < 3:
                    continue
                cands = [u for u, c in tally.items() if c == best]
                if len(cands) > 1:
                    cands.sort(key=lambda u: de76(chosen[v].lab, chosen[u].lab) if u >= 0 else 1e9)
                pick = cands[0]
                if pick == -1 and best < 5:
                    continue  # keep edge stitches unless they're really alone in the background
                new[j][i] = pick
                n_pass += 1
                if pick == -1:
                    blanked += 1
        grid[:] = new
        changed += n_pass
        if not n_pass:
            break
    return changed, blanked


def merge_rare(grid, chosen, min_stitches):
    """Fold colors used for fewer than min_stitches stitches into their nearest remaining color.
    Returns list of (removed thread, replacement thread, stitches)."""
    merged = []
    if min_stitches <= 1:
        return merged
    while True:
        counts = count_stitches(grid, len(chosen))
        alive = [i for i, c in enumerate(counts) if c > 0]
        rare = [i for i in alive if counts[i] < min_stitches]
        if not rare or len(alive) <= 2:
            break
        i = min(rare, key=lambda k: counts[k])
        others = [k for k in alive if k != i]
        j = min(others, key=lambda k: de2000(chosen[i].lab, chosen[k].lab))
        for row in grid:
            for x, v in enumerate(row):
                if v == i:
                    row[x] = j
        merged.append((chosen[i], chosen[j], counts[i]))
    return merged


def remove_background(grid, chosen, spec="auto"):
    """Make the background unstitched. spec 'auto' uses the color most common on the border when it covers
    at least 40% of it; an index into chosen can also be given. Flood-fills from the border only, so the same
    color inside the subject is kept. Returns (stitches removed, thread or None)."""
    gh = len(grid)
    gw = len(grid[0]) if gh else 0
    border = []
    for i in range(gw):
        border += [(i, 0), (i, gh - 1)]
    for j in range(1, gh - 1):
        border += [(0, j), (gw - 1, j)]
    if isinstance(spec, int):
        v, target = spec, {spec}
    else:
        tally = {}
        for x, y in border:
            v = grid[y][x]
            if v >= 0:
                tally[v] = tally.get(v, 0) + 1
        if not tally:
            return 0, None
        v, c = max(tally.items(), key=lambda kv: kv[1])
        if c < 0.4 * len(border):
            return 0, None
        target = {v}
        # also take near-identical neighbors of the background (soft shadows, jpeg noise)
        for k in tally:
            if k != v and de2000(chosen[k].lab, chosen[v].lab) < 4:
                target.add(k)
    removed = 0
    stack = [(x, y) for x, y in border if grid[y][x] in target]
    seen = set(stack)
    while stack:
        x, y = stack.pop()
        if grid[y][x] in target:
            grid[y][x] = -1
            removed += 1
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < gw and 0 <= ny < gh and (nx, ny) not in seen and grid[ny][nx] in target:
                    seen.add((nx, ny))
                    stack.append((nx, ny))
    return removed, chosen[v] if removed else None


def count_stitches(grid, n):
    counts = [0] * n
    for row in grid:
        for v in row:
            if v >= 0:
                counts[v] += 1
    return counts


def compact(grid, chosen):
    """Drop unused threads, sort by stitches (most first) and renumber the grid."""
    counts = count_stitches(grid, len(chosen))
    order = sorted((i for i in range(len(chosen)) if counts[i]), key=lambda i: (-counts[i], chosen[i].code))
    remap = {old: new for new, old in enumerate(order)}
    remap[-1] = -1
    for row in grid:
        for x, v in enumerate(row):
            row[x] = remap[v]
    return [chosen[i] for i in order], [counts[i] for i in order]


# ---------------------------------------------------------------- symbols

SHAPES = ["circle-filled", "square-filled", "triangle-up-filled", "diamond-filled", "triangle-down-filled",
          "star-filled", "circle", "square", "triangle-up", "diamond", "triangle-down", "star", "plus", "cross",
          "circle-dot", "square-dot"]
# Letters and digits without look-alikes: no I/l/1, O/0, S/5, Z/2, B/8, g/9, 6/b, mirror pairs b/d/p/q, no X
# (the cross shape looks the same), and no lowercase letter that is just a small capital (c k o s u v w x z).
LETTERS = list("ABCDEFGHJKLMNPRSTUVWYZ") + list("347") + list("aefghmnrty") + list("#$%&?@=/*!<>~^[]{}")
SYMBOLS = SHAPES + LETTERS
MAX_COLORS = len(SYMBOLS)

SHAPE_TEXT = {"circle-filled": "●", "square-filled": "■", "triangle-up-filled": "▲", "diamond-filled": "◆",
              "triangle-down-filled": "▼", "star-filled": "★", "circle": "○", "square": "□", "triangle-up": "△",
              "diamond": "◇", "triangle-down": "▽", "star": "☆", "plus": "+", "cross": "×", "circle-dot": "⊙",
              "square-dot": "▣"}


def symbol_text(sym):
    return SHAPE_TEXT.get(sym, sym)


def text_on(rgb):
    """Black or white symbol, whichever reads better on this thread color."""
    return (0, 0, 0) if luminance(rgb) > 0.22 else (255, 255, 255)
