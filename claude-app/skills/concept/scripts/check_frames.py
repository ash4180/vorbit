#!/usr/bin/env python3
"""Check concept frames and canvas prototypes before they are published.

Use: check_frames.py <file> [<file> ...]

Give the files of one row in reading order. Prints one line per problem and
exits 1 when any file breaks a rule. The rules are in references/frame-rules.md,
references/prototype-rules.md and references/screen-source.md.
Standard library only, so the scripts folder can be copied.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from screen_source import Design, check_design, check_sheet, load_sheet  # noqa: E402

FRAME_WIDTH = 1280
FRAME_HEIGHT = 760
ROOTS = ("frame", "prototype")
KINDS = ("today", "idea", "pick", "result", "bug", "compare")
BUG_KINDS = ("bug", "compare")
FIXED_CHIP = {"today": "Today", "pick": "My pick"}
BUG_CHIP = re.compile(r"Bug (\d+)(, old)?")
COMPARE_CHIP = re.compile(r"Bug (\d+) compare")
VERDICT_CHIPS = frozenset(("must fix", "blocker", "works", "bug", "old bug", "no bug"))
VERDICT_WORDS = re.compile(r"\b(?:must fix|blocker)\b", re.IGNORECASE)
SLOTS = (
    "chip",
    "title",
    "subtitle",
    "drawing",
    "tile",
    "tile-picture",
    "tile-title",
    "tile-line",
    "loop-badge",
)
TEXT_SLOTS = ("chip", "title", "subtitle", "tile-title", "tile-line")
PICTURE_SLOTS = ("drawing", "tile-picture")
MOTIONS = ("loop", "none")
NO_SOURCE = "none"
# The copy of a real screen, made by screen_copy.mjs. Its words are the product's, so no word limit counts them.
COPIED_SCREEN = "copied-screen"

MAX_CHIP_WORDS = 3
MAX_TITLE_WORDS = 8
MAX_SUBTITLE_WORDS = 16
MAX_TILES = 4
TILE_TITLE_WORDS = (2, 4)
MAX_TILE_LINE_WORDS = 14
MAX_OWN_WORDS = 60
MIN_DRAWING_ELEMENTS = 8
MAX_DRAWING_TEXT_WORDS = 25
SENTENCE_WORDS = 9
MAX_DRAWING_SENTENCES = 4
STEP_COUNT = (2, 4)
STEP_NUMBER = re.compile(r"\s*(\d+)\b")
HIDDEN_STYLE = re.compile(
    r"(?:^|;)\s*(?:opacity\s*:\s*(?:0+(?:\.0*)?|\.0+)\s*(?:!important\s*)?(?:;|$)"
    r"|visibility\s*:\s*hidden|display\s*:\s*none)",
    re.IGNORECASE,
)

VOID_TAGS = frozenset(
    "area base br col embed hr img input link meta source track wbr".split()
)
SILENT_TAGS = frozenset(("script", "style", "head", "title"))
PICTURE_TAGS = frozenset(("img", "svg", "canvas", "video"))
HOLE = re.compile(r"\{\{(.*?)\}\}", re.DOTALL)
PLAIN_HOLE = re.compile(r"\s*[\w$]+(?:\.[\w$]+)*\s*")
ARTBOARD_LINK = re.compile(r"\.dc\.html(?:[#?].*)?$")


def count_words(text: str) -> int:
    return sum(1 for token in text.split() if re.search(r"\w", token))


def _events(values: dict[str, str]) -> list[str]:
    return [value for name, value in values.items() if name.startswith("on") and HOLE.search(value)]


@dataclass
class Tile:
    tag: str = ""
    at: str | None = None
    reacts: bool = False
    picture_elements: int = 0
    has_picture: bool = False
    title: str = ""
    line: str = ""
    bug: bool = False


@dataclass(frozen=True)
class BugLabel:
    number: int
    old: bool = False
    compare: bool = False


@dataclass
class Control:
    tag: str
    reacts: bool
    idle: bool
    label: str = ""


@dataclass
class Frame:
    roots: list[str] = field(default_factory=list)
    kind: str = ""
    style: str = ""
    source: str | None = None
    text: dict[str, list[str]] = field(default_factory=lambda: {s: [] for s in TEXT_SLOTS})
    drawings: int = 0
    drawing_elements: int = 0
    drawing_has_picture: bool = False
    drawing_motion: str = ""
    drawing_texts: list[str] = field(default_factory=list)
    drawing_layers: int = 0
    hidden_layers: int = 0
    loop_badges: int = 0
    badge_buttons: int = 0
    badges_on_design: int = 0
    tiles: list[Tile] = field(default_factory=list)
    stray_words: int = 0
    marks_on_design: int = 0
    unknown_slots: list[str] = field(default_factory=list)
    slots_used: int = 0
    broken_tags: int = 0
    design: Design = field(default_factory=Design)
    controls: list[Control] = field(default_factory=list)
    handlers: list[str] = field(default_factory=list)
    artboard_links: int = 0
    buttons_in_links: int = 0
    bad_holes: list[str] = field(default_factory=list)
    hintless: list[str] = field(default_factory=list)
    script: str = ""

    @property
    def root(self) -> str:
        return self.roots[0] if len(self.roots) == 1 else ""

    @property
    def chip(self) -> str:
        return " ".join(" ".join(self.text["chip"]).split())


class FrameReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.frame = Frame()
        self.stack: list[tuple[str, str]] = []

    def _inside(self, *slots: str) -> bool:
        return any(slot in slots for _, slot in self.stack)

    def _in_tag(self, *tags: str) -> bool:
        return any(tag in tags for tag, _ in self.stack)

    def _on_design(self) -> bool:
        if self._inside("loop-badge"):
            return False
        return self._inside("prototype", *PICTURE_SLOTS)

    def _note_holes(self, text: str) -> None:
        for hole in HOLE.findall(text):
            if not PLAIN_HOLE.fullmatch(hole):
                self.frame.bad_holes.append(hole.strip())

    def _open(self, tag: str, attrs: list[tuple[str, str | None]], push: bool) -> None:
        values = {name: value or "" for name, value in attrs}
        slot = values.get("data-cf", "")
        frame = self.frame
        on_design = self._inside(*PICTURE_SLOTS)

        if self._inside("drawing"):
            frame.drawing_elements += 1
            frame.drawing_has_picture |= tag in PICTURE_TAGS
        if self.stack and self.stack[-1][1] == "drawing":
            frame.drawing_layers += 1
            frame.hidden_layers += bool(HIDDEN_STYLE.search(values.get("style", "")))
        if self._inside("tile-picture") and frame.tiles:
            frame.tiles[-1].picture_elements += 1
        for value in values.values():
            self._note_holes(value)
        frame.slots_used += slot in SLOTS

        if slot in ROOTS:
            frame.roots.append(slot)
            frame.kind = values.get("data-cf-kind", "")
            frame.style = values.get("style", "")
            frame.source = values.get("data-cf-source")
        elif slot and slot not in SLOTS:
            frame.unknown_slots.append(slot)
        elif slot == "loop-badge":
            if on_design or self._inside("tile", "loop-badge"):
                frame.badges_on_design += 1
            else:
                frame.loop_badges += 1
                frame.badge_buttons += tag == "button" and bool(_events(values))
        elif slot and on_design:
            frame.marks_on_design += 1
        elif slot == "drawing":
            frame.drawings += 1
            frame.drawing_motion = values.get("data-cf-motion", "")
        elif slot == "tile":
            frame.tiles.append(
                Tile(tag, values.get("data-cf-at"), bool(_events(values)), bug="data-cf-bug" in values)
            )
        elif slot == "tile-picture" and frame.tiles:
            frame.tiles[-1].has_picture = True

        if slot == "prototype" or (slot not in SLOTS and self._on_design()):
            frame.design.add_element(values)
        self._note_control(tag, values)
        if push:
            self.stack.append((tag, COPIED_SCREEN if "data-cf-screen" in values else slot))

    def _note_control(self, tag: str, values: dict[str, str]) -> None:
        frame = self.frame
        events = _events(values)
        frame.handlers += [hole.strip() for value in events for hole in HOLE.findall(value)]
        href = values.get("href", "")
        if tag == "a" and ARTBOARD_LINK.search(href):
            frame.artboard_links += 1
        if tag == "button" and self._in_tag("a"):
            frame.buttons_in_links += 1
        if tag in ("button", "a"):
            reacts = bool(events) or (tag == "a" and bool(href)) or self._in_tag("a")
            idle = "disabled" in values or "data-cf-idle" in values
            frame.controls.append(Control(tag, reacts, idle, values.get("aria-label", "")))
        if tag == "sc-if" and "hint-placeholder-val" not in values:
            frame.hintless.append("sc-if needs hint-placeholder-val")
        if tag == "sc-for" and "hint-placeholder-count" not in values:
            frame.hintless.append("sc-for needs hint-placeholder-count")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._open(tag, attrs, push=tag not in VOID_TAGS)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._open(tag, attrs, push=False)

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                self.frame.broken_tags += len(self.stack) - 1 - index
                del self.stack[index:]
                return
        if tag not in VOID_TAGS:
            self.frame.broken_tags += 1

    def handle_data(self, data: str) -> None:
        frame = self.frame
        if self._in_tag("script"):
            frame.script += data
            return
        if not data.strip() or self._in_tag(*SILENT_TAGS):
            return
        self._note_holes(data)
        if self._in_tag("button", "a") and frame.controls and not frame.controls[-1].label:
            frame.controls[-1].label = " ".join(data.split())
        if self._inside("loop-badge"):
            return
        if self._inside("drawing"):
            if not self._inside(COPIED_SCREEN):
                frame.drawing_texts.append(data)
            return
        if self._inside("tile-picture", "prototype"):
            return
        for _, slot in reversed(self.stack):
            if slot in ("tile-title", "tile-line") and frame.tiles:
                tile = frame.tiles[-1]
                if slot == "tile-title":
                    tile.title += " " + data
                else:
                    tile.line += " " + data
                frame.text[slot].append(data)
                return
            if slot in TEXT_SLOTS:
                frame.text[slot].append(data)
                return
        frame.stray_words += count_words(data)


def _style_px(style: str, name: str) -> int | None:
    match = re.search(rf"(?:^|;)\s*{name}\s*:\s*(\d+)px", style)
    return int(match.group(1)) if match else None


def read_frame(source: str) -> Frame:
    reader = FrameReader()
    reader.feed(source)
    reader.close()
    reader.frame.broken_tags += len(reader.stack)
    return reader.frame


def _check_source(frame: Frame, folder: Path | None) -> list[str]:
    if frame.source is None or not frame.source.strip():
        return [
            "the root must say data-cf-source: the path of the screen source file, "
            f'or "{NO_SOURCE}" for a fresh idea with no code yet.'
        ]
    if frame.source == NO_SOURCE:
        return []
    sheet, problems = load_sheet((folder or Path.cwd()) / frame.source)
    if sheet is None:
        return problems
    return check_sheet(sheet) + check_design(sheet, frame.design)


def _check_motion(frame: Frame, lowered: str) -> list[str]:
    if frame.drawing_motion not in MOTIONS:
        return [
            'the drawing must say data-cf-motion="loop" or data-cf-motion="none". '
            "A flow, an interaction or a change of state must loop."
        ]
    if frame.drawing_motion == "none":
        if frame.loop_badges:
            return ['the loop badge needs data-cf-motion="loop".']
        if any(tile.at is not None for tile in frame.tiles):
            return ['a card with data-cf-at needs data-cf-motion="loop". A still frame has no steps to show.']
        return []
    problems: list[str] = []
    if "@keyframes" not in lowered or "infinite" not in lowered:
        problems.append("a loop drawing needs a demo that loops (@keyframes, and animation ... infinite).")
    if "prefers-reduced-motion" not in lowered:
        problems.append("a loop drawing needs a prefers-reduced-motion rule that stops the motion.")
    if frame.drawing_layers and frame.hidden_layers == frame.drawing_layers:
        problems.append(
            "every layer of the loop drawing starts hidden (opacity 0, visibility hidden or display none). "
            "The canvas turns animation off while someone edits, so the drawing goes blank. Leave step 1 shown."
        )
    if frame.loop_badges != 1:
        problems.append("a loop frame needs exactly one loop badge at its top right, so the viewer knows it moves.")
    elif not frame.badge_buttons:
        problems.append(
            "the loop badge must be a <button> with a handler, so the viewer can stop and play the loop."
        )
    return problems + _check_step_cards(frame) + _check_loop_script(frame)


LOOP_SCRIPT = """
class Component extends DCLogic {
state = { playing: true };
demo(event) {
return event.currentTarget.closest('[data-cf="frame"]').getAnimations({ subtree: true });
}
renderVals() {
return {
badge: this.state.playing ? 'Stop the loop' : 'Play the loop',
dot: this.state.playing ? '#3ecf8e' : '#5b5e68',
toggle: (event) => {
const playing = !this.state.playing;
const parts = this.demo(event);
const at = parts.length ? parts[0].currentTime : 0;
parts.forEach((part) => { part.currentTime = at; playing ? part.play() : part.pause(); });
this.setState({ playing: playing });
},
showStep: (event) => {
const at = Number(event.currentTarget.dataset.cfAt) * 1000;
this.demo(event).forEach((part) => { part.pause(); part.currentTime = at; });
this.setState({ playing: false });
}
};
}
}
"""


def _script_lines(script: str) -> list[str]:
    return [line.strip() for line in script.splitlines() if line.strip()]


def _check_loop_script(frame: Frame) -> list[str]:
    if _script_lines(frame.script) == _script_lines(LOOP_SCRIPT):
        return []
    return [
        "the script is not the loop script. Copy the script of examples/frame-motion.dc.html as it is, "
        "so Play puts every part of the demo back in step."
    ]


def _check_step_cards(frame: Frame) -> list[str]:
    low, high = STEP_COUNT
    if not low <= len(frame.tiles) <= high:
        return [f"a loop frame needs {low} to {high} cards, one per step, in step order. It has {len(frame.tiles)}."]
    problems: list[str] = []
    times: list[float] = []
    step_numbers: list[int] = []
    for number, tile in enumerate(frame.tiles, start=1):
        if tile.tag != "button" or not tile.reacts:
            problems.append(
                f"card {number} must be a <button> with a handler, so a click shows step {number}."
            )
        try:
            times.append(float(tile.at or ""))
        except ValueError:
            problems.append(
                f"card {number} needs data-cf-at: the second of the loop where step {number} holds still."
            )
        match = STEP_NUMBER.match(tile.title)
        if match:
            step_numbers.append(int(match.group(1)))
        else:
            problems.append(f'card {number} title must start with its step number, such as "2 · Pick Custom".')
    if not problems and any(late != early + 1 for early, late in zip(step_numbers, step_numbers[1:])):
        problems.append("the step numbers on the cards must count up by one, such as 1, 2, 3.")
    if not problems and (times[0] < 0 or any(late <= early for early, late in zip(times, times[1:]))):
        problems.append("the data-cf-at times of the cards must go up, from the first step to the last.")
    return problems + _check_handlers(frame)


def _check_handlers(frame: Frame) -> list[str]:
    problems: list[str] = []
    if "class Component extends DCLogic" not in frame.script:
        problems.append("the script must hold `class Component extends DCLogic`.")
    for handler in dict.fromkeys(frame.handlers):
        name = handler.split(".")[-1]
        if not re.search(rf"\b{re.escape(name)}\b", frame.script):
            problems.append(f'the handler "{handler}" is not in the script. The click would do nothing.')
    return problems


def _check_concept(frame: Frame, source: str) -> list[str]:
    problems: list[str] = []
    if frame.kind not in KINDS:
        problems.append(f'data-cf-kind must be one of {", ".join(KINDS)}, found "{frame.kind}".')
    size = (_style_px(frame.style, "width"), _style_px(frame.style, "height"))
    if size != (FRAME_WIDTH, FRAME_HEIGHT):
        problems.append(f"the frame must be {FRAME_WIDTH} x {FRAME_HEIGHT} px.")
    for slot in dict.fromkeys(frame.unknown_slots):
        if slot == "step":
            problems.append(
                "a step caption is not used any more. Put the step number and action in its card title, "
                'such as "2 · Pick Custom".'
            )
        else:
            problems.append(f'unknown slot data-cf="{slot}".')

    chip = frame.chip
    title_words = count_words(" ".join(frame.text["title"]))
    subtitle_words = count_words(" ".join(frame.text["subtitle"]))
    fixed = FIXED_CHIP.get(frame.kind)
    if fixed and chip != fixed:
        problems.append(f'a {frame.kind} frame needs the chip "{fixed}", found "{chip}".')
    if count_words(chip) > MAX_CHIP_WORDS:
        problems.append(f"the chip has {count_words(chip)} words. The limit is {MAX_CHIP_WORDS}.")
    if not 1 <= title_words <= MAX_TITLE_WORDS:
        problems.append(f"the title has {title_words} words. It needs 1 to {MAX_TITLE_WORDS}.")
    if not 1 <= subtitle_words <= MAX_SUBTITLE_WORDS:
        problems.append(f"the subtitle has {subtitle_words} words. It needs 1 to {MAX_SUBTITLE_WORDS}.")

    if frame.drawings != 1:
        problems.append(f"needs exactly one drawing, found {frame.drawings}.")
    elif not frame.drawing_has_picture and frame.drawing_elements < MIN_DRAWING_ELEMENTS:
        problems.append(
            f"the drawing is almost empty ({frame.drawing_elements} parts). Draw the real design."
        )
    longest = max((count_words(text) for text in frame.drawing_texts), default=0)
    sentences = sum(1 for text in frame.drawing_texts if count_words(text) >= SENTENCE_WORDS)
    if longest > MAX_DRAWING_TEXT_WORDS:
        problems.append(f"the drawing holds a paragraph of {longest} words. Draw it, do not write it.")
    if sentences > MAX_DRAWING_SENTENCES:
        problems.append(f"the drawing holds {sentences} sentences. It reads as a memo, not a design.")
    if frame.marks_on_design:
        problems.append("a chip, title or tile sits inside a drawing. Your own words go around the design.")
    if frame.badges_on_design:
        problems.append("the loop badge sits on the design. It belongs at the top right of the frame, in the title line.")
    if frame.drawings == 1:
        problems += _check_motion(frame, source.lower())

    if len(frame.tiles) > MAX_TILES:
        problems.append(f"{len(frame.tiles)} tiles. The limit is {MAX_TILES}.")
    low, high = TILE_TITLE_WORDS
    for number, tile in enumerate(frame.tiles, start=1):
        if not tile.has_picture or tile.picture_elements == 0:
            problems.append(f"tile {number} has no picture.")
        if not low <= count_words(tile.title) <= high:
            problems.append(f"tile {number} title has {count_words(tile.title)} words. It needs {low} to {high}.")
        if not 1 <= count_words(tile.line) <= MAX_TILE_LINE_WORDS:
            problems.append(
                f"tile {number} line has {count_words(tile.line)} words. It needs 1 to {MAX_TILE_LINE_WORDS}."
            )

    problems += _check_bug_parts(frame)
    if frame.stray_words:
        problems.append(f"{frame.stray_words} words sit outside every slot. Move them into a slot or delete them.")
    own = sum(count_words(" ".join(texts)) for texts in frame.text.values())
    if own > MAX_OWN_WORDS:
        problems.append(f"{own} of your own words. The limit is {MAX_OWN_WORDS}. Cut, or draw it.")
    return problems


def bug_label(frame: Frame) -> BugLabel | None:
    if frame.kind == "bug" and (match := BUG_CHIP.fullmatch(frame.chip)):
        return BugLabel(int(match.group(1)), old=bool(match.group(2)))
    if frame.kind == "compare" and (match := COMPARE_CHIP.fullmatch(frame.chip)):
        return BugLabel(int(match.group(1)), compare=True)
    return None


def _check_bug_parts(frame: Frame) -> list[str]:
    problems: list[str] = []
    if frame.kind == "bug" and not bug_label(frame):
        problems.append(f'a bug frame needs the chip "Bug N" or "Bug N, old", found "{frame.chip}".')
    elif frame.kind == "compare" and not bug_label(frame):
        problems.append(f'a compare frame needs the chip "Bug N compare", found "{frame.chip}".')
    elif frame.kind not in BUG_KINDS and frame.chip.lower() in VERDICT_CHIPS:
        problems.append(
            f'the chip "{frame.chip}" is a verdict. Draw a bug as data-cf-kind="bug" with the chip "Bug N". '
            "Say what works in the reply, never as a frame."
        )
    words = " ".join(" ".join(texts) for slot, texts in frame.text.items() if slot != "chip")
    if match := VERDICT_WORDS.search(words):
        problems.append(f'"{match.group(0)}" is a verdict. Say what goes wrong on screen instead.')
    if frame.kind == "bug" and not frame.design.bug_marks:
        problems.append(
            "a bug frame must mark the wrong part of the screen at the bug step. "
            "Put data-cf-bug-mark on it, as in examples/frame-bug.dc.html."
        )
    elif frame.kind != "bug" and frame.design.bug_marks:
        problems.append("only a bug frame marks the screen with data-cf-bug-mark.")
    bug_cards = sum(tile.bug for tile in frame.tiles)
    if bug_cards and frame.kind != "bug":
        problems.append("only a bug frame marks a card with data-cf-bug.")
    elif bug_cards > 1:
        problems.append(f"a bug frame marks at most one card with data-cf-bug. It marks {bug_cards}.")
    return problems


def _check_prototype(frame: Frame) -> list[str]:
    problems: list[str] = []
    if frame.unknown_slots or frame.slots_used:
        problems.append("a prototype is the screen alone. It has no chip, title, drawing slot or tiles.")
    if not frame.handlers and not frame.artboard_links:
        problems.append("nothing reacts to a click. A prototype needs at least one handler or artboard link.")
    problems += _check_handlers(frame)
    for control in frame.controls:
        if not control.reacts and not control.idle:
            label = control.label or "no label"
            problems.append(
                f'the {control.tag} "{label}" does nothing. Give it a handler, or mark it data-cf-idle '
                "when it is outside this flow."
            )
    if frame.buttons_in_links:
        problems.append("a button sits inside a link and swallows the click. Style the link as the button.")
    problems += [f"{hint}, or it shows nothing while loading." for hint in dict.fromkeys(frame.hintless)]
    return problems


def check_frame(source: str, folder: Path | None = None) -> list[str]:
    frame = read_frame(source)
    if not frame.root:
        return [
            f"needs exactly one data-cf root (frame or prototype), found {len(frame.roots)}. "
            "Start from an example file."
        ]
    problems = _check_concept(frame, source) if frame.root == "frame" else _check_prototype(frame)
    problems += [
        f'"{{{{ {hole} }}}}" is not a plain name. Work it out in renderVals() and use its name.'
        for hole in dict.fromkeys(frame.bad_holes)
    ]
    if frame.broken_tags:
        problems.append(
            f"{frame.broken_tags} tags are not closed, or are closed twice. The layout will break."
        )
    if frame.root == "prototype":
        problems += _check_source(frame, folder)
    return problems


def check_row(frames: list[Frame]) -> list[str]:
    concept = [frame for frame in frames if frame.root == "frame"]
    kinds = [frame.kind for frame in concept]
    if any(kind in ("idea", "pick") for kind in kinds) and kinds[0] != "today":
        return ['a row of ideas starts with a "today" frame.']
    if any(kind in BUG_KINDS for kind in kinds):
        return _check_bug_row(concept)
    return []


def _check_bug_row(frames: list[Frame]) -> list[str]:
    if any(frame.kind not in BUG_KINDS for frame in frames):
        return ["a bug row holds only bug and compare frames. Say what works in the reply, never as a frame."]
    problems: list[str] = []
    old_of: dict[int, bool] = {}
    looping: set[int] = set()
    marks: dict[int, int] = {}
    current = 0
    for frame in frames:
        label = bug_label(frame)
        if label is None:
            continue
        number = label.number
        if label.compare:
            if number != current:
                problems.append(f"Bug {number} compare must sit right after its bug, Bug {number}.")
            continue
        if number == current:
            if old_of[number] != label.old:
                problems.append(f"every frame of Bug {number} must say the same: from this branch, or old.")
        elif number in old_of:
            problems.append(f"the frames of Bug {number} must sit together.")
        else:
            if number < current:
                problems.append(f"the bug numbers must go up. Bug {number} comes after Bug {current}.")
            if not label.old and any(old_of.values()):
                problems.append(
                    f"bugs from this branch come first, then old bugs. Bug {number} comes after an old bug."
                )
            old_of[number] = label.old
            current = number
        if frame.drawing_motion == "loop":
            looping.add(number)
        marks[number] = marks.get(number, 0) + sum(tile.bug for tile in frame.tiles)
    for number in sorted(looping):
        if marks[number] != 1:
            problems.append(
                f"Bug {number} needs exactly one card with data-cf-bug across its frames: the step where "
                f"the bug shows. It has {marks[number]}."
            )
    return problems


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def bug_count(frames: list[Frame]) -> str | None:
    labels = [label for label in map(bug_label, frames) if label]
    old_of = {label.number: label.old for label in labels if not label.compare}
    if not old_of:
        return None
    old = sum(old_of.values())
    new = len(old_of) - old
    parts = [f"{new} from this branch"] * bool(new) + [f"{old} old"] * bool(old)
    compares = sum(label.compare for label in labels)
    return f"{_plural(len(old_of), 'bug')}: {', '.join(parts)}. {_plural(compares, 'compare frame')}."


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    failed = False
    frames: list[Frame] = []
    for name in argv:
        try:
            source = Path(name).read_text(encoding="utf-8")
        except OSError as error:
            print(f"FAIL {name}: cannot read the file ({error.strerror}).")
            failed = True
            continue
        problems = check_frame(source, Path(name).resolve().parent)
        frames.append(read_frame(source))
        for problem in problems:
            print(f"FAIL {name}: {problem}")
        failed |= bool(problems)
    for problem in check_row(frames):
        print(f"FAIL row: {problem}")
        failed = True
    if failed:
        return 1
    concept = [frame for frame in frames if frame.root == "frame"]
    loops = sum(frame.drawing_motion == "loop" for frame in concept)
    prototypes = len(frames) - len(concept)
    print(f"OK {len(concept)} frame(s), {loops} with a looping demo, {prototypes} prototype(s)")
    count = bug_count(concept)
    if count:
        print(f"BUGS drawn: {count} Check them against the count line of the report.")
    if concept and not loops:
        print("NOTE no frame loops. A flow, an interaction or a change of state needs a looping demo.")
    if any(frame.root == "prototype" and frame.source == NO_SOURCE for frame in frames):
        print('NOTE a file says data-cf-source="none". That is right only when no code for this screen exists.')
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
