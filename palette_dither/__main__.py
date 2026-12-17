import argparse
import sys

from PIL import Image

from .core import DITHERS, convert
from .palettes import BUILT_IN, load


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="palette-dither", description="Redraw a picture as pixel art in a fixed palette.")
    ap.add_argument("src", help="picture to read")
    ap.add_argument("out", help="picture to write (use .png to keep transparency)")
    ap.add_argument("--palette", default="snow",
                    help=f"{', '.join(BUILT_IN)}, or a file of hex colours (default snow)")
    ap.add_argument("--width", type=int, default=96, help="width of the pixel grid (default 96)")
    ap.add_argument("--scale", type=int, default=4, help="size of each pixel in the output (default 4)")
    ap.add_argument("--dither", choices=DITHERS, default="bayer")
    ap.add_argument("--strength", type=float, default=1.0, help="dither strength, 0 to 1 (default 1)")
    ap.add_argument("--no-fit", action="store_true",
                    help="do not stretch the picture's lightness to the palette's range")
    args = ap.parse_args(argv)

    try:
        palette = load(args.palette)
        with Image.open(args.src) as img:
            result = convert(img, palette, args.width, args.scale, args.dither,
                             min(max(args.strength, 0.0), 1.0), not args.no_fit)
        result.save(args.out)
    except (OSError, ValueError) as e:
        print(f"palette-dither: {e}", file=sys.stderr)
        return 1

    used = {c[:3] for _, c in result.getcolors(result.width * result.height) if len(c) == 3 or c[3]}
    print(f"{args.out}  {result.width}x{result.height}  {len(used)} of {len(palette)} colours")
    return 0


if __name__ == "__main__":
    sys.exit(main())
