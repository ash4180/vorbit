# Concept Frame Rules

A concept frame shows one idea as a picture. The reader is a designer and works by looking.

## The frame

Every frame is 1280 by 760 px and has the same parts. Start from `examples/frame.dc.html` and keep its sizes, colors and font. Change only what is inside the slots.

| Slot (`data-cf`) | What goes in | Limit |
|---|---|---|
| `chip` | "Today", "My pick", "Bug 1", or a short name such as "A" | 3 words |
| `title` | What this frame shows | 8 words |
| `subtitle` | One line that says the main point | 16 words |
| `drawing` | The design, 800 by 600 px, in its real place | exactly one |
| `tile` | One state or one detail, with a small picture. In a looping demo: one card per step | 0 to 4 tiles |
| `tile-picture` | The small picture, 150 by 112 px | never empty |
| `tile-title` | The name of the state. In a looping demo: the step number and the action, such as "2 · Pick Custom" | 2 to 4 words, the number counts |
| `tile-line` | One line about it. In a looping demo: what the user sees in that step | 14 words |
| `loop-badge` | The Play and Stop button, at the top right of the frame | one, only in a looping demo |

Your own words on one frame (chip, title, subtitle, tile titles and tile lines): 60 at most. Words inside the drawn design do not count.

Set `data-cf-kind` on the frame:

- `today`: the real current state. The chip says "Today".
- `idea`: one idea. The chip is a letter, a number or a short name.
- `pick`: the idea you would choose. The chip says "My pick".
- `result`: anything that is not a choice, such as a finding, a reference or one step of a plan.
- `bug`: one bug, something that is broken. The chip says "Bug 1", or "Bug 3, old" for an old bug. See "A bug row".
- `compare`: the right state, shown next to a bug. The chip says "Bug 1 compare".

## The drawing

- Show the design exactly as it would really look, in the place where the user meets it. Not a cut-out piece, not a wireframe.
- A screen that exists in the app is never drawn by hand. The drawing holds a copy of the real screen, and an idea is that copy with a change. See `real-screen.md`.
- The drawing is a window onto that copy. It shows the part the idea is about at real size, with the page around it. It shows the whole page, made smaller, only when the idea is about the layout of the whole page.
- Only a fresh idea with no app yet is drawn by hand. The frame around the drawing stays as in the example.
- Nothing of yours goes on the design: no labels, captions, badges, chips, callouts, arrows, numbered dots or extra outlines.
- To show the part that differs, give it a tile with a close-up. Never mark it on the design.
- One exception: a `bug` frame marks the wrong part of the screen at the bug step. See "A bug row".
- Never write a paragraph, a long list or a text table in a frame. A frame full of sentences is a memo.

## Motion

Every drawing says if it moves: `data-cf-motion="loop"` or `data-cf-motion="none"`.

It must be `loop` when the idea happens over time:

- a flow of two or more steps
- an interaction: a click, a drag, a hover, typing, opening or closing
- a change of state: loading, saving, an item that appears, moves or goes away

A still picture of such an idea is wrong, even when it is drawn well. Use `none` only for an idea that is one still state, such as a layout or a visual style.

Build a `loop` drawing like `examples/frame-motion.dc.html`:

- The design itself moves. Animate the real parts with CSS `@keyframes`.
- Every animation uses the same length and `linear infinite`, so all parts stay in step. 6 to 12 seconds for one loop.
- Each step holds still long enough to read, then moves. The loop ends where it starts.
- With all animation off, the drawing shows step 1, or the bug step in a `bug` frame. The canvas turns animation off while someone edits, so never hide every step layer at the start.
- One `loop-badge` at the top right of the frame, at the end of the title line. Never inside the drawing. It is a `<button>`: it stops the loop, and plays it again.
- One card per step, in step order. Each card is a `<button data-cf="tile">` with `data-cf-at`: the second of the loop where its step holds still. A click jumps the demo to that second and stops it there.
- The cards carry the step info. The card title starts with the step number, then the action: "2 · Pick Custom". The card line says what the user sees. No step caption on the drawing.
- Each card has an outline that shows only during its step. Give each step its own keyframes, such as `m_s1` to `m_s3` in the example.
- Copy the script of the example as it is. The check fails a loop frame with any other script, because Play must put every part back in step. Change only the `data-cf-at` times on the cards.
- Add `@media (prefers-reduced-motion: reduce)` with `animation: none`.
- The picture on each card shows its step as a still close-up, so nothing is lost when the motion is off.

## The row

- One idea is one frame.
- A row of ideas starts with a `today` frame. Then comes one frame per idea, in reading order.
- Mark your pick with the `pick` kind. Never explain the pick in a paragraph.
- A finding is the real screen, copied clean. One problem per frame, or one problem per tile. A bug follows "A bug row".
- A reference from research is a `result` frame. Its drawing is the saved picture of that product. A reference with no picture stays out of the row.
- A flow of 2 to 4 steps is one looping frame, not one frame per step.
- A longer flow is cut into parts of 2 to 4 steps. One part is one looping frame. Put the parts side by side, in order, with the same chip. Start each title with its part: "Part 2 of 3". The step numbers go on from the part before.
- A plan is one `result` frame per step. Each drawing shows what that step makes.
- Open questions and reasons do not go on the canvas. They go in the chat reply or the document.

## A bug row

The reader must be able to count the bugs.

- One bug is one `bug` frame, or one looping frame per part of a long flow. Bugs from this branch come first: "Bug 1", "Bug 2", with a red chip as in `examples/frame-bug.dc.html`. Old bugs, also on the base branch, go on with the next number: "Bug 3, old", with a grey chip like the loop badge.
- Each bug keeps its number in the reply, the report and the PR comment. A bug with nothing to see on screen gets no frame but keeps its number, so the numbers in a row may skip.
- A `compare` frame shows the same screen at the bug step, with what it should show: "Bug 1 compare", with a green chip like "My pick". Add one only when the right state helps. It sits right after its bug and is not counted as a bug.
- A bug row holds only `bug` and `compare` frames, with no `today` frame. A case you checked that works goes in the reply, or in the list of checks at the top of the PR comment, never on a frame. No "Must fix", "Blocker" or "Works" on a frame.
- Mark the card of the step where the bug shows with `data-cf-bug`: one card per bug, in the part where it shows. Copy `examples/frame-bug.dc.html`.
  - That card always has a light red background, a red title and a soft red line. Its green outline shows during its step, like every other card. Never draw a red outline on it.
  - Its line names the wrong thing on screen, with the real values: "Filter says Done, but the 3 open tasks stay." Never only "The load fails."
  - Its picture puts the wrong thing next to what it should match, such as the filter above the old rows.
  - With all animation off, the drawing shows the bug step.
- At the bug step, mark the wrong part of the screen with `data-cf-bug-mark`. Copy `examples/frame-bug.dc.html`.
  - Mark every part that the card line names, such as the Done filter and the 3 old rows.
  - The mark is a light red background, the same red as the bug card. Change the real part itself. Never add an outline, an arrow or a label.
  - The mark shows only during the bug step. Write the marked look in the part's own style, so it shows with all animation off. Its keyframes bring back the normal look in the other steps.
  - A `compare` frame has no mark.
- On the canvas, the row title gives the count line of the report, for all bugs: "2 bugs on the Tasks page". Name each board "Bug 1 (from this branch) · <title>" or "Bug 3 (old, also on <base branch>) · <title>". Leave 80 px between the frames of one bug and 240 px before the next bug.

## The check

Run the check before you publish, with the files of one row in reading order:

`python3 scripts/check_frames.py <frame file> [<frame file> ...]`

A frame that fails is not published. Fix every `FAIL` line and run the check again. Never remove a `data-cf` slot to make the check pass. For a bug row it also prints a `BUGS drawn:` line with the bugs it sees. It refuses a bug frame with no `data-cf-bug-mark`. The bug red passes the color check only on a marked part.

The check cannot see everything. It cannot click: on the canvas, press Play on a looping frame and click each card and the badge yourself. It cannot see if a drawing looks like the real product: compare the two pictures yourself, as `real-screen.md` says. It cannot see a mark drawn on the design. It cannot see if a bug frame rests on its bug step, if the bug card names the wrong thing, or if the mark sits on the wrong part. Those rules are yours to keep.
