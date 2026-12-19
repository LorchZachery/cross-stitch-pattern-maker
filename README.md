# Cross Stitch Pattern Maker: Turn a Photo Into a Cross Stitch Pattern (Free, With DMC Thread List)

An open-source **AI agent skill** that converts a photo or picture into a real, printable cross stitch pattern. Give your AI assistant a pet photo, a family picture, a logo or pixel art and ask in plain words: turn this into a cross stitch pattern, make it 8 inches wide on 14 count, use 20 colors, don't stitch the background, which DMC thread matches this color.

A chat assistant can't read pixels precisely, match them to real thread colors or lay out a chart, and AI image generators draw "patterns" that can't actually be stitched. This skill gives your assistant **tested Python scripts** that run on your computer, read the real picture, match every color to a real DMC floss number and draw a proper symbol chart. It's a converter, not an image generator: what you stitch is your own picture.

Works with **Claude Code, Claude.ai, ChatGPT, OpenAI Codex, Cursor, GitHub Copilot, Gemini CLI** and any agent that supports the open [Agent Skills](https://agentskills.io) format. The scripts are plain Python 3.9+ with no dependencies and work offline.

**Guide and FAQ:** [lorchlabs.com/skills/cross-stitch-pattern-maker](https://lorchlabs.com/skills/cross-stitch-pattern-maker)

## What you get

One command (`pattern.py dog.jpg -o dog-pattern`) makes a folder with:

- **`dog-pattern.pdf`**: a printable pattern. A cover with a preview, the finished size on 11, 14, 16, 18 and 22 count and the fabric to cut; a thread key with symbols, DMC numbers, color names, stitch counts and skeins to buy; and the symbol chart split evenly over pages, with bold lines every 10 stitches, row and column numbers and center arrows.
- **`dog-preview.png`**: what the finished piece will look like.
- **`dog-threads.csv`**: the shopping list (DMC number, name, stitches, skeins).
- **`dog-pattern.json`**: the stitch grid, for other apps.

## Questions it answers

### How do I turn a photo into a cross stitch pattern for free?
Ask your assistant, or run `pattern.py photo.jpg -o my-pattern`. By default the pattern is 120 stitches on the long side with up to 30 DMC colors on 14-count Aida (8.6 inches). Change it with `--width 150`, `--colors 20` or `--finished-width 8in`.

### Is there a free cross stitch pattern maker app or software that works offline?
Yes, this one: instead of an app or online pattern maker, your AI assistant runs the free scripts on your own computer (Mac, Windows or Linux) or in its sandbox. Nothing to install beyond the skill, no account and no watermark.

### What size will my cross stitch be?
Finished size = stitches / fabric count. `info.py photo.jpg` prints a table of stitch sizes and finished inches on 11, 14, 16 and 18 count. To fit a frame, use `--finished-width 7in --count 14` and the script picks the stitch count.

### Which DMC colors do I need, and how many skeins?
The thread key in the PDF and `threads.csv` list every DMC number with its stitch count and skeins (about 1,900 stitches per skein for 2 strands on 14 count, with 30% allowed for tails and travel).

### What does cross stitch count mean?
Count is how many stitches fit in one inch of fabric: 14-count Aida has 14 squares per inch, so a 140-stitch design is 10 inches wide. Higher counts make smaller, finer pieces. 28-count evenweave stitched over two threads works like 14-count.

### Which DMC thread matches this color?
`threads.py "#A0522D"` lists the closest DMC threads with a color difference score (CIEDE2000). `threads.py 3865` shows a thread and its nearest neighbors; `threads.py --search "sky blue"` finds threads by name.

### Can I leave the background unstitched?
Yes: `--background auto` takes the color that fills the picture's edges and removes only the area connected to the edges, so the same color inside the subject stays. Or name it: `--background white`. Transparent PNG areas are always left blank.

### How do I avoid confetti (lots of single stitches)?
Cleanup is on by default for photos: stitches with no same-color neighbor are merged into their surroundings, and colors used for fewer than 10 stitches are folded into the nearest color. `--cleanup 2` or `3` is stronger. The report tells you how many single stitches are left.

### Can I convert pixel art or a sprite?
Yes. Small flat-color pictures are kept at 1 pixel = 1 stitch with their own colors, automatically.

### Does it work with iPhone photos?
JPG photos of any size work (a 12-megapixel photo takes a few seconds). iPhone HEIC photos and WebP pictures are converted automatically on a Mac, or anywhere ImageMagick is installed; otherwise the skill tells you how to save them as JPG.

### Is my photo uploaded anywhere?
No. The scripts run on your computer (or in your AI tool's sandbox) and make no network requests.

A free **photo to cross stitch pattern converter**, **cross stitch chart maker**, **DMC color matcher** and **cross stitch size calculator** your AI assistant can run.

## Example output

`pattern.py tests/fixtures/big-baseline.jpg --width 100 --colors 12`:

```text
# Cross stitch pattern: big-baseline.jpg

- Size: **100 x 75 stitches**, finished **7.14 x 5.36 in** (18.1 x 13.6 cm) on 14-count fabric
- Colors: **11** DMC six-strand embroidery floss threads (asked for up to 12)
- Stitches: 7,500
- Thread: about 12 skeins in all (2 strands)
- Picture: JPEG, 1600 x 1200 pixels, read at 1/4 size
- Cleanup: 41 stray single stitches merged into their neighbors; rare colors folded in: 16 into 726 (5)

| Symbol | Thread | Name | Stitches | Skeins |
|---|---|---|---:|---:|
| ● | 701 | Green Light | 2,601 | 2 |
| ■ | 322 | Baby Blue Dark | 1,718 | 1 |
| ▲ | 3755 | Baby Blue | 1,185 | 1 |
...
```

## Install

### Claude Code

```text
/plugin marketplace add LorchZachery/cross-stitch-pattern-maker
/plugin install cross-stitch-pattern-maker@cross-stitch-pattern-maker
```

### Codex, Cursor, GitHub Copilot, Gemini CLI and other agents

```bash
npx skills add LorchZachery/cross-stitch-pattern-maker
```

This uses the open-source [`skills`](https://github.com/vercel-labs/skills) installer (needs Node.js) and asks which agents to install for.

### Claude.ai and the Claude desktop app

1. Download `cross-stitch-pattern-maker.zip` from this repo's [Releases](https://github.com/LorchZachery/cross-stitch-pattern-maker/releases) page.
2. In Claude, open **Customize > Skills** (on some plans and versions this is under **Settings**), choose **Add**, then **Upload skill**, and select the zip.
3. Turn the skill on. Skills need code execution enabled; on Team and Enterprise plans an admin may need to allow uploads.

### ChatGPT

1. Download `cross-stitch-pattern-maker.zip` from [Releases](https://github.com/LorchZachery/cross-stitch-pattern-maker/releases).
2. In ChatGPT, open **Skills** (at the time of writing: **Plugins** in the sidebar, then the **Skills** tab), choose **Add**, then **Upload from your computer**.
3. Skills in ChatGPT are currently available on Business, Enterprise, Healthcare and Edu workspaces, and a workspace admin may need to enable skill uploads. Menu names change; check OpenAI's help center if yours differ.

### Remote MCP server: ChatGPT, Claude and other apps, nothing to install

The same scripts also run as a free remote MCP server. No account, no sign-in:

```text
https://xstitch-mcp.lorchlabs.com/mcp
```

- **ChatGPT**: open **Plugins**, choose **+**, then **Add custom MCP server**, paste the URL and pick **No authentication**.
- **Claude**: **Customize > Connectors > Add custom connector**, paste the URL, choose **No sign-in**.
- **Claude Code**: `claude mcp add --transport http cross-stitch-pattern-maker https://xstitch-mcp.lorchlabs.com/mcp`
- **Codex**: `codex mcp add cross-stitch-pattern-maker --url https://xstitch-mcp.lorchlabs.com/mcp`

Pictures are processed in memory and deleted when the tool finishes. Setup for VS Code, Cursor and other clients: [lorchlabs.com/mcp](https://lorchlabs.com/mcp).

### Manual install

Copy the `skills/cross-stitch-pattern-maker` folder into your agent's skills folder (for example `~/.claude/skills/` for Claude Code).

## How to use it

Attach or point to your picture and just ask, for example:

- "Turn this photo of my dog into a cross stitch pattern, about 8 inches wide on 14 count."
- "Make a simple beginner pattern from this logo with 8 colors and no background."
- "This pattern has too many colors. Redo it with 20 and less confetti."
- "Use DMC 3371 instead of 310."
- "Which DMC floss is closest to #7FB3D5?"
- "Convert this pixel art sprite into a cross stitch chart."

## The scripts

All in `skills/cross-stitch-pattern-maker/scripts/`, Python 3.9+ standard library only, each with `--help`, a markdown report by default and `--json`:

| Script | What it does |
|---|---|
| `info.py` | Check a picture: format, size, transparency, pixel art, and a size planner for common fabric counts |
| `pattern.py` | Make the pattern: PDF chart and thread key, preview, shopping list, stitch grid |
| `threads.py` | DMC thread lookup: closest threads to a color, a thread by number, search by name |

Picture reading is built in: JPEG (baseline and progressive, read at 1/2, 1/4 or 1/8 size straight from the file when the photo is big), PNG, GIF and BMP. Colors are chosen by k-means clustering in CIE Lab and matched to threads by CIEDE2000.

Run the tests with `python3 -m pytest -q tests` (or `python3 -m unittest discover -s tests`). They check the picture decoder against Pillow's decoding of the same files, pattern sizes, colors, cleanup, backgrounds, swaps, every output file and the color math against published CIEDE2000 test data.

## How it compares

| | This skill | Online pattern makers | Paid pattern apps | AI image generators |
|---|---|---|---|---|
| Uses your own photo | yes | yes | yes | no, draws a new picture |
| Real DMC numbers and skein counts | yes | usually | yes | no |
| Printable symbol chart PDF | yes, free | often paid or watermarked | yes | no, can't be stitched |
| Photo uploaded | no, runs locally | yes | depends | yes |
| Works in Claude, ChatGPT, Codex | yes | no | no | n/a |
| Half stitches and backstitch | no | some | yes | no |

## FAQ

**Are the colors exact?**
The thread colors are screen approximations of DMC floss from an open data set (see [NOTICE.md](NOTICE.md)). Screens and printers differ from real thread, so check your choices against a real DMC color card (a card with real thread samples) before you buy.

**Can it do half stitches or backstitch?**
No, only full cross stitches. You can add backstitch outlines by hand on the printed chart.

**Can I use another thread brand?**
Pass `--palette my-threads.csv` with `code,name,hex` columns.

**Can I make a pattern from someone else's artwork?**
Only from pictures you have the right to use: your own photos, licensed or public domain art.

**Is it affiliated with DMC?**
No. DMC is a trademark of its owner; thread numbers are used only to name matching floss colors.

## License

[MIT](LICENSE). Thread color data: craft-color-codes by MakeBead, CC BY 4.0 (see [NOTICE.md](NOTICE.md)).

More free skills from Lorch Labs: [PUB file converter (open Publisher files)](https://github.com/LorchZachery/pub-file-converter) · [Photo date fixer (Google Takeout photo dates)](https://github.com/LorchZachery/photo-date-fixer) · [Wrapped for any app](https://github.com/LorchZachery/wrapped-anything) · [MSG file viewer](https://github.com/LorchZachery/msg-file-viewer) · [MBOX viewer](https://github.com/LorchZachery/mbox-viewer) · [CSV to ICS converter](https://github.com/LorchZachery/csv-to-ics-converter) · [VCF contacts converter](https://github.com/LorchZachery/vcf-contacts-converter) · [GPX file fixer](https://github.com/LorchZachery/gpx-file-fixer) · [Printable topo map](https://github.com/LorchZachery/printable-topo-map)

<sub>Made by Lorch Labs LLC · [lorchlabs.com](https://lorchlabs.com) · [admin@lorchlabs.com](mailto:admin@lorchlabs.com)</sub>
