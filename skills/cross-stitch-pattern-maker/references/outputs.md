# What the outputs hold

`pattern.py PICTURE -o OUT` writes four files named after the picture:

## NAME-pattern.pdf

1. **Cover**: title, size in stitches, colors, total stitches, a preview, a table of finished sizes and fabric to cut for 11, 14, 16, 18 and 22 count (the chosen count in bold), how-to notes, and a page map showing which chart page covers which part.
2. **Thread key**: one row per color, most used first: symbol (on the thread color, or black on white with a color chip in `--chart bw`), DMC number, color name, stitches and skeins, with a total. 38 colors per page.
3. **Chart pages**: the pattern split evenly over pages (on letter at the default 10 pt squares, up to 40 to 50 columns and 60 rows per page). Each square is one full cross stitch. Thin lines between squares, bold lines every 10 stitches, column numbers above and below and row numbers on both sides at every 10, and red arrows on the edges at the center row and column. Blank squares are not stitched.

Fonts: only the PDF base font Helvetica, so it prints the same everywhere. Symbols are drawn shapes (filled and outline circle, square, triangles, diamond, star, plus, cross, and a circle and a square with a dot), then capital letters, the digits 3, 4 and 7, a few lowercase letters and punctuation, chosen to avoid look-alikes (no I/l/1, O/0, S/5, Z/2, B/8, ×/X, b/d/p/q, and no lowercase letter that looks like a small capital). Print at 100% ("actual size"), not "fit to page".

## NAME-preview.png

The finished piece as stitched blocks, about 1,000 to 1,200 pixels on the long side, with blank squares in the fabric color (`--fabric-color`, default white).

## NAME-threads.csv

Shopping list: `symbol, thread, name, hex, stitches, skeins`. Opens in Excel, Numbers or Google Sheets.

## NAME-pattern.json

For other apps and scripts:

```json
{"title": "...", "width": 120, "height": 90, "fabric_count": 14, "strands": 2, "palette": "DMC six-strand embroidery floss",
 "threads": [{"index": 0, "symbol": "●", "code": "310", "name": "Black", "hex": "#000000", "stitches": 1200, "skeins": 1}],
 "grid": ["..0011aa", "..."]}
```

`grid` has one string per row, one character per stitch: `.` is unstitched; otherwise the thread index in base 62 (`0`-`9`, `a`-`z`, `A`-`Z`), then `!#$%&()*+,-/:;<=>?@[]^_{|}~` for indexes 62 and up.

## The report

Markdown (or `--json`) with: size in stitches and finished size, colors (and how many were asked for), stitches and unstitched squares, total skeins, how the picture was read (format, original size, decode scale, pixel art), cleanup (stray stitches merged, rare colors folded in, background squares removed, swaps), unstitched squares split into transparent, background and stray, single stitches left (stitches with no same-color stitch among the 8 squares around them, diagonals included), the thread table, the file paths and notes.

## Thread data

489 DMC six-strand floss colors from the open craft-color-codes data set by MakeBead (CC BY 4.0, see NOTICE.md). The RGB values are cross-checked screen approximations, not measurements of real skeins. DMC is a trademark of its owner; this project is not affiliated with or endorsed by DMC. `--palette my-threads.csv` takes any CSV with `code,name,hex` (or `code,name,r,g,b`) columns, for other brands, the threads someone already owns, or fuse beads.
