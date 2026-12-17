# whitescale

Redraws a picture as pixel art in a fixed palette. It shrinks the picture to a small grid,
swaps every pixel for the closest colour in the palette, dithers, and scales it back up with
hard edges.

I wrote it for the white-scale palette my site is drawn in (Nord's Snow Storm and a few deeper
steps of the same hue), but it takes any list of colours.

| source | `--palette snow` | `--palette aurora` |
| --- | --- | --- |
| ![source](examples/source.png) | ![snow](examples/snow.png) | ![aurora](examples/aurora.png) |

## Use it

Needs Python 3.11 or newer. Pillow is the only dependency.

```
pip install .
whitescale photo.jpg out.png
```

Or without installing: `python -m whitescale photo.jpg out.png`.

```
whitescale in.jpg out.png [--palette snow] [--width 96] [--scale 4]
                          [--dither bayer] [--strength 1] [--no-fit]
```

- `--palette` is `snow`, `nord`, `aurora`, or a file of your own.
- `--width` is how many pixels wide the grid is. The height follows the picture's shape.
- `--scale` is how big each of those pixels is drawn. The output is `width * scale` wide.
- `--dither` is `bayer`, `floyd` or `none`.
- `--strength` turns the dither down. 0 is the same as `none`.
- `--no-fit` switches off the lightness stretch described below.

The built-in palettes:

- `snow`: white, Snow Storm, and three deeper steps. Seven colours.
- `nord`: all sixteen Nord colours.
- `aurora`: Nord's five Aurora colours with one dark and one light.

A palette file is one hex colour per line. The `#` is optional and `;` starts a comment:

```
; two reds and a cream
#7a1f2b
c8553d
f4e9cd
```

From Python:

```python
from PIL import Image
from whitescale import convert, load_palette

out = convert(Image.open("photo.jpg"), load_palette("nord"), width=128, scale=3, dither="floyd")
out.save("out.png")
```

## How it works

Closeness is measured in Oklab, not RGB. Distance in RGB does not say much about how different
two colours look, and Oklab is built so that it roughly does.

Before matching, the picture's lightness is stretched to cover the palette's lightness. Without
this a normal photo run through `snow` lands almost entirely on the deepest colour, because
nearly everything in a photo is darker than the darkest white. `--no-fit` turns it off, which
is what you want if the picture is already close to the palette.

The three dithers:

- `bayer` (the default) looks at the nearest colour and the next one on the other side of the
  pixel, works out how far between the two the pixel sits, and compares that with a repeating
  4x4 pattern. It gives the even checker texture old pixel art has, and it adapts to how far
  apart the palette's colours are.
- `floyd` is Floyd-Steinberg. Each pixel's error is handed to its neighbours. Smoother, noisier,
  better for photos at larger grid sizes.
- `none` gives flat bands.

Pixels that are less than half opaque after shrinking come out fully transparent and the rest
fully opaque, so the edges stay hard.

## Limits

- Write PNG. JPEG smears the colours and the palette is gone.
- It is plain Python, one pixel at a time. The default grid is instant, and a grid 1000 pixels
  wide takes about a second with `bayer` and a few seconds with `floyd` on my machine.
- The lightness stretch has no idea what the picture is of. A picture that is meant to be dim
  comes out as bright as any other unless you pass `--no-fit`.
- Colours a palette cannot reach are matched on lightness alone, more or less. A red sunset in
  `snow` is a white one.

## Tests

```
python -m unittest discover -s tests
```

`examples/make_source.py` draws the source picture above, so nothing in here is downloaded.
