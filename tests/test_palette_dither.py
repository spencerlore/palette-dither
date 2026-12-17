import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from PIL import Image

from palette_dither import convert, load_palette
from palette_dither.__main__ import main
from palette_dither.core import nearest, pair
from palette_dither.oklab import oklab
from palette_dither.palettes import parse, parse_hex

SNOW = load_palette("snow")


def colours(img):
    return {c for _, c in img.getcolors(img.width * img.height)}


def gradient(w=64, h=16):
    img = Image.new("RGB", (w, h))
    img.putdata([(round(x * 255 / (w - 1)),) * 3 for _ in range(h) for x in range(w)])
    return img


class Oklab(unittest.TestCase):
    def close(self, got, want):
        for g, w in zip(got, want):
            self.assertAlmostEqual(g, w, places=3)

    def test_white_and_black(self):
        self.close(oklab((255, 255, 255)), (1, 0, 0))
        self.close(oklab((0, 0, 0)), (0, 0, 0))

    def test_primaries(self):
        # values from the CSS Color 4 sample conversions
        self.close(oklab((255, 0, 0)), (0.62796, 0.22486, 0.12585))
        self.close(oklab((0, 255, 0)), (0.86644, -0.23389, 0.17950))
        self.close(oklab((0, 0, 255)), (0.45201, -0.03246, -0.31153))


class Palettes(unittest.TestCase):
    def test_built_in_sizes(self):
        self.assertEqual([len(load_palette(n)) for n in ("snow", "nord", "aurora")], [7, 16, 7])

    def test_parse_hex(self):
        self.assertEqual(parse_hex("#D8DEE9"), (0xD8, 0xDE, 0xE9))
        self.assertEqual(parse_hex("fff"), (255, 255, 255))
        for bad in ("", "#12", "gggggg", "#1234567"):
            with self.assertRaises(ValueError):
                parse_hex(bad)

    def test_parse_file(self):
        text = "; my palette\n#2E3440\n\nbf616a ; red\n  ECEFF4  \n"
        self.assertEqual(parse(text), [(0x2E, 0x34, 0x40), (0xBF, 0x61, 0x6A), (0xEC, 0xEF, 0xF4)])

    def test_parse_reports_the_line(self):
        with self.assertRaisesRegex(ValueError, "line 2"):
            parse("#000000\nnope\n")
        with self.assertRaises(ValueError):
            parse("; nothing here\n")

    def test_load_unknown(self):
        with self.assertRaises(ValueError):
            load_palette("no-such-palette")


class Nearest(unittest.TestCase):
    def test_picks(self):
        pal = [oklab(c) for c in load_palette("aurora")]
        names = load_palette("aurora")
        self.assertEqual(names[nearest(oklab((200, 30, 40)), pal)], (0xBF, 0x61, 0x6A))
        self.assertEqual(names[nearest(oklab((120, 200, 110)), pal)], (0xA3, 0xBE, 0x8C))
        self.assertEqual(names[nearest(oklab((10, 10, 20)), pal)], (0x2E, 0x34, 0x40))

    def test_pair_is_between(self):
        pal = [oklab((0, 0, 0)), oklab((255, 255, 255))]
        near, far, t = pair(oklab((60, 60, 60)), pal)
        self.assertEqual((near, far), (0, 1))
        self.assertTrue(0 < t < 0.5)
        # nothing lies beyond white, so there is nothing to dither towards
        self.assertEqual(pair(oklab((255, 255, 255)), pal), (1, 1, 0.0))


class Convert(unittest.TestCase):
    def test_solid_colour(self):
        out = convert(Image.new("RGB", (40, 30), (30, 60, 200)), SNOW, width=20, scale=2)
        self.assertEqual(colours(out), {(0x99, 0xA6, 0xC2)})

    def test_size(self):
        out = convert(Image.new("RGB", (300, 200), "white"), SNOW, width=30, scale=5)
        self.assertEqual(out.size, (150, 100))

    def test_scale_keeps_hard_edges(self):
        out = convert(gradient(), SNOW, width=16, scale=3)
        for x in range(0, out.width, 3):
            self.assertEqual(len({out.getpixel((x + i, y)) for i in range(3) for y in range(3)}), 1)

    def test_bayer_gradient(self):
        used = colours(convert(gradient(), SNOW, width=64, scale=1))
        self.assertTrue(used <= set(SNOW))
        self.assertEqual(len(used), len(SNOW))

    def test_every_dither_stays_in_the_palette(self):
        for name in ("nord", "aurora", "snow"):
            pal = load_palette(name)
            src = Image.new("RGB", (64, 16))
            src.putdata([(x * 4, 255 - x * 4, y * 16) for y in range(16) for x in range(64)])
            for dither in ("bayer", "floyd", "none"):
                used = colours(convert(src, pal, width=64, scale=1, dither=dither))
                self.assertTrue(used <= set(pal), (name, dither))
                self.assertGreater(len(used), 1, (name, dither))

    def test_dither_mixes_more_than_none(self):
        # a flat mid grey between two palette colours: dithering mixes them, none cannot
        pal = [(0, 0, 0), (255, 255, 255)]
        src = Image.new("RGB", (16, 16), (110, 110, 110))
        self.assertEqual(len(colours(convert(src, pal, 16, 1, "none", fit=False))), 1)
        self.assertEqual(len(colours(convert(src, pal, 16, 1, "bayer", fit=False))), 2)
        self.assertEqual(len(colours(convert(src, pal, 16, 1, "floyd", fit=False))), 2)
        self.assertEqual(len(colours(convert(src, pal, 16, 1, "bayer", strength=0, fit=False))), 1)

    def test_floyd_does_not_smear(self):
        # red is out of reach of the snow palette; the right half must still come out white
        src = Image.new("RGB", (32, 8), (255, 0, 0))
        src.paste((255, 255, 255), (16, 0, 32, 8))
        out = convert(src, SNOW, width=32, scale=1, dither="floyd")
        self.assertEqual({out.getpixel((x, y)) for x in range(20, 32) for y in range(8)}, {(255, 255, 255)})

    def test_fit_uses_the_whole_ramp(self):
        dark = gradient().point(lambda v: v // 4)
        self.assertEqual(len(colours(convert(dark, SNOW, 64, 1, fit=False))), 1)
        self.assertEqual(len(colours(convert(dark, SNOW, 64, 1))), len(SNOW))

    def test_transparency_kept(self):
        src = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        src.paste((200, 40, 40, 255), (0, 0, 16, 32))
        out = convert(src, load_palette("aurora"), width=16, scale=2)
        self.assertEqual(out.mode, "RGBA")
        self.assertEqual(out.getpixel((2, 10)), (0xBF, 0x61, 0x6A, 255))
        self.assertEqual(out.getpixel((30, 10))[3], 0)

    def test_opaque_comes_out_rgb(self):
        self.assertEqual(convert(gradient(), SNOW, width=8).mode, "RGB")

    def test_bad_arguments(self):
        with self.assertRaises(ValueError):
            convert(gradient(), SNOW, dither="checkerboard")
        with self.assertRaises(ValueError):
            convert(gradient(), SNOW, width=0)


class Cli(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, out, pal = (Path(tmp) / n for n in ("in.png", "out.png", "two.txt"))
            gradient().save(src)
            pal.write_text("000000\n#ffffff ; white\n")
            said = io.StringIO()
            with redirect_stdout(said):
                code = main([str(src), str(out), "--palette", str(pal), "--width", "32", "--scale", "2"])
            self.assertEqual(code, 0)
            self.assertIn("64x16  2 of 2 colours", said.getvalue())
            with Image.open(out) as img:
                self.assertEqual(img.size, (64, 16))
                self.assertEqual(colours(img.convert("RGB")), {(0, 0, 0), (255, 255, 255)})

    def test_missing_file(self):
        said = io.StringIO()
        with redirect_stderr(said):
            self.assertEqual(main(["no-such-file.png", "out.png"]), 1)
        self.assertIn("no-such-file.png", said.getvalue())


if __name__ == "__main__":
    unittest.main()
