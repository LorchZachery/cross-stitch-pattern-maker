# Getting a good picture

## File types

| File | Works? | What to do |
|---|---|---|
| JPG / JPEG (cameras, phones set to Most Compatible, web) | yes | big phone photos are read at reduced size, fast |
| PNG, GIF (first frame), BMP | yes | transparent areas are left unstitched |
| HEIC / HEIF (iPhone photos) | converted automatically on a Mac (sips) or with ImageMagick | otherwise: on iPhone, Settings > Camera > Formats > Most Compatible, or share the photo by email or Messages (sends JPG); on a Mac, Preview > File > Export > JPEG; on Windows, Photos > Save as |
| WebP, AVIF (pictures saved from websites) | converted automatically when sips or ImageMagick is installed | otherwise open it and save as PNG |
| TIFF, PSD | converted automatically when possible | otherwise export as JPG or PNG |
| PDF | no | export the page as a picture first |

`info.py` tells you which kind of file you have even when the extension is wrong (a ".png" that is really a JPEG is fine).

## What stitches well

- **Crop tight to the subject.** Every square of background costs stitches unless it's left blank with `--background auto`.
- **Good light and contrast.** Flat, dark or hazy photos turn into muddy browns. Brighten the photo first if it's dark.
- **Plain backgrounds** are easy to drop with `--background auto` (it takes the color that fills the edges and only removes the area connected to the edges).
- **Faces** need size: at least about 100 stitches across the face and 30 to 60 colors.
- **Text** needs at least 7 to 9 stitches of height per letter to read. Small text in a photo won't survive; add it with backstitch later.
- **Logos and clip art** work best at their real colors: use `--colors` equal to the number of colors in the logo (plus one or two for the edges).
- **Screenshots of patterns, or patterns found online**: this tool makes new patterns from pictures; it does not read existing chart images. Respect designers' copyrights.

## Copyright

Only make patterns from pictures the user has the right to use (their own photos, licensed art, public domain). Turning someone else's artwork or a commercial pattern into a chart doesn't change who owns it.
