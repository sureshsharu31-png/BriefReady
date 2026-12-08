#!/usr/bin/env python3
"""WCAG 2.1 contrast check for the BriefReady palette.

Reads colours from frontend/css/style.css instead of hard-coding them, so a
palette change that breaks readability fails here rather than in a review.

Run from the repository root:

    python scripts/check_contrast.py

Exits 0 when every pair reaches 4.5:1 (WCAG AA for normal text).
"""

import re
import sys
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "style.css"

AA_NORMAL = 4.5

# Pairs that actually appear in the interface: (foreground, background, where).
PAIRS = [
    ("--text", "--surface", "body text on cards"),
    ("--text", "--background", "body text on the page"),
    ("--muted", "--surface", "secondary text on cards"),
    ("--muted", "--background", "secondary text on the page"),
    ("--primary", "--surface", "links and headings"),
    ("--surface", "--primary", "button text"),
    ("--surface", "--primary-dark", "button hover text"),
    ("--success", "--confirmed-bg", "confirmed badge"),
    ("--warning", "--unclear-bg", "unclear and medium-risk badge"),
    ("--danger", "--danger-bg", "conflict and high-risk badge"),
    ("--unverified-fg", "--unverified-bg", "unverified badge"),
    ("--proposed-fg", "--proposed-bg", "proposed badge"),
    ("--neutral-fg", "--neutral-bg", "neutral badge"),
]

# Badge colours live in their own rules rather than :root, so they are named
# here and resolved from the stylesheet.
BADGE_VARS = {
    "--danger-bg": ".badge-conflict",
    "--unverified-fg": ".badge-unverified",
    "--unverified-bg": ".badge-unverified",
    "--proposed-fg": ".badge-proposed",
    "--proposed-bg": ".badge-proposed",
    "--neutral-fg": ".badge-category",
    "--neutral-bg": ".badge-category",
}


def read_css():
    if not CSS.is_file():
        sys.exit(f"Cannot find {CSS}")

    return CSS.read_text(encoding="utf-8")


def root_vars(css):
    block = re.search(r":root\s*\{(.*?)\}", css, re.S)

    if not block:
        sys.exit("No :root block in the stylesheet")

    return dict(re.findall(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{6})", block.group(1)))


def rule_colors(css, selector):
    """Return the background and color declared in one selector's block."""

    # The selector may be part of a comma-separated list, so allow anything up
    # to the opening brace.
    block = re.search(
        re.escape(selector) + r"[^{]*\{([^}]*)\}", css, re.S
    )

    if not block:
        return None, None

    body = block.group(1)

    def value(prop):
        match = re.search(
            prop + r"\s*:\s*(#[0-9a-fA-F]{6}|var\((--[\w-]+)\))", body
        )

        return match.group(1) if match else None

    return value("background"), value("color")


def resolve(name, variables, css):
    """Look up a colour by variable name, falling back to its badge rule."""

    if name in variables:
        return variables[name]

    selector = BADGE_VARS.get(name)

    if not selector:
        return None

    background, color = rule_colors(css, selector)
    picked = color if name.endswith("-fg") else background

    if picked and picked.startswith("#"):
        return picked

    return None


def luminance(hex_color):
    value = hex_color.lstrip("#")
    channels = [int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)]

    def linear(channel):
        if channel <= 0.03928:
            return channel / 12.92

        return ((channel + 0.055) / 1.055) ** 2.4

    red, green, blue = (linear(channel) for channel in channels)

    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first, second):
    a, b = luminance(first), luminance(second)
    lighter, darker = max(a, b), min(a, b)

    return (lighter + 0.05) / (darker + 0.05)


def main():
    css = read_css()
    variables = root_vars(css)

    failures = 0

    print("BriefReady - WCAG 2.1 AA contrast (normal text needs 4.5:1)")
    print("=" * 68)

    for fg_name, bg_name, where in PAIRS:
        fg = resolve(fg_name, variables, css)
        bg = resolve(bg_name, variables, css)

        if not fg or not bg:
            print(f"SKIP {where}: could not resolve {fg_name} / {bg_name}")
            failures += 1
            continue

        ratio = contrast(fg, bg)
        status = "PASS" if ratio >= AA_NORMAL else "FAIL"

        if ratio < AA_NORMAL:
            failures += 1

        print(f"{status} {ratio:5.2f}:1  {where}  ({fg} on {bg})")

    print("=" * 68)

    if failures:
        print(f"{failures} pair(s) below {AA_NORMAL}:1 or unresolved")
        return 1

    print(f"All {len(PAIRS)} pairs pass at {AA_NORMAL}:1 or better")

    return 0


if __name__ == "__main__":
    sys.exit(main())
