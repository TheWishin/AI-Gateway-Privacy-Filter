#!/usr/bin/env python3
"""WCAG contrast check for the Gateway AI design tokens.

Spike code (concept phase), standard library only. Not product code.

What it does:
  1. Parses tokens.css and reads the color tokens for light and dark.
  2. Compares them with the charter color table (expected values below).
  3. Verifies that both dark copies (media query, data-theme) are identical.
  4. Computes WCAG 2.x contrast ratios for the foreground/background matrix.
  5. Checks the list of approved pairings against their thresholds.
  6. Optionally verifies a probe page (embedded tokens and printed ratios).

Usage:
  python3 contrast_check.py [--css PATH] [--probe PATH]

Exit code 0: tokens match the charter and every approved pairing passes.
Exit code 1: any deviation.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PREFIX = "--gw-color-"

# Charter section 12 (12 roles) plus 3 companion roles from the LeLu design principles.
EXPECTED = {
    "light": {
        "page": "#F6F5F0", "surface": "#FFFFFF", "text": "#101915",
        "text-muted": "#4A554F", "brand": "#1F4633", "on-brand": "#FFFFFF",
        "header": "#12271D", "accent-soft": "#DCE9DF", "line": "#D8DFD9",
        "field-border": "#767F7A", "danger": "#B3271E", "focus": "#B3271E",
        "on-header": "#E8F1EC", "on-danger": "#FFFFFF", "focus-on-header": "#B4F5DC",
    },
    "dark": {
        "page": "#0D1411", "surface": "#151F1A", "text": "#E8F1EC",
        "text-muted": "#A5B5AD", "brand": "#7ECBA8", "on-brand": "#0D1411",
        "header": "#0A120F", "accent-soft": "#223B2D", "line": "#34473B",
        "field-border": "#8D9E94", "danger": "#F08A7C", "focus": "#B4F5DC",
        "on-header": "#E8F1EC", "on-danger": "#0D1411", "focus-on-header": "#B4F5DC",
    },
}

TEXT = 4.5      # WCAG 1.4.3 normal text
NON_TEXT = 3.0  # WCAG 1.4.11 control boundaries, focus indicators

# Matrix required by the work package: 8 foregrounds on 4 backgrounds.
MATRIX_FG = [
    ("text", TEXT), ("text-muted", TEXT), ("brand", TEXT), ("on-brand", TEXT),
    ("danger", TEXT), ("focus", NON_TEXT), ("field-border", NON_TEXT), ("line", NON_TEXT),
]
MATRIX_BG = ["page", "surface", "accent-soft", "header"]

# Approved pairings (foreground, background, threshold). These must pass in both themes.
APPROVED = [
    ("text", "page", TEXT), ("text", "surface", TEXT), ("text", "accent-soft", TEXT),
    ("text-muted", "page", TEXT), ("text-muted", "surface", TEXT),
    ("text-muted", "accent-soft", TEXT),
    ("brand", "page", TEXT), ("brand", "surface", TEXT), ("brand", "accent-soft", TEXT),
    ("on-brand", "brand", TEXT),
    ("danger", "page", TEXT), ("danger", "surface", TEXT),
    ("on-danger", "danger", TEXT),
    ("on-header", "header", TEXT),
    ("focus", "page", NON_TEXT), ("focus", "surface", NON_TEXT),
    ("focus", "accent-soft", NON_TEXT),
    ("focus-on-header", "header", NON_TEXT),
    ("field-border", "page", NON_TEXT), ("field-border", "surface", NON_TEXT),
    ("field-border", "accent-soft", NON_TEXT),
    # brand as a border (3:1) needs no extra rows: the 4.5:1 text rows above cover it.
]

# Extra pairs worth knowing (reported, not enforced).
INFO = [
    ("danger", "accent-soft", TEXT),
    ("focus", "brand", NON_TEXT),
    ("focus", "danger", NON_TEXT),
    ("focus", "field-border", NON_TEXT),
    ("focus-on-header", "brand", NON_TEXT),
    ("surface", "page", NON_TEXT),
    ("accent-soft", "surface", NON_TEXT),
    ("accent-soft", "page", NON_TEXT),
    ("line", "header", NON_TEXT),
]


def channel(value: int) -> float:
    """Linearize one sRGB channel (WCAG 2.x relative luminance definition)."""
    c = value / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(fg: str, bg: str) -> float:
    hi, lo = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def floor2(ratio: float) -> float:
    """Round down to 2 decimals so a value just below a threshold never shows as passing."""
    # The tiny epsilon only absorbs float noise (e.g. 4.5 stored as 4.4999999...).
    return int(ratio * 100 + 1e-9) / 100.0


def parse_color_blocks(css: str) -> dict[str, list[dict[str, str]]]:
    """Return color token maps grouped as light / dark-media / dark-attr."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    groups: dict[str, list[dict[str, str]]] = {"light": [], "dark-media": [], "dark-attr": []}
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        tokens = {
            name: value.upper()
            for name, value in re.findall(
                re.escape(PREFIX) + r"([a-z-]+)\s*:\s*(#[0-9A-Fa-f]{6})\s*;", body)
        }
        if not tokens:
            continue
        if ':not([data-theme="light"])' in selector:
            groups["dark-media"].append(tokens)
        elif 'data-theme="dark"' in selector:
            groups["dark-attr"].append(tokens)
        else:
            groups["light"].append(tokens)
    return groups


def check_tokens(css: str, label: str) -> tuple[dict[str, dict[str, str]], list[str]]:
    errors: list[str] = []
    for banned in ("@import", "@font-face", "url("):
        if banned in re.sub(r"/\*.*?\*/", "", css, flags=re.S):
            errors.append(f"{label}: forbidden construct {banned}")
    groups = parse_color_blocks(css)
    for name, blocks in groups.items():
        if len(blocks) != 1:
            errors.append(f"{label}: expected exactly 1 block for {name}, found {len(blocks)}")
    if errors:
        return {}, errors
    light = groups["light"][0]
    dark = groups["dark-attr"][0]
    if groups["dark-media"][0] != dark:
        errors.append(f"{label}: dark values differ between media query and data-theme")
    for theme, found in (("light", light), ("dark", dark)):
        for token, want in EXPECTED[theme].items():
            got = found.get(token)
            if got != want:
                errors.append(f"{label}: {theme} {token} is {got}, charter says {want}")
        for token in sorted(set(found) - set(EXPECTED[theme])):
            errors.append(f"{label}: {theme} has unknown color token {token}")
    return {"light": light, "dark": dark}, errors


def verdict(ratio: float, threshold: float) -> str:
    return "pass" if ratio >= threshold else "FAIL"


def print_matrix(palette: dict[str, dict[str, str]]) -> None:
    for theme in ("light", "dark"):
        colors = palette[theme]
        print(f"\nMatrix {theme} (ratio verdict; threshold per row)")
        head = (f"{'foreground':<14}{'min':>5}  "
                + "".join(f"{bg:<14}" for bg in MATRIX_BG)).rstrip()
        print(head)
        print("-" * len(head))
        for fg, threshold in MATRIX_FG:
            cells = []
            for bg in MATRIX_BG:
                ratio = contrast(colors[fg], colors[bg])
                cells.append(f"{floor2(ratio):>5.2f} {verdict(ratio, threshold):<8}")
            print(f"{fg:<14}{threshold:>5.1f}  " + "".join(cells).rstrip())


def print_pairs(title: str, pairs: list[tuple[str, str, float]],
                palette: dict[str, dict[str, str]]) -> int:
    print(f"\n{title}")
    head = f"{'foreground':<17}{'background':<14}{'min':>5}  {'light':<14}{'dark':<14}"
    print(head.rstrip())
    print("-" * len(head.rstrip()))
    failures = 0
    for fg, bg, threshold in pairs:
        cells = []
        for theme in ("light", "dark"):
            ratio = contrast(palette[theme][fg], palette[theme][bg])
            result = verdict(ratio, threshold)
            failures += result == "FAIL"
            cells.append(f"{floor2(ratio):>5.2f} {result:<8}")
        print(f"{fg:<17}{bg:<14}{threshold:>5.1f}  " + "".join(cells).rstrip())
    return failures


def check_probe(path: Path, palette: dict[str, dict[str, str]]) -> list[str]:
    """Verify embedded tokens and every printed ratio of the probe page."""
    html = path.read_text(encoding="utf-8")
    errors: list[str] = []
    style = "\n".join(re.findall(r"<style>(.*?)</style>", html, flags=re.S))
    embedded, token_errors = check_tokens(style, "probe")
    errors.extend(token_errors)
    if embedded and embedded != palette:
        errors.append("probe: embedded color tokens differ from tokens.css")
    rows = re.findall(
        r'data-theme-row="(light|dark)"\s+data-fg="([a-z-]+)"\s+data-bg="([a-z-]+)"\s+'
        r'data-ratio="([0-9.]+)"\s+data-verdict="(pass|fail)"', html)
    if not rows:
        errors.append("probe: no contrast rows found")
    for theme, fg, bg, shown, shown_verdict in rows:
        ratio = contrast(palette[theme][fg], palette[theme][bg])
        if f"{floor2(ratio):.2f}" != shown:
            errors.append(f"probe: {theme} {fg} on {bg} shows {shown}, "
                          f"computed {floor2(ratio):.2f}")
        threshold = NON_TEXT if fg in ("focus", "focus-on-header", "field-border", "line") \
            else TEXT
        if verdict(ratio, threshold).lower() != shown_verdict:
            errors.append(f"probe: {theme} {fg} on {bg} shows verdict {shown_verdict}")
    for theme in ("light", "dark"):
        for token, value in palette[theme].items():
            match = re.search(rf'data-swatch="{theme}:{token}:{value}">(.*?)</li>', html, flags=re.S)
            if not match:
                errors.append(f"probe: swatch missing for {theme} {token} {value}")
                continue
            # Each swatch prints its contrast to page and surface as text; verify both numbers.
            shown = re.search(r"Kontrast zu Grund ([0-9.]+):1, zu Karte ([0-9.]+):1", match.group(1))
            want = tuple(f"{floor2(contrast(value, palette[theme][bg])):.2f}"
                         for bg in ("page", "surface"))
            if not shown or shown.groups() != want:
                errors.append(f"probe: swatch {theme} {token} shows "
                              f"{shown.groups() if shown else 'no ratio'}, computed {want}")
    print(f"\nProbe {path.name}: {len(rows)} contrast rows and "
          f"{sum(len(v) for v in palette.values())} swatches (with ratios) checked, "
          f"{len(errors)} problem(s)")
    return errors


def main() -> int:
    here = Path(__file__).resolve().parent
    default_css = here.parents[3] / "docs" / "ux" / "designsystem" / "tokens.css"
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--css", type=Path, default=default_css)
    parser.add_argument("--probe", type=Path, default=None)
    args = parser.parse_args()

    print("Gateway AI token contrast check (WCAG 2.x relative luminance)")
    print(f"Source: {args.css.name}")
    palette, errors = check_tokens(args.css.read_text(encoding="utf-8"), "tokens.css")
    if not palette:
        for line in errors:
            print(f"ERROR {line}")
        return 1
    print(f"Tokens: {len(palette['light'])} light, {len(palette['dark'])} dark, "
          f"{len(errors)} deviation(s) from the charter table")

    # Self-test with the known extremes of the formula.
    assert abs(contrast("#000000", "#FFFFFF") - 21.0) < 1e-9
    assert abs(contrast("#FFFFFF", "#FFFFFF") - 1.0) < 1e-9
    assert floor2(contrast("#777777", "#FFFFFF")) == 4.47  # well-known near miss

    print_matrix(palette)
    failures = print_pairs("Approved pairings (enforced)", APPROVED, palette)
    print_pairs("Further pairs (information only)", INFO, palette)
    if args.probe:
        errors.extend(check_probe(args.probe, palette))

    for line in errors:
        print(f"ERROR {line}")
    ok = failures == 0 and not errors
    print(f"\nResult: {len(APPROVED)} approved pairings x 2 themes, {failures} failure(s), "
          f"{len(errors)} error(s) -> {'OK' if ok else 'NOT OK'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
