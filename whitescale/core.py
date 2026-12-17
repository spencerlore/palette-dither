from PIL import Image

from .oklab import dist, oklab

DITHERS = ("bayer", "floyd", "none")
BAYER = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)


def nearest(p, pal):
    return min(range(len(pal)), key=lambda i: dist(p, pal[i]))


def pair(p, pal):
    """The nearest palette colour, the nearest one on the other side of p from it,
    and how far p sits along the line between the two (0 to 0.5)."""
    i = nearest(p, pal)
    c = pal[i]
    d = (p[0] - c[0], p[1] - c[1], p[2] - c[2])
    best = None
    for j, q in enumerate(pal):
        e = (q[0] - c[0], q[1] - c[1], q[2] - c[2])
        along = d[0] * e[0] + d[1] * e[1] + d[2] * e[2]
        if along <= 0:
            continue
        dj = dist(p, q)
        if best is None or dj < best[0]:
            best = (dj, j, along / (e[0] ** 2 + e[1] ** 2 + e[2] ** 2))
    if best is None:
        return i, i, 0.0
    return i, best[1], best[2]


def fit_lightness(labs, pixels, pal):
    # Most pictures are far darker than a palette of whites, and without this they
    # all land on its deepest colour. Ignore the brightest and darkest 2% so a
    # stray highlight cannot flatten everything else.
    ls = sorted(labs[p][0] for p in pixels)
    lo, hi = ls[len(ls) // 50], ls[-1 - len(ls) // 50]
    if hi - lo < 0.02:
        return labs
    plo, phi = min(c[0] for c in pal), max(c[0] for c in pal)
    k = (phi - plo) / (hi - lo)
    return {p: (min(max(plo + (l - lo) * k, plo), phi), a, b) for p, (l, a, b) in labs.items()}


def diffuse(pixels, solid, labs, pal, width, strength):
    # The error is only carried within the palette's own bounds. A colour it cannot
    # reach at all (red into a palette of whites) would otherwise pass its whole
    # error on for ever and smear across the picture.
    box = [(min(c[k] for c in pal), max(c[k] for c in pal)) for k in range(3)]
    err = [[0.0, 0.0, 0.0] for _ in pixels]
    picks = []
    for n, p in enumerate(pixels):
        if not solid[n]:
            picks.append(None)
            continue
        want = [min(max(v + e, lo), hi) for v, e, (lo, hi) in zip(labs[p], err[n], box)]
        i = nearest(want, pal)
        picks.append(i)
        x = n % width
        for dx, dy, share in ((1, 0, 7), (-1, 1, 3), (0, 1, 5), (1, 1, 1)):
            m = n + dy * width + dx
            if not 0 <= x + dx < width or m >= len(pixels):
                continue
            for k in range(3):
                err[m][k] += (want[k] - pal[i][k]) * share / 16 * strength
    return picks


def convert(img, palette, width=96, scale=4, dither="bayer", strength=1.0, fit=True):
    """Redraw img in the palette (a list of RGB tuples) on a grid `width` pixels wide,
    each drawn `scale` screen pixels across."""
    if dither not in DITHERS:
        raise ValueError(f"dither must be one of {', '.join(DITHERS)}")
    if width < 1 or scale < 1:
        raise ValueError("width and scale must be at least 1")
    img = img.convert("RGBA")
    height = max(1, round(img.height * width / img.width))
    small = img.resize((width, height), Image.Resampling.LANCZOS)
    raw = small.tobytes()
    pixels = [raw[i:i + 3] for i in range(0, len(raw), 4)]
    solid = [a >= 128 for a in raw[3::4]]

    pal = [oklab(c) for c in palette]
    visible = [p for p, s in zip(pixels, solid) if s]
    labs = {p: oklab(p) for p in set(visible)}
    if fit and visible:
        labs = fit_lightness(labs, visible, pal)

    if dither == "floyd":
        picks = diffuse(pixels, solid, labs, pal, width, strength)
    else:
        pairs = {p: pair(lab, pal) for p, lab in labs.items()}
        picks = []
        for n, p in enumerate(pixels):
            if not solid[n]:
                picks.append(None)
                continue
            near, far, t = pairs[p]
            if dither == "bayer":
                level = (BAYER[(n // width % 4) * 4 + n % width % 4] + 0.5) / 16
                if t > 0.5 + (level - 0.5) * strength:
                    near = far
            picks.append(near)

    out = bytearray()
    for i in picks:
        out += b"\0\0\0\0" if i is None else bytes(palette[i]) + b"\xff"
    result = Image.frombytes("RGBA", (width, height), bytes(out))
    if all(solid):
        result = result.convert("RGB")
    return result.resize((width * scale, height * scale), Image.Resampling.NEAREST)
