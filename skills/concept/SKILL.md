---
name: concept
description: Use when the user asks to draw, show or sketch an idea, a concept, design options, a before and after, a flow, findings or a plan as pictures on a canvas, or when another skill must present ideas visually. It draws each idea as one concept frame from a fixed template (a big drawing of the design in its real place, up to four small state tiles, very few words), starts a row with the current state, marks the pick, reads the real screen first so the drawing matches the project, runs a check script that refuses frames that are mostly text or that do not match the project, and publishes the row to a Claude canvas or saves it as HTML files. Do not use for a production screen, a clickable prototype (the prototype skill), a written document, or a chart of data.
---

# Concept Skill

Draw ideas as concept frames, so the user can look, compare and choose without reading.

Read and follow `../_shared/execution-contract.md` before starting.

## Step 1: List the frames

Name the row before you draw: the `today` frame first, then one frame per idea. Write next to each frame if it loops or stays still. A flow of more than four steps is several frames: one frame per part of 2 to 4 steps. A result that is not a choice (findings, references, a plan) is a row of `result` frames. Bugs are a row of `bug` frames, one number per bug, with no `today` frame.

Never ask the user which look they want, even when another skill such as explore runs with this one. Draw each look as its own frame, and the user picks from the pictures.

When the idea changes a screen that exists in the code, read `references/screen-source.md` (relative to this skill) and write the screen source file before you draw. Every drawing must look like the real product: the same layout, components, colors, type and features. The check compares each drawing with that file.

## Step 2: Draw each frame

Read `references/frame-rules.md` (relative to this skill) and follow it.

Decide for each frame if the idea happens over time: a flow, an interaction or a change of state. If it does, the frame is a looping demo the user can stop, with one clickable card per step: copy `examples/frame-motion.dc.html`, or `examples/frame-bug.dc.html` for a bug. If not, copy `examples/frame.dc.html`. Both paths are relative to this skill.

Keep the structure, sizes and frame colors of the example. Replace only the content of the `data-cf` slots.

## Step 3: Check

Run the check on the row, in reading order:

`python3 scripts/check_frames.py <frame file> [<frame file> ...]` (the script is in this skill's directory)

Fix every `FAIL` line and run it again. Publish nothing until it prints `OK`. Never fix a `FAIL` about the project by changing the screen source file to match your drawing. Change the drawing.

## Step 4: Publish

- With canvas tools in this session: publish the frames to one Claude canvas of the "Design" type, following that type's instructions. One frame is one artboard. Name each file `NN-short-name.dc.html` in reading order, such as `01-failed-load-keeps-rows.dc.html`: the frame links use that name. A looping frame gets `"is_interactive": true` in its canvas entry, so its cards and its Play and Stop button work. Put the frames of a row side by side, in reading order. A row may have one short title above it. Add no sticky notes.
- Without canvas tools: save the frames as HTML files in one folder and give the user the folder path.

## Step 5: Report

Reply in one or two sentences: where the frames are, and which one is your pick. For a bug row, start with the count line of all bugs. When a frame loops, add one sentence: press Play on that frame, then click a card to hold its step. Reasons and open questions go in this reply, never on a frame.

On a canvas, give one link per frame: `<canvas url>#play-<file name without .dc.html>` for a looping frame, `<canvas url>#artboard-<file name without .dc.html>` for a still one. The canvas is private: say the user must share it before anyone else can open a link.
