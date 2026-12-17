#!/usr/bin/env python3
"""Draw each bug's red box and number on its screenshot.

A reader of the pull request must see where a bug is. The box comes from the
boxes file that qa-shot.ts saved with the screenshot, so it sits on the real
part of the page. Nobody reads a place off the picture by eye.

    mark_bugs.py --run <run folder> --draft <draft.json>

For each bug of the draft that has `screenshot` and `box`, it writes
`bug-<number>.png` in the run folder and prints its path. A tall page is cut to
the screen around the box, so the box stays easy to see.

Exit: 0 done, 2 bad input, 4 Pillow is missing.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

EXIT_INPUT, EXIT_NO_TOOL = 2, 4

RED = (214, 48, 49)
LABEL_TEXT = (255, 245, 245)
# All in CSS pixels. The boxes file gives the scale of the screenshot.
LINE, SPACE_AROUND, LABEL_SIZE, LABEL_PAD = 3, 6, 18, 5
SHOWN_HEIGHT, SHOWN_AROUND = 720, 160


class Fail(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


def part_of(screenshot: Path, number: object, label: str) -> tuple[dict, float]:
    boxes_file = screenshot.with_suffix(".boxes.json")
    try:
        boxes = json.loads(boxes_file.read_text())
        parts, scale = boxes["parts"], float(boxes["scale"])
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise Fail(EXIT_INPUT, f"{label}: cannot read {boxes_file}: {error}. Take the screenshot with qaShot.")
    if isinstance(number, bool) or not isinstance(number, int) or not 0 <= number < len(parts):
        raise Fail(EXIT_INPUT, f"{label}: box must be the `n` of one part in {boxes_file.name} (0 to {len(parts) - 1})")
    return parts[number], scale


def shown_rows(image_height: int, top: int, bottom: int, scale: float) -> tuple[int, int]:
    """The rows of a tall page to keep: one screen, with the box in the middle."""
    height = int(max(SHOWN_HEIGHT * scale, bottom - top + 2 * SHOWN_AROUND * scale))
    if height >= image_height:
        return 0, image_height
    first = max(0, min((top + bottom - height) // 2, image_height - height))
    return first, first + height


def mark(screenshot: Path, part: dict, scale: float, number: int, out: Path) -> None:
    try:
        from PIL import Image, ImageDraw, ImageFont
        font = ImageFont.load_default(size=int(LABEL_SIZE * scale))
    except (ImportError, TypeError):
        raise Fail(EXIT_NO_TOOL, "Pillow 10.1 or newer is needed to mark a screenshot. Run: pip install pillow")
    try:
        image = Image.open(screenshot).convert("RGB")
    except OSError as error:
        raise Fail(EXIT_INPUT, f"bug {number}: cannot read {screenshot}: {error}")
    space = SPACE_AROUND * scale
    left = max(0, int(part["x"] * scale - space))
    top = max(0, int(part["y"] * scale - space))
    right = min(image.width - 1, int((part["x"] + part["width"]) * scale + space))
    bottom = min(image.height - 1, int((part["y"] + part["height"]) * scale + space))
    if right <= left or bottom <= top:
        raise Fail(EXIT_INPUT, f"bug {number}: part {part['n']} is outside {screenshot.name}")
    draw = ImageDraw.Draw(image)
    draw.rectangle((left, top, right, bottom), outline=RED, width=max(2, int(LINE * scale)))

    text, pad = f"Bug {number}", int(LABEL_PAD * scale)
    text_left, text_top, text_right, text_bottom = draw.textbbox((0, 0), text, font=font)
    label_width, label_height = text_right - text_left + 2 * pad, text_bottom - text_top + 2 * pad
    first_row, last_row = shown_rows(image.height, top, bottom, scale)
    # The label sits on top of the box, else under it, so it never covers the bug.
    # A box as tall as the picture leaves no room: then it sits inside the top edge.
    if top - label_height >= first_row:
        label_top = top - label_height
    elif bottom + label_height <= last_row:
        label_top = bottom
    else:
        label_top = top
    label_left = min(left, image.width - label_width)
    draw.rectangle((label_left, label_top, label_left + label_width, label_top + label_height), fill=RED)
    draw.text((label_left + pad - text_left, label_top + pad - text_top), text, font=font, fill=LABEL_TEXT)
    image.crop((0, first_row, image.width, last_row)).save(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--draft", required=True, type=Path)
    args = parser.parse_args()
    run = args.run.resolve()
    try:
        try:
            bugs = json.loads(args.draft.read_text()).get("bugs") or []
        except (OSError, ValueError, AttributeError) as error:
            raise Fail(EXIT_INPUT, f"cannot read the draft {args.draft}: {error}")
        for bug in bugs:
            number, screenshot, box = bug.get("number"), bug.get("screenshot"), bug.get("box")
            if not screenshot or box is None:
                continue
            if isinstance(number, bool) or not isinstance(number, int) or number < 1:
                raise Fail(EXIT_INPUT, f"a bug with a screenshot needs a whole number, not {number!r}")
            picture = (run / str(screenshot)).resolve()
            part, scale = part_of(picture, box, f"bug {number}")
            out = run / f"bug-{number}.png"
            mark(picture, part, scale, number, out)
            print(out)
    except Fail as failure:
        print(f"FAIL {failure}", file=sys.stderr)
        return failure.code
    return 0


if __name__ == "__main__":
    sys.exit(main())
