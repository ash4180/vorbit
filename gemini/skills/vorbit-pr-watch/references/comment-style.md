# Comment style

Read this before you write any text for other readers. That means the PR comment, the approval text, and the Slack draft.

## Rules for all three

1. Write in first person. The text posts from the user's account.
2. Never mention Claude, an agent, a tool, or the user by name.
3. Use plain words. Sentences are 12 words or fewer. One idea each.
4. Never use a long dash. That means an em dash or an en dash. Use a comma, a period, or a colon.
5. Never choose "Request changes". Post a plain comment.
6. Thank the author first.
7. Small ideas go under "feel free to skip".
8. One comment per head commit. The monitor file's `Commented SHA` tells you if one exists.
9. Never write "Blocker" or "Must fix".

## PR comment

Write it to a file in the QA run folder. Use the Bug numbers from pr-watch Step 4.

Parts, in this order:

1. Thanks, plus one line on what the PR does.
2. Where you tested ("I checked it on DEV:"), then bullets. Each bullet is a check that works, with real numbers. A check that works never gets a frame or a Bug number.
3. "**From this PR**", then the bugs from this branch.
4. "**Old bugs (also on <base branch>)**", then the old bugs. Their numbers go on from part 3. Each says it is old, not from this PR, and that a follow-up ticket is fine. Leave this part out when there are none.
5. "Feel free to skip:" small ideas. Leave this out if you have none.
6. One closing line: the rest looks good, and which bugs you need fixed before you approve.

Each bug, in this order:

1. Its number and a bold one-line name of what goes wrong.
2. "Steps on <environment>:" and numbered steps. Each step says who does what.
3. "Result:" what you see, with the real values. Then what it should be.
4. One link per frame of this bug. "Watch it step by step:" for a looping frame, then "Press Play, then click a step card to stop on that step." "Compare:" for a compare frame. "See it:" for a still frame. A looping frame's link is `<canvas url>#play-<file name without .dc.html>`. A still frame's link is `<canvas url>#artboard-<file name without .dc.html>`. No pictures or GIFs when frame links exist.
5. "My guess:" a short cause. Name the file only if you are sure. Then ask for the fix: "Could ...?"

With no findings row (pr-watch Step 5, screenshot path), part 4 is one picture instead. "See it:" with `{{image:<N>}}`, the bug's marked picture from the QA result. The red box on it shows the place of the bug. `<N>` counts in the order of `--images`. A bug with a `before` picture in the result gets a second line: "Before the change:" with its own `{{image:<N>}}`.

Example:

```markdown
Thank you for this PR. The new highlight makes matches easy to spot. I checked it on DEV:

- One-word searches highlight all 6 matches in the test chat.
- Clearing the search removes every highlight.
- A search with no match shows "No results".

**From this PR**

1. **A space at the end hides most highlights.**
   Steps on DEV:
   1. Open an incident chat that has the word "test" 6 times.
   2. Type "test " in the search box, with a space at the end.

   Result: the box says "6 matches", but only 2 words are highlighted. It should highlight all 6.

   - Watch it step by step: [Bug 1 · Space hides highlights](https://claude.ai/artifact/<id>#play-01-space-hides-highlights). Press Play, then click a step card to stop on that step.
   - Compare: [Bug 1 · All 6 matches highlighted](https://claude.ai/artifact/<id>#artboard-02-all-six-highlighted).

   My guess: the search text is not trimmed before it is matched. Could you trim it first?

**Old bugs (also on dev)**

2. **Long messages lose their last highlight.**
   Steps on DEV:
   1. Open a chat with a 600-character message that ends in "test".
   2. Search for "test".

   Result: the box says "1 match", but nothing is highlighted. It should highlight the last word. This is old, not from this PR. A follow-up ticket is fine.

   See it: [Bug 2 · Long message](https://claude.ai/artifact/<id>#artboard-03-long-message).

Feel free to skip: the story could show a long search term too.

Everything else looks good to me. Happy to approve once Bug 1 is in.
```

## Approval text

Short and soft. Two to four sentences. The user pastes it when they approve. With `Auto-approve` you post it.

1. Say it looks good, and thank the author.
2. Say what you tested and on which commit.
3. Say what stayed "Not done" and why, when something did. For example: "I could not test Korean text. Dev has no Korean chat data."

## Slack draft

Write it as the user. One to three short sentences.

1. Say the PR number and that you approved it.
2. Say what stayed untested, when something did.
3. Link the PR.

Never send it. Save it with the draft tool. Tell the user it is waiting.
