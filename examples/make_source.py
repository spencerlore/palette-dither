# Draws examples/source.png, the picture the examples in the README start from:
# a sunset over a bay with a small temple on the headland.
#   python examples/make_source.py
from math import sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

W, H, SEA = 480, 320, 208


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


img = Image.new("RGB", (W, H))
d = ImageDraw.Draw(img)

for y in range(SEA):
    t = y / SEA
    top, mid, low = (38, 44, 84), (168, 92, 122), (250, 190, 120)
    d.line([(0, y), (W, y)], fill=mix(top, mid, t * 2) if t < 0.5 else mix(mid, low, t * 2 - 1))

glow = Image.new("RGB", (W, H))
ImageDraw.Draw(glow).ellipse([250, 96, 430, 276], fill=(255, 190, 110))
img = Image.composite(glow, img, glow.convert("L").filter(ImageFilter.GaussianBlur(40)).point(lambda v: v // 2))
d = ImageDraw.Draw(img)
d.ellipse([312, 150, 368, 206], fill=(255, 244, 214))

for y in range(SEA, H):
    t = (y - SEA) / (H - SEA)
    d.line([(0, y), (W, y)], fill=mix((214, 128, 110), (30, 44, 80), t ** 0.6))
for y in range(SEA + 2, H, 5):
    half = 34 + (y - SEA) * 0.5 + 10 * sin(y * 1.7)
    d.line([(340 - half, y), (340 + half, y)], fill=mix((255, 226, 170), (214, 128, 110), (y - SEA) / (H - SEA)))

far = [(0, SEA)] + [(x, SEA - (26 + 12 * sin(x / 37) + 6 * sin(x / 11)) * (1 - x / 250) ** 0.7) for x in range(0, 251, 5)]
d.polygon(far, fill=(96, 78, 120))
near = [(0, H), (0, 190)] + [(x, 190 + (x / 21) ** 2 + 5 * sin(x / 9)) for x in range(0, 232, 4)] + [(232, H)]
d.polygon(near, fill=(34, 34, 58))

# the temple: steps, six columns, a beam and a pediment
d.rectangle([34, 180, 150, 188], fill=(52, 50, 78))
d.rectangle([40, 174, 144, 180], fill=(70, 66, 96))
for x in range(46, 140, 18):
    d.rectangle([x, 128, x + 7, 174], fill=(232, 214, 200))
    d.rectangle([x + 5, 128, x + 7, 174], fill=(160, 134, 150))
d.rectangle([40, 120, 144, 128], fill=(214, 190, 184))
d.polygon([(36, 120), (148, 120), (92, 98)], fill=(190, 160, 164))

for x, y in ((40, 30), (97, 52), (160, 18), (221, 44), (286, 26), (352, 58), (420, 22), (455, 70), (130, 78)):
    d.point((x, y), fill=(240, 236, 250))
    d.point((x + 1, y), fill=(200, 196, 226))

img.save(Path(__file__).parent / "source.png")
