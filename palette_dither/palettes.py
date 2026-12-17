from pathlib import Path

# snow is Nord's Snow Storm with pure white above it and three deeper steps of the
# same hue below, so shapes still get a shadow.
BUILT_IN = {
    "snow": "FFFFFF ECEFF4 E5E9F0 D8DEE9 C8D0DE B2BCD2 99A6C2",
    "nord": "2E3440 3B4252 434C5E 4C566A D8DEE9 E5E9F0 ECEFF4 8FBCBB "
            "88C0D0 81A1C1 5E81AC BF616A D08770 EBCB8B A3BE8C B48EAD",
    "aurora": "2E3440 BF616A D08770 EBCB8B A3BE8C B48EAD ECEFF4",
}


def parse_hex(text):
    h = text.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        raise ValueError(f"not a hex colour: {text.strip()!r}")
    try:
        return tuple(bytes.fromhex(h))
    except ValueError:
        raise ValueError(f"not a hex colour: {text.strip()!r}") from None


def parse(text):
    """A palette file: one hex colour per line. # is optional, ; starts a comment."""
    colours = []
    for n, line in enumerate(text.splitlines(), 1):
        line = line.split(";")[0].strip()
        if not line:
            continue
        try:
            colours.append(parse_hex(line))
        except ValueError as e:
            raise ValueError(f"line {n}: {e}") from None
    if not colours:
        raise ValueError("no colours in palette")
    return colours


def load(name):
    if name in BUILT_IN:
        return [parse_hex(h) for h in BUILT_IN[name].split()]
    path = Path(name)
    if not path.is_file():
        raise ValueError(f"no palette or file called {name!r} (built in: {', '.join(BUILT_IN)})")
    return parse(path.read_text(encoding="utf-8"))
