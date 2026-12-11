from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "concept"
SCRIPT = SKILL / "scripts" / "check_frames.py"
EXAMPLE = SKILL / "examples" / "frame.dc.html"
MOTION_EXAMPLE = SKILL / "examples" / "frame-motion.dc.html"
BUG_EXAMPLE = SKILL / "examples" / "frame-bug.dc.html"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_frames", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_frames"] = module
    spec.loader.exec_module(module)
    return module


check_frames = _load()

SCREEN = "".join(f'<div class="row"><span>Task {n}</span></div>' for n in range(5))


def tile(title: str = "Open task", line: str = "An empty box.", picture: str = "<i></i>") -> str:
    return (
        f'<div data-cf="tile"><div data-cf="tile-picture">{picture}</div>'
        f'<div data-cf="tile-title">{title}</div><div data-cf="tile-line">{line}</div></div>'
    )


def frame(
    kind: str = "today",
    chip: str = "Today",
    title: str = "The task list now",
    subtitle: str = "One long list.",
    drawing: str = SCREEN,
    tiles: str = "",
    extra: str = "",
    drawing_attrs: str = ' data-cf-motion="none"',
    size: str = "width: 1280px; height: 760px",
    head: str = "",
    source: str = ' data-cf-source="none"',
    badge: str | None = None,
    script: str = "class Component extends DCLogic { renderVals() { return { toggle: 0, showStep: 0 }; } }",
) -> str:
    if badge is None:
        badge = BADGE if "loop" in drawing_attrs else ""
    return (
        f"<html><head><title>Ignored words in the page title</title>{head}</head><body>"
        f'<div data-cf="frame" data-cf-kind="{kind}"{source} style="{size}; padding: 40px">'
        f'<div data-cf="chip">{chip}</div><div data-cf="title">{title}</div>'
        f'<div data-cf="subtitle">{subtitle}</div>{badge}'
        f'<div data-cf="drawing"{drawing_attrs}>{drawing}</div>{tiles}{extra}</div>'
        f"<script>{script}</script></body></html>"
    )


@pytest.mark.parametrize("example", [EXAMPLE, MOTION_EXAMPLE, BUG_EXAMPLE], ids=["still", "loop", "bug"])
def test_example_frames_pass(example: Path):
    assert check_frames.check_frame(example.read_text()) == []


def test_minimal_frame_passes():
    assert check_frames.check_frame(frame()) == []


@pytest.mark.parametrize(
    "source",
    [
        frame(drawing=SCREEN + "<p>Payments are slow for some users right now, since 9:06 this morning.</p>"),
        frame(drawing='<img src="/_blob/abc">'),
        frame(tiles=tile() * 4),
        frame(kind="idea", chip="A"),
        frame(kind="result", chip=""),
    ],
    ids=["one-real-sentence-in-the-design", "picture-only", "four-tiles", "idea", "result-no-chip"],
)
def test_frames_that_look_risky_but_are_fine(source: str):
    assert check_frames.check_frame(source) == []


LOOP = ' data-cf-motion="loop"'
LOOP_STYLE = (
    "<style>@keyframes slide{to{opacity:1}} .row{animation: slide 8s linear infinite}"
    "@media (prefers-reduced-motion: reduce){*{animation:none}}</style>"
)
STEP_CAPTION = '<div data-cf="step">1 · A task waits in the list</div>'
BADGE = '<button data-cf="loop-badge" onClick="{{ toggle }}">Stop the loop</button>'


def card(
    at: str | None = "1",
    step: int = 1,
    tag: str = "button",
    click: str = ' onClick="{{ showStep }}"',
    title: str | None = None,
) -> str:
    time = "" if at is None else f' data-cf-at="{at}"'
    title = f"{step} · Open task" if title is None else title
    return (
        f'<{tag} data-cf="tile"{time}{click}><span data-cf="tile-picture"><i></i></span>'
        f'<span data-cf="tile-title">{title}</span><span data-cf="tile-line">An empty box.</span></{tag}>'
    )


CARDS = card("1", 1) + card("3", 2)


def loop(drawing: str = SCREEN, tiles: str = CARDS, head: str = LOOP_STYLE, **changes: str) -> str:
    changes.setdefault("script", check_frames.LOOP_SCRIPT)
    return frame(drawing_attrs=LOOP, drawing=drawing, tiles=tiles, head=head, **changes)


# Every loop frame made before Play re-synced the parts carries this script.
OLD_LOOP_SCRIPT = """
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
this.demo(event).forEach((part) => playing ? part.play() : part.pause());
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
COPY_THE_SCRIPT = "Copy the script of examples/frame-motion.dc.html as it is"

SENTENCE = "<p>This option moves the done tasks into a second list below.</p>"


def layer(hide: str = "") -> str:
    return f'<div style="position: absolute; inset: 0;{hide} animation: s 8s linear infinite">{SCREEN}</div>'


HIDDEN = " opacity: 0;"

BAD = {
    "memo-of-sentences": (frame(drawing=SCREEN + SENTENCE * 5), "memo"),
    "paragraph": (frame(drawing=SCREEN + "<p>" + "word " * 26 + "</p>"), "paragraph"),
    "empty-drawing": (frame(drawing="<div></div>"), "almost empty"),
    "five-tiles": (frame(tiles=tile() * 5), "5 tiles"),
    "long-title": (frame(title="one two three four five six seven eight nine"), "title has 9"),
    "no-subtitle": (frame(subtitle=""), "subtitle has 0"),
    "tile-title-one-word": (frame(tiles=tile(title="Open")), "tile 1 title"),
    "tile-without-picture": (frame(tiles=tile(picture="")), "tile 1 has no picture"),
    "words-outside-slots": (frame(extra="<p>Why I like this option best.</p>"), "outside every slot"),
    "chip-on-the-design": (frame(drawing=SCREEN + '<span data-cf="chip">New</span>'), "inside a drawing"),
    "today-with-wrong-chip": (frame(chip="Now"), 'needs the chip "Today"'),
    "pick-with-wrong-chip": (frame(kind="pick", chip="Recommended"), 'needs the chip "My pick"'),
    "unknown-kind": (frame(kind="option"), "data-cf-kind"),
    "wrong-size": (frame(size="width: 1280px; height: 620px"), "1280 x 760"),
    "too-many-own-words": (
        frame(subtitle="word " * 16, tiles=tile(line="word " * 14) * 4),
        "of your own words",
    ),
    "motion-not-declared": (frame(drawing_attrs=""), "must loop"),
    "motion-unknown-word": (frame(drawing_attrs=' data-cf-motion="yes"'), "must loop"),
    "loop-without-animation": (loop(head=""), "demo that loops"),
    "loop-without-reduced-motion": (
        loop(head="<style>@keyframes a{to{opacity:1}} i{animation:a 8s infinite}</style>"),
        "prefers-reduced-motion",
    ),
    "loop-without-badge": (loop(badge=""), "loop badge"),
    "loop-drawing-blank-without-animation": (loop(drawing=layer(HIDDEN) * 4), "the drawing goes blank"),
    "loop-drawing-blank-visibility-hidden": (
        loop(drawing=layer(" visibility: hidden;") * 2),
        "the drawing goes blank",
    ),
    "loop-drawing-blank-display-none": (loop(drawing=layer(" display:none;") * 2), "the drawing goes blank"),
    "loop-drawing-blank-opacity-important": (
        loop(drawing=layer(" opacity: 0.0 !important;") * 2),
        "the drawing goes blank",
    ),
    "loop-badge-on-the-design": (loop(drawing=SCREEN + BADGE, badge=""), "sits on the design"),
    "loop-badge-on-a-still-frame": (frame(badge=BADGE), 'the loop badge needs data-cf-motion="loop"'),
    "loop-without-cards": (loop(tiles=""), "needs 2 to 4 cards, one per step, in step order. It has 0."),
    "loop-with-one-card": (loop(tiles=card("1", 1)), "It has 1."),
    "loop-with-five-cards": (
        loop(tiles=CARDS + card("5", 3) + card("6", 4) + card("7", 5)),
        "It has 5.",
    ),
    "loop-card-is-not-a-button": (loop(tiles=card("1", 1) + card("3", 2, tag="div")), "card 2 must be a <button>"),
    "loop-card-without-a-handler": (loop(tiles=card("1", 1, click="") + card("3", 2)), "card 1 must be a <button>"),
    "loop-card-without-a-time": (loop(tiles=card("1", 1) + card(None, 2)), "card 2 needs data-cf-at"),
    "loop-card-time-is-a-word": (loop(tiles=card("1", 1) + card("soon", 2)), "card 2 needs data-cf-at"),
    "loop-card-times-go-down": (loop(tiles=card("3", 1) + card("1", 2)), "must go up"),
    "loop-card-times-repeat": (loop(tiles=card("3", 1) + card("3", 2)), "must go up"),
    "loop-card-without-a-step-number": (
        loop(tiles=card("1", 1) + card("3", title="Check it")),
        "card 2 title must start with its step number",
    ),
    "loop-card-number-after-the-words": (
        loop(tiles=card("1", 1) + card("3", title="Check it 2")),
        "card 2 title must start with its step number",
    ),
    "loop-card-numbers-skip": (loop(tiles=card("1", 1) + card("3", 3)), "count up by one"),
    "loop-card-numbers-go-down": (loop(tiles=card("1", 2) + card("3", 1)), "count up by one"),
    "step-caption-on-a-loop-drawing": (loop(drawing=SCREEN + STEP_CAPTION * 2), "step caption is not used any more"),
    "step-caption-on-a-still-drawing": (frame(drawing=SCREEN + STEP_CAPTION), "step caption is not used any more"),
    "step-caption-outside-the-drawing": (frame(extra=STEP_CAPTION), "step caption is not used any more"),
    "step-caption-on-a-card": (
        loop(tiles=card("1", 1) + card("3", 2).replace("</button>", STEP_CAPTION + "</button>")),
        "step caption is not used any more",
    ),
    "loop-badge-is-not-a-button": (loop(badge='<div data-cf="loop-badge">Live demo, it loops</div>'), "badge must be a <button>"),
    "loop-badge-without-a-handler": (loop(badge='<button data-cf="loop-badge">Stop the loop</button>'), "badge must be a <button>"),
    "loop-handler-not-in-script": (loop(script="class Component extends DCLogic { renderVals() { return { toggle: 0 }; } }"), '"showStep" is not in the script'),
    "loop-without-logic-class": (loop(script="const toggle = 0, showStep = 0;"), "class Component extends DCLogic"),
    "loop-with-the-old-script": (loop(script=OLD_LOOP_SCRIPT), COPY_THE_SCRIPT),
    "loop-script-with-one-changed-line": (
        loop(script=check_frames.LOOP_SCRIPT.replace("part.currentTime = at;", "part.currentTime = 0;", 1)),
        COPY_THE_SCRIPT,
    ),
    "card-time-on-a-still-frame": (frame(tiles=card("1")), 'needs data-cf-motion="loop"'),
    "extra-closing-tag": (frame(drawing=SCREEN + "</div>"), "The layout will break"),
    "unclosed-tag": (frame(drawing=SCREEN + "<div><span>Open</span>"), "The layout will break"),
    "source-not-declared": (frame(source=""), "data-cf-source"),
    "hole-with-an-expression": (frame(drawing=SCREEN + "<b>{{ count + 1 }}</b>"), "not a plain name"),
    "no-frame-root": ("<div><p>Just a note about the idea.</p></div>", "exactly one"),
}


@pytest.mark.parametrize("case", BAD, ids=list(BAD))
def test_bad_frames_are_refused(case: str):
    source, expected = BAD[case]
    problems = check_frames.check_frame(source)
    assert any(expected in problem for problem in problems), problems


def test_loop_frame_with_numbered_cards_and_badge_passes():
    assert check_frames.check_frame(loop()) == []


def test_loop_frame_with_four_cards_passes():
    tiles = card("1.2", 1) + card("3.7", 2) + card("6.2", 3) + card("8.7", 4)
    assert check_frames.check_frame(loop(tiles=tiles)) == []


@pytest.mark.parametrize(
    "drawing",
    [layer() + layer(HIDDEN) * 3, layer(" opacity: 0.5;") + layer(HIDDEN), layer(HIDDEN) + layer()],
    ids=["step-1-shown", "half-see-through", "a-later-layer-shown"],
)
def test_loop_drawing_that_shows_something_without_animation_passes(drawing: str):
    assert check_frames.check_frame(loop(drawing=drawing)) == []


def test_loop_script_may_differ_only_in_spaces_and_blank_lines():
    spaced = "\n\n".join("    " + line for line in check_frames.LOOP_SCRIPT.splitlines())
    assert check_frames.check_frame(loop(script=spaced)) == []


def test_loop_card_times_may_be_parts_of_a_second():
    assert check_frames.check_frame(loop(tiles=card("0", 1) + card("2.5", 2))) == []


def test_later_part_of_a_long_flow_goes_on_from_the_step_before():
    tiles = card("1", 4) + card("3", 5) + card("5", 6)
    assert check_frames.check_frame(loop(tiles=tiles, title="Part 2 of 2")) == []


def test_still_frame_tiles_need_no_step_number():
    assert check_frames.check_frame(frame(tiles=tile(title="Open task") + tile(title="Just checked"))) == []


def test_still_row_gets_a_note_about_motion(tmp_path: Path):
    result = _run(tmp_path, frame())
    assert result.returncode == 0
    assert "NOTE no frame loops" in result.stdout


def _run(tmp_path: Path, *sources: str) -> subprocess.CompletedProcess[str]:
    paths = []
    for index, source in enumerate(sources):
        path = tmp_path / f"{index}.dc.html"
        path.write_text(source)
        paths.append(str(path))
    return subprocess.run([sys.executable, str(SCRIPT), *paths], capture_output=True, text=True)


def test_row_of_ideas_must_start_with_today(tmp_path: Path):
    result = _run(tmp_path, frame(kind="idea", chip="A"), frame(kind="pick", chip="My pick"))
    assert result.returncode == 1
    assert 'starts with a "today" frame' in result.stdout


def test_good_row_exits_zero(tmp_path: Path):
    result = _run(tmp_path, frame(), frame(kind="idea", chip="A"), frame(kind="pick", chip="My pick"))
    assert result.returncode == 0, result.stdout
    assert result.stdout.startswith("OK 3 frame(s), 0 with a looping demo, 0 prototype(s)")


def test_result_row_needs_no_today_frame(tmp_path: Path):
    assert _run(tmp_path, frame(kind="result", chip="Step 1")).returncode == 0


def test_missing_file_fails(tmp_path: Path):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path / "none.dc.html")], capture_output=True, text=True
    )
    assert result.returncode == 1
    assert "cannot read the file" in result.stdout


# ---- a bug row: one number per bug, so the reader can count the bugs ----


SCREEN_MARKED = SCREEN.replace('<div class="row">', '<div class="row" data-cf-bug-mark>', 1)


def bug(number: int = 1, old: bool = False, **changes: str) -> str:
    chip = f"Bug {number}, old" if old else f"Bug {number}"
    changes.setdefault("drawing", SCREEN_MARKED)
    return frame(kind="bug", chip=chip, title="A failed load keeps old rows", **changes)


def compare(number: int = 1) -> str:
    return frame(kind="compare", chip=f"Bug {number} compare", title="The same list after Refresh")


def bug_card(at: str, step: int, mark: bool = False) -> str:
    made = card(at, step)
    return made.replace('data-cf="tile"', 'data-cf="tile" data-cf-bug', 1) if mark else made


def looping_bug(*marks: bool) -> str:
    tiles = "".join(bug_card(str(1 + 2 * index), index + 1, mark) for index, mark in enumerate(marks))
    return loop(kind="bug", chip="Bug 1", tiles=tiles, drawing=SCREEN_MARKED)


@pytest.mark.parametrize(
    "source",
    [
        bug(),
        bug(2, old=True),
        compare(),
        looping_bug(False, True, False),
        bug(tiles=tile()),
        frame(kind="idea", chip="Bug report"),
        frame(kind="result", chip="Works offline"),
    ],
    ids=["bug", "old-bug", "compare", "loop-with-one-bug-card", "still-bug", "idea-named-bug", "result-named-works"],
)
def test_bug_frames_pass(source: str):
    assert check_frames.check_frame(source) == []


BUG_BAD = {
    "must-fix-chip-on-a-bug": (frame(kind="bug", chip="Must fix"), 'chip "Bug N" or "Bug N, old"'),
    "bug-chip-on-a-compare": (frame(kind="compare", chip="Bug 1"), 'chip "Bug N compare"'),
    "must-fix-on-a-result": (frame(kind="result", chip="Must fix"), 'data-cf-kind="bug"'),
    "old-bug-on-a-result": (frame(kind="result", chip="Old bug"), 'data-cf-kind="bug"'),
    "works-frame": (frame(kind="result", chip="Works"), "never as a frame"),
    "loop-with-two-bug-cards": (looping_bug(True, True), "at most one card with data-cf-bug"),
    "must-fix-in-the-subtitle": (bug(subtitle="Must fix before merge."), '"Must fix" is a verdict'),
    "bug-card-on-an-idea": (loop(kind="idea", chip="A", tiles=bug_card("1", 1, True) + card("3", 2)), "only a bug frame"),
    "bug-without-a-screen-mark": (bug(drawing=SCREEN), "mark the wrong part of the screen"),
    "screen-mark-on-an-idea": (frame(kind="idea", chip="A", drawing=SCREEN_MARKED), "only a bug frame marks the screen"),
    "screen-mark-on-a-compare": (frame(kind="compare", chip="Bug 1 compare", drawing=SCREEN_MARKED), "only a bug frame marks the screen"),
}


@pytest.mark.parametrize("case", BUG_BAD, ids=list(BUG_BAD))
def test_bad_bug_frames_are_refused(case: str):
    source, expected = BUG_BAD[case]
    problems = check_frames.check_frame(source)
    assert any(expected in problem for problem in problems), problems


def test_bug_row_prints_the_bug_count(tmp_path: Path):
    result = _run(tmp_path, bug(1), compare(1), bug(2, old=True))
    assert result.returncode == 0, result.stdout
    assert "BUGS drawn: 2 bugs: 1 from this branch, 1 old. 1 compare frame." in result.stdout


def test_bug_count_drops_the_part_that_is_zero(tmp_path: Path):
    result = _run(tmp_path, bug(1, old=True))
    assert "BUGS drawn: 1 bug: 1 old. 0 compare frames." in result.stdout, result.stdout


def test_one_bug_drawn_in_two_parts_counts_once(tmp_path: Path):
    result = _run(tmp_path, bug(1), bug(1), bug(2))
    assert "BUGS drawn: 2 bugs: 2 from this branch." in result.stdout, result.stdout


@pytest.mark.parametrize(
    "sources",
    [(bug(2),), (bug(1), bug(3, old=True)), (looping_bug(False, False), looping_bug(False, True))],
    ids=["code-only-bug-1-has-no-frame", "number-skips-a-code-only-bug", "long-bug-in-two-parts"],
)
def test_good_bug_rows_pass(sources: tuple[str, ...], tmp_path: Path):
    result = _run(tmp_path, *sources)
    assert result.returncode == 0, result.stdout


BAD_BUG_ROWS = {
    "works-frame-in-the-row": ((bug(1), frame(kind="result", chip="Step 1")), "only bug and compare frames"),
    "number-goes-down": ((bug(2), bug(1)), "must go up"),
    "loop-without-a-bug-card": ((looping_bug(False, False),), "exactly one card with data-cf-bug"),
    "compare-before-its-bug": ((compare(1), bug(1)), "right after its bug"),
    "compare-of-another-bug": ((bug(1), bug(2), compare(1)), "right after its bug"),
    "old-bug-first": ((bug(1, old=True), bug(2)), "come first"),
    "bug-split-apart": ((bug(1), bug(2), bug(1)), "sit together"),
    "same-bug-old-and-new": ((bug(1), bug(1, old=True)), "every frame of Bug 1"),
}


@pytest.mark.parametrize("case", BAD_BUG_ROWS, ids=list(BAD_BUG_ROWS))
def test_bad_bug_rows_are_refused(case: str, tmp_path: Path):
    sources, expected = BAD_BUG_ROWS[case]
    result = _run(tmp_path, *sources)
    assert result.returncode == 1
    assert expected in result.stdout, result.stdout


# ---- screen source: the drawing must match the real project ----

REAL_SCREEN = (
    '<div data-src="src/Button.tsx" style="background: #112233; font-family: Inter, sans-serif">'
    "<span>New task</span><span>Projects</span></div>"
    + "".join(f'<div style="color: rgb(17, 34, 51)"><span>Task {n}</span></div>' for n in range(4))
)


def _project(tmp_path: Path, **changes: object) -> str:
    """A tiny project plus its screen source file. Returns the frame's source attribute."""
    (tmp_path / ".git").mkdir(exist_ok=True)
    src = tmp_path / "src"
    src.mkdir(exist_ok=True)
    (src / "Tasks.tsx").write_text('<Button>New task</Button><Nav label="Projects" />')
    (src / "Button.tsx").write_text('export const Button = () => <button className="bg-brand" />')
    (src / "theme.css").write_text(":root { --brand: #112233; font-family: Inter; }")
    sheet: dict[str, object] = {
        "screen": {"name": "Tasks", "file": "src/Tasks.tsx"},
        "components": [{"name": "Button", "file": "src/Button.tsx"}],
        "files": ["src/theme.css"],
        "colors": [{"value": "#112233", "evidence": "--brand: #112233"}],
        "fonts": [{"value": "Inter", "evidence": "font-family: Inter"}],
        "features": [
            {"label": "New task", "evidence": "New task"},
            {"label": "Projects", "evidence": 'label="Projects"'},
        ],
    }
    sheet.update(changes)
    (tmp_path / "screen-source.json").write_text(json.dumps(sheet))
    return ' data-cf-source="screen-source.json"'


def test_drawing_that_matches_the_project_passes(tmp_path: Path):
    source = frame(drawing=REAL_SCREEN, source=_project(tmp_path))
    assert check_frames.check_frame(source, tmp_path) == []


def test_see_through_black_and_white_are_always_allowed(tmp_path: Path):
    shadow = '<div style="box-shadow: 0 2px 8px rgba(0,0,0,0.4); border: 1px solid #ffffff22"></div>'
    source = frame(drawing=REAL_SCREEN + shadow, source=_project(tmp_path))
    assert check_frames.check_frame(source, tmp_path) == []


def test_idea_frame_may_drop_a_feature(tmp_path: Path):
    drawing = REAL_SCREEN.replace("<span>Projects</span>", "")
    source = frame(kind="idea", chip="A", drawing=drawing, source=_project(tmp_path))
    assert check_frames.check_frame(source, tmp_path) == []


SOURCE_BAD = {
    "color-not-in-project": (REAL_SCREEN + '<i style="color: #ff0000"></i>', {}, "colors the project does not have: #ff0000"),
    "svg-fill-not-in-project": (REAL_SCREEN + '<svg><path fill="#00ff00"></path></svg>', {}, "#00ff00"),
    "font-not-in-project": (REAL_SCREEN + '<i style="font-family: Roboto, sans-serif"></i>', {}, "fonts the project does not have: Roboto"),
    "today-drops-a-feature": (REAL_SCREEN.replace("<span>Projects</span>", ""), {}, "the drawing does not: Projects"),
    "no-part-names-its-component": (REAL_SCREEN.replace(' data-src="src/Button.tsx"', ""), {}, "which real component"),
    "data-src-outside-the-list": (REAL_SCREEN + '<i data-src="src/Card.tsx"></i>', {}, "not in \"components\": src/Card.tsx"),
    "invented-component-file": (
        REAL_SCREEN,
        {"components": [{"name": "Button", "file": "src/Button.tsx"}, {"name": "Card", "file": "src/Card.tsx"}]},
        '"src/Card.tsx" is not a file in the project',
    ),
    "file-outside-the-project": (REAL_SCREEN, {"files": ["../secret.txt"]}, "is not a file in the project"),
    "invented-color-evidence": (
        REAL_SCREEN,
        {"colors": [{"value": "#112233", "evidence": "--primary: #112233"}]},
        'evidence "--primary: #112233"',
    ),
    "feature-without-evidence": (
        REAL_SCREEN,
        {"features": [{"label": "New task", "evidence": "New task"}, {"label": "Projects"}]},
        '"Projects" needs "evidence"',
    ),
    "invented-feature": (
        REAL_SCREEN + "<span>Export</span>",
        {"features": [{"label": "New task", "evidence": "New task"}, {"label": "Projects", "evidence": "Projects"}, {"label": "Export", "evidence": "Export CSV"}]},
        'evidence "Export CSV"',
    ),
    "no-features-listed": (REAL_SCREEN, {"features": []}, 'at least one entry in "features"'),
}


@pytest.mark.parametrize("case", SOURCE_BAD, ids=list(SOURCE_BAD))
def test_drawing_that_does_not_match_the_project_is_refused(case: str, tmp_path: Path):
    drawing, changes, expected = SOURCE_BAD[case]
    source = frame(drawing=drawing, source=_project(tmp_path, **changes))
    problems = check_frames.check_frame(source, tmp_path)
    assert any(expected in problem for problem in problems), problems


BUG_MARK = '<div data-cf-bug-mark style="background: rgba(255,141,161,0.12); color: #ff8da1"><span>Task 9</span></div>'


def test_bug_red_is_allowed_on_the_marked_part_of_a_real_screen(tmp_path: Path):
    source = bug(drawing=REAL_SCREEN + BUG_MARK, source=_project(tmp_path))
    assert check_frames.check_frame(source, tmp_path) == []


@pytest.mark.parametrize(
    "extra, expected",
    [
        ('<i style="color: #ff8da1"></i>', "#ff8da1"),
        ('<div data-cf-bug-mark style="color: #00ff00"></div>', "#00ff00"),
    ],
    ids=["bug-red-off-the-mark", "other-color-on-the-mark"],
)
def test_only_bug_red_on_the_mark_skips_the_project_colors(extra: str, expected: str, tmp_path: Path):
    source = bug(drawing=REAL_SCREEN + BUG_MARK + extra, source=_project(tmp_path))
    problems = check_frames.check_frame(source, tmp_path)
    assert any(expected in problem for problem in problems), problems


def test_missing_screen_source_file_is_refused(tmp_path: Path):
    problems = check_frames.check_frame(frame(source=' data-cf-source="nowhere.json"'), tmp_path)
    assert any("cannot be read" in problem for problem in problems), problems


# ---- canvas prototypes ----

PROTOTYPE_EXAMPLE = SKILL / "examples" / "prototype.dc.html"
SCRIPT_OK = "<script>class Component extends DCLogic { renderVals() { return { add: () => {}, open: [] }; } }</script>"


def prototype(body: str = '<button onClick="{{ add }}">New task</button>', script: str = SCRIPT_OK) -> str:
    return f'<div data-cf="prototype" data-cf-source="none">{body}</div>{script}'


def test_prototype_example_passes():
    assert check_frames.check_frame(PROTOTYPE_EXAMPLE.read_text()) == []


@pytest.mark.parametrize(
    "body",
    [
        '<button onClick="{{ add }}">New task</button>',
        '<a href="Cart.dc.html">View cart</a>',
        '<button onClick="{{ add }}">Add</button><button data-cf-idle>Team</button><button disabled>Save</button>',
        '<sc-for list="{{ open }}" as="t" hint-placeholder-count="2"><button onClick="{{ t.add }}">{{ t.title }}</button></sc-for>',
    ],
    ids=["handler", "artboard-link", "idle-and-disabled", "list-handlers"],
)
def test_working_prototypes_pass(body: str):
    assert check_frames.check_frame(prototype(body)) == []


PROTOTYPE_BAD = {
    "nothing-reacts": (prototype("<p>Tasks</p>"), "nothing reacts"),
    "dead-button": (prototype('<button onClick="{{ add }}">Add</button><button>Export</button>'), 'button "Export" does nothing'),
    "dead-link": (prototype('<button onClick="{{ add }}">Add</button><a>Help</a>'), 'a "Help" does nothing'),
    "handler-not-in-script": (prototype('<button onClick="{{ remove }}">Delete</button>'), '"remove" is not in the script'),
    "button-inside-link": (prototype('<a href="Next.dc.html"><button>Next</button></a>'), "swallows the click"),
    "no-logic-class": (prototype(script="<script>const x = 1;</script>"), "class Component extends DCLogic"),
    "expression-in-hole": (prototype('<button onClick="{{ add }}">{{ open.length + 1 }}</button>'), "not a plain name"),
    "sc-for-without-hint": (prototype('<button onClick="{{ add }}">Add</button><sc-for list="{{ open }}" as="t"><i></i></sc-for>'), "hint-placeholder-count"),
    "frame-parts-in-a-prototype": (prototype('<button onClick="{{ add }}">Add</button><div data-cf="title">Tasks</div>'), "the screen alone"),
    "source-not-declared": ('<div data-cf="prototype"><button onClick="{{ add }}">Add</button></div>' + SCRIPT_OK, "data-cf-source"),
}


@pytest.mark.parametrize("case", PROTOTYPE_BAD, ids=list(PROTOTYPE_BAD))
def test_broken_prototypes_are_refused(case: str):
    source, expected = PROTOTYPE_BAD[case]
    problems = check_frames.check_frame(source)
    assert any(expected in problem for problem in problems), problems


def test_prototype_must_match_the_project_too(tmp_path: Path):
    attr = _project(tmp_path)
    body = '<button data-src="src/Button.tsx" onClick="{{ add }}" style="background: #ff0000">New task</button>'
    source = f'<div data-cf="prototype"{attr}>{body}</div>{SCRIPT_OK}'
    problems = check_frames.check_frame(source, tmp_path)
    assert any("#ff0000" in problem for problem in problems), problems


def test_prototype_alone_needs_no_today_frame(tmp_path: Path):
    result = _run(tmp_path, prototype())
    assert result.returncode == 0, result.stdout
    assert "1 prototype(s)" in result.stdout
