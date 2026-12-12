"""Render the real demo transcript into a terminal-style PNG.

No fake GIF and no edited output: this runs ``shipwright demo`` and draws exactly
what came back. Re-run after changing behaviour.

    PYTHONPATH=src python3 scripts/make_demo_png.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

BG = (13, 17, 23)
CHROME = (22, 27, 34)
BORDER = (48, 54, 61)
FG = (201, 209, 217)
DIM = (139, 148, 158)
GREEN = (126, 231, 135)
RED = (255, 123, 114)
BLUE = (121, 192, 255)
YELLOW = (227, 179, 65)

PAD = 24
HEADER = 46
LINE_H = 21


def colour_for(line: str) -> tuple:
    stripped = line.strip()
    if stripped.startswith("---"):
        return GREEN
    if "confirmation_required" in stripped or "policy_denied" in stripped:
        return RED
    if '"changed"' in stripped or '"writes"' in stripped or "attach_build" in stripped:
        return BLUE
    if stripped.startswith(("Release plan", "Steps:", "Apps found")):
        return YELLOW
    if stripped.startswith(("$", "shipwright ·")):
        return GREEN
    return FG


def demo_lines() -> list[str]:
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), COLUMNS="120")
    return subprocess.run(
        [sys.executable, "-m", "shipwright", "demo"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()


def hero_lines(full: list[str]) -> list[str]:
    """The story: plan, refusal, apply. Full transcript still goes to demo.txt."""
    cut = next(i for i, line in enumerate(full) if line.startswith("Nothing has been changed"))
    hero = full[: cut + 1]
    start = next(i for i, line in enumerate(full) if line.startswith("--- Now pretend"))
    hero += [""] + full[start : start + 7]
    start = next(i for i, line in enumerate(full) if line.startswith("--- The user says yes"))
    hero += [""] + full[start : start + 14]
    while hero and not hero[-1].strip():
        hero.pop()
    return hero


def render(lines: list[str], out: Path, title: str) -> None:
    for size in (14, 13, 12):
        font = ImageFont.truetype(FONT, size)
        bold = ImageFont.truetype(FONT_BOLD, size)
        widest = max(font.getlength(line) for line in lines) if lines else 0
        width = int(min(max(900, widest + PAD * 2), 1240))
        if widest + PAD * 2 <= 1240:
            break

    height = HEADER + PAD + LINE_H * len(lines) + 44
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle([0, 0, width - 1, height - 1], radius=10, fill=BG, outline=BORDER)
    draw.rectangle([0, 0, width, HEADER], fill=CHROME)
    draw.rectangle([0, HEADER - 10, width, HEADER], fill=CHROME)
    draw.line([0, HEADER, width, HEADER], fill=BORDER)
    for cx, colour in ((22, (255, 95, 86)), (42, (255, 189, 46)), (62, (39, 201, 63))):
        draw.ellipse([cx - 6, 17, cx + 6, 29], fill=colour)

    small = ImageFont.truetype(FONT, 12)
    draw.text((width / 2, HEADER / 2), title, font=small, fill=DIM, anchor="mm")

    y = HEADER + PAD
    for line in lines:
        if line.strip().startswith("---"):
            draw.text((PAD, y), line, font=bold, fill=colour_for(line))
        else:
            draw.text((PAD, y), line, font=font, fill=colour_for(line))
        y += LINE_H

    image.save(out, optimize=True)
    print(f"wrote {out.relative_to(ROOT)} ({width}x{height}, {len(lines)} lines)")


def main() -> int:
    ASSETS.mkdir(exist_ok=True)
    full = demo_lines()
    (ASSETS / "demo.txt").write_text("\n".join(["$ shipwright demo", ""] + full) + "\n", encoding="utf-8")
    render(["$ shipwright demo", ""] + hero_lines(full), ASSETS / "demo.png", "shipwright demo — offline fixtures, no credentials")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())