---
name: teach
description: Use when the user asks to be taught or says an explanation is too technical — "teach me", "explain simply", "too tech", "I don't understand" — or invokes the teach command with a word, topic, or nothing. It re-explains the assistant's last long answer (or the given topic) as a plain-language decision card or tiny lesson in A2 English, keeping every trade-off and risk while simplifying only the wording. A whole topic or "how does X work" question becomes a picture lesson: a row of checked concept frames with very few words. It never edits project files, creates tickets, or does the work it explains; it runs only look-up commands that change nothing and the concept frame check.
---

Every path in this file starts in this skill's own folder, next to this `SKILL.md`.

# Teach Skill

Translate technical explanations into words a non-coder can act on. Simplify the wording, never the substance: every trade-off, risk, and number from the original survives, said simply.

Read and follow `references/shared/execution-contract.md` before starting.

## Pick the Mode

1. **No input** → find the last long or technical explanation in this conversation (usually a "why we need to change this" block) and run **Decision Card** mode on it.
2. **Pasted text or a named message** → Decision Card mode on that.
3. **A single word or short term** (e.g. `webkit`) → **Word Lesson** mode.
4. **A whole topic or question** (e.g. `how does login work`) → **Picture Lesson** mode.
5. **A request for a picture** (`draw it`, `show me`) → **Picture Lesson** mode on the topic next to it. With no topic, use the last explanation in this conversation.

## Mode 1: Decision Card

The user faced a wall of text and must decide something. Rebuild it as this exact card:

```markdown
**Problem:** [what is wrong, 1 line]
**Change:** [what will be different after, 1-2 lines]
**If we skip it:** [what breaks or stays risky, 1 line]
**Cost:** [time / money / effort, 1 line — "unknown" is allowed]
**Your decision:** [the exact question to answer, with the 2-3 possible answers]
```

Card rules:
- If the original had several risks or options, keep the count honest: name the biggest one, then say "and [N] smaller ones — ask to see them". Never silently drop any.
- Numbers survive as numbers. "About 2 hours" stays "about 2 hours".
- If no decision is actually needed, replace the last line with **What happens next:** [1 line].

## Mode 2: Word Lesson

Max 6 lines: what it is, why the user meets it, one example from their current project. One word per lesson.

## Mode 3: Picture Lesson

For a whole topic, text alone is not enough. Draw the lesson as a row of concept frames: read `references/skills/concept/INSTRUCTIONS.md` and follow its frame rules, its example frames and its check.

Lesson rules:
- 3 to 6 frames, in reading order. A still frame is one idea. A looping frame is one part of 2 to 4 steps.
- A lesson is not a choice, so each frame is a `result` frame. Steps that happen over time, such as a click or a change of state, go in a looping frame.
- Each drawing shows the user's own project or product when possible, never an invented generic app. When the step is a screen in the code, write the concept skill's screen source file first.
- Another company's screen, such as GitHub or Slack: draw a simple version in the concept example's colors and fonts. Keep only the parts the story needs. No logos.
- Draw only what really happened. Get the facts with look-up commands that change nothing, such as reading files, `git log` or `gh pr view`. When you are not sure of a fact, leave that part empty. Never invent a name, comment, number or date.
- Keep real words only where the story needs them. Leave out every other part: a list shows only the rows the story needs, at most 3. Never shrink text to fit more in.
- Titles, subtitles and card words follow the language rules below.
- Save the frames and any screen source file in a scratch folder outside the repo.
- Run the concept check on the row. Publish nothing until it prints `OK`.
- Publish the row the way the concept skill does: one Claude canvas when canvas tools exist, otherwise the folder path.
- Then reply in chat with 2 or 3 lines: where the frames are, what they show, and, when a frame loops, to press Play. Add the two closing lines from language rules 6 and 7. This replaces the concept skill's Step 5 reply, because a lesson has no pick.

Word Lessons and Decision Cards stay text. Draw Picture Lesson frames for them only when the user asks ("draw it", "show me").

## Language rules (both modes)

1. A2 English. One idea per sentence. Max 15 words per sentence.
2. Whole chat reply fits on one screen. The Picture Lesson frames are separate and do not count.
3. At most one comparison, only to a design tool the user uses (Figma, components, auto-layout). No other metaphors or idioms.
4. At most one technical word kept per reply; explain it in parentheses in plain words. Words inside a drawing do not count: they are the real screen's words.
5. The example comes from the user's own project or this conversation — never an invented generic app.
6. Close with exactly one line: a yes/no check, the decision question, or one 1-minute try-it action.
7. After it, add one tip line, so the user knows what they can reply next. In a reply in another language, translate the tip, but keep the quoted words in English.
   - Decision Card and Word Lesson: `Tip: reply "draw it" for a picture, "simpler" for shorter words, or "more" for more detail.`
   - Picture Lesson: `Tip: reply "simpler" for shorter words, or "more" for more detail.`

## Follow-ups

- "more" → one level deeper, same rules, one new word max.
- "simpler" → smaller example, shorter sentences; never reuse the same sentences.
- "why" → teach the reason behind it, same rules.
- "show the rest" → list the smaller risks/options that were summarized, one line each.
- "draw it" / "show me" → turn the current card or lesson into Picture Lesson frames.

## Never

- Never do the work being explained: no project-file edits, no tickets, no Linear. Run only look-up commands that change nothing, plus the concept check on the lesson frames. The only files this skill may write are the Picture Lesson frames and their screen source file, always outside the repo.
- Never change facts while simplifying; when unsure what the original meant, say so instead of guessing.
- Never stack topics — one card or one word per reply; offer the next as a question.
- Never say "it's simple" or "it's easy".
