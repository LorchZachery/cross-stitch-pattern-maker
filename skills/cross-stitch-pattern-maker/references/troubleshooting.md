# Troubleshooting

| Problem | Fix |
|---|---|
| Muddy, brownish result | The photo is dark or low contrast: brighten it first, or raise `--colors`. |
| Blotchy face, wrong skin tones | More stitches (`--width 180`+) and `--colors 40` to 60; crop to the face. |
| Too many single stitches (confetti) | `--cleanup 2` or `3`; don't use `--dither`; fewer colors. |
| Colors used for only a few stitches | `--min-stitches 30` folds them into the nearest color. |
| Background is stitched | `--background auto` (plain single-color backgrounds only), or name it: `--background white`, `--background "#E8E4D8"`, `--background Blanc`. Auto only removes background connected to the edges, so a white shirt inside the picture stays. |
| A color looks wrong | `threads.py "#RRGGBB"` lists close threads; swap with `--replace OLD=NEW`. Screens and printers aren't floss: check with a real color card. |
| Fewer colors than I asked for | Several picture colors matched the same thread, or rare colors were folded in. The report says how many. |
| Bright sky blue or neon colors come out duller | Floss doesn't come in every screen color; the nearest DMC thread can be a little grayer. `threads.py "#RRGGBB"` shows the closest options; pick a brighter one with `--replace`. |
| "the JPEG file is cut off" | The file is incomplete (an interrupted download or copy). The missing part is left unstitched. Get the complete file. |
| The pattern is blocky | The picture is smaller than the pattern (the report warns), or the stitch count is low. Use the original photo, not a thumbnail or a screenshot of it. |
| The chart squares are too small to read | `--cell-size 14` (or up to 20). More pages, bigger squares. |
| My printer makes the chart smaller | Print at 100% / actual size, not "fit to page". |
| Need it in black and white | `--chart bw`. |
| Pixel art came out blurry or got extra colors | Use the original PNG (not a JPG or a scaled screenshot). `--pixel-art yes` forces 1 pixel = 1 stitch. |
| Pixel art was treated as a photo | It is over 200 pixels, has more than 64 colors, or few flat areas (scaled or anti-aliased). Use `--pixel-art yes` and `--colors N`. |
| "isn't a picture file we recognise" | The file is something else (a PDF, a document) or damaged. |
| "the file is damaged or incomplete" | An interrupted download or copy. Use the original, or open it in a photo app and save a new JPG or PNG. |
| "iPhone HEIC photo ... no converter" | See references/pictures-and-photos.md: switch the camera to Most Compatible, or export as JPEG. |
| "already exists ... use --overwrite" | A pattern with the same name is in that folder; add `--overwrite` or pick another `-o`. |
| "too big for one pattern" | Over 400,000 stitches: use a smaller `--width` or split the picture. |
| A rare JPEG type (arithmetic-coded, 12-bit, lossless) | Open it in any photo app and save as a normal JPG. |

Not supported: half and quarter stitches, backstitch, French knots, blended threads, specialty threads (metallic, variegated), reading an existing chart back in. Backstitch outlines can be added by hand on the printed chart.
