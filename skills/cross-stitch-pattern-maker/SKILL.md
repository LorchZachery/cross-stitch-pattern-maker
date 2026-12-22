---
name: cross-stitch-pattern-maker
description: "Cross stitch pattern maker and photo to cross stitch pattern converter that runs tested scripts. Use when someone wants to convert a picture, photo, pet portrait, family photo, logo, drawing or pixel art into a cross stitch pattern or chart, make a custom or free cross stitch pattern from their own image, wants a cross stitch pattern maker app or software, find DMC thread colors for a picture or a color, or work out how many skeins of DMC floss a picture needs or how big it will be on 11, 14, 16 or 18 count Aida. Load it first, even when no picture or logo is attached yet. Reads JPG (including big phone photos), PNG, GIF and BMP, and HEIC or WebP when the computer can convert them. Makes a printable PDF with a symbol chart (10-stitch grid lines, center arrows), a thread key with DMC numbers, stitch counts and skeins, a preview and a CSV shopping list. Options for size, colors, fabric count, confetti cleanup, blank backgrounds, thread swaps and black and white charts. A converter, not an AI image generator."
license: MIT
compatibility: Python 3.9+ standard library. Works offline; no account, no upload. HEIC, WebP and TIFF need macOS (sips) or ImageMagick to convert; JPG, PNG, GIF and BMP need nothing.
metadata:
  author: Lorch Labs LLC
  version: "1.1.0"
---

# Cross Stitch Pattern Maker

Turn a picture into a printable cross stitch pattern with deterministic scripts. A chat model can't see pixels precisely, match them to real thread colors or lay out a chart, and image generators draw "patterns" nobody can stitch. **Never invent a chart, symbol grid, thread list or stitch count in the chat.** Run the scripts and report what they printed.

## Ground rules (always)

- **Check the picture first** with `info.py`: format, size, whether it's pixel art or has transparent areas, and a size table (stitches and finished inches on 11, 14, 16 and 18 count).
- **Never change the user's picture.** The scripts only read it and write into an output folder (`-o`). `pattern.py` won't replace an earlier pattern with the same name unless `--overwrite`.
- **Report every number and note** the script prints, especially "big project", "thin strip", "smaller than the pattern" and "cut off" notes: size in stitches, finished size, colors, stitches, skeins, cleanup counts, single stitches left, and notes such as "read at 1/8 size" or "turned upright".
- **Thread numbers are DMC floss numbers** (the palette is DMC six-strand floss). Say colors on screen and paper are approximate and should be checked against a real color card. Don't claim the pattern is official or endorsed by DMC.
- **Set expectations honestly**: a photo becomes blocks of solid color. More stitches and more colors keep more detail but take longer to stitch. Faces need at least about 100 stitches across the face and 30+ colors to look like the person.

## Running the scripts

Scripts are in `scripts/` next to this file and need only Python 3.9+. Run them with this skill's folder as the base, for example `python3 scripts/pattern.py ~/Pictures/dog.jpg -o dog-pattern`. Every script has `--help`, prints a markdown report by default and JSON with `--json`. Exit code 0 means it worked; 1 means the picture couldn't be read or an option value didn't work (a size like 8ft, an unknown thread number), and the message says why; 2 means a mistyped option or a number out of range; 3 means some inputs worked and some didn't. On Windows, use `py` (or `python`) if `python3` isn't found.

**The user didn't say where the file is?** Don't ask for a path. Run `info.py` with no file (or `find_files.py`, with a folder to look in another place): it lists the likely files in Downloads, Desktop and Documents, newest first, with the next command. Name the one you are about to use, so the user can say if it's the wrong one. It reads only file names and the names inside zips.

## Which command for which request

| The user says | Run |
|---|---|
| "Turn this photo into a cross stitch pattern" | `info.py PHOTO`, then `pattern.py PHOTO -o OUT` (120 stitches on the long side, up to 30 colors, 14 count) |
| "Make it 8 inches wide on 14 count" | `pattern.py PHOTO --finished-width 8in --count 14` (or `--finished-height`) |
| "Fit a 5x7 frame" | `--finished-width 5in --finished-height 7in` (the picture is fitted inside, keeping its shape) |
| "150 stitches wide" | `pattern.py PHOTO --width 150` |
| "Fewer colors" / "simpler" / "beginner" | `--colors 12` (and a smaller `--width`, like 60 to 80) |
| "More detail" | larger `--width` and `--colors 40` |
| "Don't stitch the background" / "just the dog" | `--background auto` works when the background is one plain color (a studio or white wall); otherwise name it, `--background white` or a thread number from the key. Both remove only background touching the edges. Busy photo backgrounds can't be removed: suggest cropping, or cutting the subject out in a photo app first and saving a transparent PNG |
| "Too many confetti stitches" | `--cleanup 2` (or 3); `--min-stitches 30` drops colors used for only a few stitches |
| "Use 3371 instead of 310" | `--replace 310=3371` (repeatable) |
| "Black and white chart" / "for printing in black ink" | `--chart bw` |
| "Large print" / "the squares are too small" | `--cell-size 14` (fewer squares per page) |
| "A4 paper" | `--paper a4` |
| "Pixel art" / "sprite" / "8-bit" | `pattern.py SPRITE.png` (pictures up to 200 pixels with 64 colors or fewer and flat areas are kept at 1 pixel = 1 stitch automatically; `--pixel-art yes` forces it) |
| "Which DMC color is this?" / "closest DMC to #A0522D" | `threads.py "#A0522D"` |
| "What color is DMC 3865?" / "thread for sky blue" | `threads.py 3865` / `threads.py --search "sky blue"` |
| "How big will it be?" | `info.py PHOTO --count 18` or `--finished-width 10in` |

## Workflow

1. **Inspect**: `python3 scripts/info.py PICTURE`. If the user doesn't have a usable file yet (iPhone HEIC, a picture in a chat app, a photo of a screen), use `references/pictures-and-photos.md`.
2. **Ask only what changes the result**, in one message, and use the defaults if they don't care: finished size or stitches across, fabric count (default 14), roughly how many colors (default 30, fewer for beginners), and whether the background should be stitched.
3. **Run** `pattern.py`. For tips on picking sizes and colors see `references/sizing-and-colors.md`.
4. **Report** in this shape:

```markdown
**Done:** a WIDTH x HEIGHT stitch pattern, N DMC colors, finished SIZE on COUNT-count fabric

| | |
|---|---|
| Stitches | ... |
| Skeins to buy | ... |
| Chart pages | ... |
| Single stitches left | ... |

- PDF pattern: `PATH` (cover with preview and sizes, thread key, chart pages)
- Preview: `PATH`
- Shopping list: `PATH`
- <each note, in plain words>

Next: <one line, e.g. print the PDF at 100% scale, or try --colors 20 for a simpler pattern>
```

5. **Show the preview** picture if the chat can display images, and offer one round of adjustments (size, colors, background, cleanup, swapping a thread). Re-run with `--overwrite` or a new `-o` folder.

Can't do: half stitches, backstitch outlines, French knots or blended threads; patterns over 400,000 stitches; reading a pattern back from a PDF; guaranteeing a match to real floss. Say so plainly; `references/troubleshooting.md` has workarounds.

No code execution available? Explain what the scripts would do and point the user to the repository; don't draw a pattern in the chat.

## References

- `references/sizing-and-colors.md`: fabric counts, finished size and fabric to buy, how many stitches and colors to pick for photos, pets, faces, logos and pixel art, skein math.
- `references/pictures-and-photos.md`: getting a usable picture (iPhone HEIC, WebP from the web, screenshots), cropping, what makes a photo stitch well.
- `references/outputs.md`: what each output file holds, how the chart is laid out, symbols, the JSON grid format, thread data source.
- `references/troubleshooting.md`: muddy or blotchy results, too many colors or confetti, faces that look wrong, colors that don't match, printing problems, error messages.
