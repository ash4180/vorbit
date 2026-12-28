# The 12 UX checks

Read in Step 1 and Step 4. Every browser check gets these, on each new or changed screen it passes. They come from what the user points out most often on real screens.

"Looks bad" is never a finding. A finding names what differs, from what: the ticket, the standard page, the design, or the base branch.

## How to look

1. The flow test saves a full-size screenshot at every result: after load, after each action, in the empty state, in the error state.
2. Judge from the full-size screenshots. Never from a thumbnail: small pictures hide a wrong toolbar or a missing gap.
3. Two checks need a second picture to compare with. Take it in the same run, at the same screen size:
   - **The standard page**, for check 1. See "The standard page" below.
   - **The same screen on the base branch**, for check 6. Start the base branch's app on a second port, or read the screen's code in `git show <base>:<file>`.
4. Only new or changed screens are judged. A problem on a screen this branch did not change is tagged `old` and never blocks.

## Main checks: a problem here fails the check and blocks the merge

| # | Name in the result file | What to check |
|---|---|---|
| 1 | `consistent` | The screen uses the shared parts, and matches the standard page of its page type: page header, toolbar row, table, spacing, the place of the main button, the empty state. Matches the Figma design when the ticket links one. A hand-made copy of a shared part is a finding, even when it looks the same. |
| 2 | `nothing-extra` | Every new field, button, label, icon and message was asked for by the ticket. List each new element and find its line in the ticket. An element nobody asked for is a finding. |
| 3 | `words` | The screen uses the ticket's words, and one word for one thing across screens (not "Workspace" here and "Team" there). Button text says what the button does. No inside words (ids, code names) reach the user. |
| 4 | `layout` | Placement, spacing and alignment. Measure the gaps between blocks and compare them with the standard page: read the real numbers from the page (`getBoundingClientRect`), do not guess from the picture. Nothing touches or overlaps. Things that belong together line up. |
| 5 | `feedback-and-state` | Each action shows it is working, then that it worked or failed. After the action the screen shows the true state: the new row is there, the count is right, a reload shows the same. |
| 6 | `needed-information` | The person can still see what they need to do the task. Compare with the base branch: every piece of information the old screen showed is still shown, unless the ticket removes it. A column, a status or a number that went missing is a finding. |

## Quick checks: a problem here is reported and never blocks

Each one is a step in a flow that already passes that screen. Never a check of its own.

| # | Name in the result file | What to do |
|---|---|---|
| 7 | `long-text` | Type a very long name, and show many rows. Nothing runs over another element or off the screen. |
| 8 | `keyboard-and-focus` | Do the main task with Tab, Enter and Escape. You can always see where the focus is. Escape closes a dialog. |
| 9 | `screen-size` | Use the smallest screen the project's own test setup supports. Test phone width only when the web app has a phone layout. Nothing is cut off, and everything can be clicked. |
| 10 | `confirm-before-delete` | Delete and other one-way actions ask first, or can be undone. |
| 11 | `empty-state` | With no data, the screen says so and says what to do next. It is not blank. |
| 12 | `error-message` | Cause one error a user can cause: a wrong or empty input. The message says what is wrong and how to fix it, in plain words, next to the field. |

## The standard page

The standard a screen is compared with, in this order. Use the first one that exists, and name it in the finding.

1. A written rule in the repository for this page type (its UI rules file or a ticket the rules name).
2. `golden-pages.md` in `~/.vorbit/qa/<repo>/`: one picked page per page type.
3. Neither exists: the closest page of the same type on the base branch, for example another list page for a list page. Say in the result that no standard page is set and which page you used.

"Same" means the same layout. One missing button the page does not need is still the same. A different toolbar, column width, tab row or save button place is a difference.

## Writing a UX finding

1. It is a bug with `kind: ux` and the check's name from the tables above.
2. Its steps say what the person does and sees, with real values: "The filter row sits 4 px under the page header. Invoices keeps 24 px."
3. It has a screenshot. For checks 1, 4 and 6, crop both screens to the same area.
