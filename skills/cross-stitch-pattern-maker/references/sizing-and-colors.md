# Sizing and colors

## Fabric count and finished size

Fabric count is the number of stitches per inch. Finished size = stitches / count.

| Fabric | Stitches per inch | 100 stitches is | Usual strands |
|---|---|---|---|
| 11-count Aida | 11 | 9.1 in (23.1 cm) | 3 |
| 14-count Aida (most common, good for beginners) | 14 | 7.1 in (18.1 cm) | 2 |
| 16-count Aida | 16 | 6.3 in (15.9 cm) | 2 |
| 18-count Aida | 18 | 5.6 in (14.1 cm) | 1 or 2 |
| 28-count evenweave or linen, over two threads | 14 | 7.1 in | 2 |
| 32-count linen, over two | 16 | 6.3 in | 1 or 2 |

For evenweave and linen stitched "over two", pass half the count (`--count 14` for 28-count).

Fabric to buy: the design size plus about 3 in (7.5 cm) on every side for framing or hooping. The cover page of the PDF lists both for every common count.

To fit a frame, use the frame's opening: `--finished-width 7in` (or `--finished-height`). The script picks the stitch count for the chosen `--count`.

## How many stitches

| Picture | Long side | Why |
|---|---|---|
| Simple logo, text, icon | 40 to 80 | flat shapes don't need detail |
| Pet portrait | 100 to 150 | fur and eyes need room |
| Face or family photo | 150 to 250 | faces need at least about 100 stitches across the face itself |
| Landscape | 120 to 200 | |
| Pixel art | its own size | 1 pixel = 1 stitch (automatic up to 200 pixels and 64 colors) |

Big patterns take a long time: a full-coverage 150 x 150 pattern is 22,500 stitches, often 100+ hours. Say so before making a huge one; the report adds a "big project" note over 60,000 squares or 24 inches. More than 400,000 stitches is refused.

Crop the photo to the subject first; empty space costs stitches.

## How many colors

- 8 to 15: logos, cartoons, beginner projects.
- 20 to 30 (default 30): pets, flowers, most photos.
- 40 to 60: faces and detailed photos ("full coverage" style). Up to 69 colors are possible (one symbol each).

Colors are picked by clustering the picture's colors (k-means in CIE Lab) and matching each cluster to the nearest DMC thread by CIEDE2000. Every stitch then takes the nearest chosen thread. If two clusters land on the same thread the pattern can have fewer colors than asked; the report says so.

Cleanup (on by default for photos):
- `--cleanup 1` replaces stitches that have no same-color neighbor (confetti) with the most common neighboring color. `2` and `3` are stronger. Pixel art and `--dither` default to 0.
- `--min-stitches 10` (default for photos) folds colors with fewer than 10 stitches into the nearest remaining color, so nobody buys a skein for 4 stitches.
- `--dither` mixes neighboring colors for smoother gradients but makes many more single stitches. Most stitchers dislike confetti; use it only when asked.

## Skeins

A DMC six-strand skein is 8 m. A full cross stitch uses two diagonals on the front and two short moves on the back, about (2 x 1.41 + 2) x the square's side of thread per strand. The script allows 30% for tails and travel, which gives about 1,900 stitches per skein for 2 strands on 14-count (about 2,450 on 18-count). Every color gets at least one skein. Heavy users of one color, people who travel a lot on the back, and beginners may want one extra skein of the main colors.
