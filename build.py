#!/usr/bin/env python3
"""Fill src/theme.json with each accent from palette.json, and write the Raycast themes and their links in the README."""
import json
import re
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).parent


def blend(hex_color, page):
    """The color seen when a hex, possibly with transparency, lies over the page."""
    channels = [int(hex_color[i : i + 2], 16) / 255 for i in range(1, len(hex_color), 2)]
    alpha = channels.pop() if len(channels) == 4 else 1
    return [c * alpha + p * (1 - alpha) for c, p in zip(channels, page)]


def contrast(a, b):
    def luminance(rgb):
        r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    low, high = sorted((luminance(a), luminance(b)))
    return (high + 0.05) / (low + 0.05)


def check(name, text, background, least, page="#000000"):
    page = blend(page, [0, 0, 0])
    ratio = contrast(blend(text, page), blend(background, page))
    if ratio < least:
        raise SystemExit(f"{name} is only {ratio:.2f}:1, below {least}")


def variants():
    """Every accent in light and dark: its name, accent, mode and colors."""
    palette = json.loads((ROOT / "palette.json").read_text())
    roles = json.loads((ROOT / "src/roles.json").read_text())
    for accent, modes in palette["accent"].items():
        for mode, shades in modes.items():
            colors = {f"gray-{step}": color["hex"] for step, color in palette["gray"].items()}
            colors |= {name: color["hex"] for name, color in shades.items()}
            colors |= {name: color[mode]["hex"] for name, color in palette["signal"].items()}
            colors["highlight"] = palette["highlight"][mode]["hex"]
            # A role names another color, or is a hex of its own.
            colors |= {role: colors.get(value, value) for role, value in roles[mode].items()}
            yield f"Knurl {accent.title()} {mode.title()}", accent, mode, colors


def fill(template, colors):
    return re.sub(r"\{([a-z0-9-]+)\}", lambda match: colors[match[1]], template)


def link(theme):
    """Raycast's own page for a theme, which previews it and adds it to the app."""
    colors = ",".join(theme["colors"].values())
    fields = {key: value for key, value in theme.items() if key != "colors"} | {"colors": colors}
    return "https://ray.so/themes?" + urllib.parse.urlencode(fields, safe=",", quote_via=urllib.parse.quote)


template = (ROOT / "src/theme.json").read_text()
(ROOT / "themes").mkdir(exist_ok=True)
links = {}
for name, accent, mode, colors in variants():
    shades = json.loads(fill(template, colors))
    check(f"{name}: text", shades["text"], shades["background"], 7)
    check(f"{name}: text", shades["text"], shades["backgroundSecondary"], 7)
    # Raycast lays the selection over the page at a low strength.
    check(f"{name}: selected text", shades["text"], shades["selection"] + "33", 7, shades["background"])
    for key in "red orange yellow green blue purple magenta".split():
        check(f"{name}: {key}", shades[key], shades["background"], 4.5)
    theme = {"author": "Knurl", "authorUsername": "knurl-theme", "version": "1", "name": name, "appearance": mode, "colors": shades}
    (ROOT / f"themes/knurl-{accent}-{mode}.json").write_text(json.dumps(theme, indent=2) + "\n")
    links.setdefault(accent.title(), {})[mode] = link(theme)
    print(name)

rows = [f"| {accent} | [Add]({modes['light']}) | [Add]({modes['dark']}) |" for accent, modes in links.items()]
table = "\n".join(["| Sibling | Light | Dark |", "| --- | --- | --- |", *rows])
readme = ROOT / "README.md"
start, end = "<!-- links -->", "<!-- /links -->"
before, rest = readme.read_text().split(start)
readme.write_text(f"{before}{start}\n{table}\n{end}{rest.split(end)[1]}")
