---
name: prd
description: Use when the user asks to define a feature as a product requirements document or to review whether the branch epic plan covers an existing PRD. In creation mode it clarifies requirements, drafts user stories, acceptance criteria, flows, constraints, and success metrics, then writes the approved PRD to the branch spec file after approval. No Linear connection is required; do not use for early brainstorming, engineering decomposition, implementation, or posting Linear summaries (that is the ticket skill).
---

Every path in this file starts in this skill's own folder, next to this `SKILL.md`.

# PRD Skill

Create a branch spec file that captures a product requirement. No fluff, just what needs building.

Read and follow `references/shared/execution-contract.md` before starting.

Read `references/shared/spec-files.md` for spec path resolution, write guards, and file ownership before any spec read or write.

Read `references/shared/glossary.md`: use the project's `CONTEXT.md` glossary terms when it exists, and record newly agreed terms there.

## Step 1: Gather Context (Draft First)

The goal is a drafted PRD before touching the filesystem. Connection problems must never block drafting.

**Source-of-truth rule:** The spec file `.vorbit/prd.md` in the current worktree is the canonical PRD and the confirmed output of this skill. Linear tickets, pasted text, and explicit local files are import inputs, not competing sources of truth. Preserve their intent, record their provenance in the draft working notes, and normalize them into the spec file rather than continuing to maintain two PRDs.

Resolve context in this order:

**IF a spec file already exists for the current branch:** read it and treat this run as a revision of that file.

**IF a Linear ticket URL or ID is provided (legacy PRD, existing draft, similar feature, etc.):**
1. Read `references/shared/mcp-tool-routing.md`; verb names describe intent — never substitute an operation name remembered from another runtime
2. Fetch the source ticket with the connector's issue-read operation and read its description for context
3. Restructure: keep the source intent, normalize wording to the schema below, mark gaps as `TBD-###`, record `Imported from: <ticket URL>` in the draft working notes

**ELSE IF the user pastes legacy content or gives an explicit local file path:**
1. Use the pasted text directly, or `Read` the user-specified local file
2. Record `Imported from: [pasted content | local path]` in the draft working notes
3. Ask for referenced content that is missing, then restructure as above

**ELSE IF a non-Linear URL is provided:** ask the user to paste/export its contents. Do not imply that the external document is canonical and do not guess its contents.

**IF conversation already covers the feature:** use that context as input.

**IF starting fresh:** proceed to Step 2. Nothing needs to exist before drafting; the spec file becomes canonical only after the approved write step.

## Step 2: Clarify Requirements

**Rule: ask about every meaningful uncertainty. Do not silently guess.** Every factual requirement and numeric target must trace to user input, a cited source artifact, or a durable rule. Treat inferred privacy, persistence, retention, permissions, exclusions, and metric targets as questions, not facts.

Use `AskUserQuestion` and batch related unknowns together. A few rounds normally suffice; when unknowns remain after that, park them as TBDs (below) rather than continuing to interrogate. Focus on:
1. **Problem** — user pain and why this matters
2. **Users** — who is affected, primary vs secondary
3. **Scope** — what is in and what is out
4. **Constraints** — compliance, timing, platform, integration limits
5. **Edge cases** — failure paths and unusual but realistic usage
6. **Success metrics** — measurable outcomes

For anything still unknown:
1. Mark it inline as `TBD-001`, `TBD-002`, ... where it would appear in the PRD
2. Ask the user via `AskUserQuestion` (batched)
3. Replace the `TBD` with the answer before write confirmation
4. If the user can't or won't resolve it, leave the ID with a short label and classify it as `implementation-affecting` or `non-blocking`. Anything that can change observable behavior, AC wording, flow branches, API/data contracts, task boundaries, dependencies, or test criteria is `implementation-affecting`; epic planning must block until it is resolved. Never invent a number or promote an inference into a constraint merely to remove a TBD

Every `TBD` must have a matching question attempt.

## Step 2.5: Agree on the Scope Breakdown

Before writing detailed flows and acceptance criteria, propose the separate user outcomes from the user's actual request and source material. Use short bullets in the project's own terms; do not introduce unrelated example features.

For each proposed outcome, show:
- **Finished result:** what the user can do when this piece is complete
- **In scope / Out of scope:** what belongs here, what belongs to another outcome, and any confirmed exclusions
- **Depends on:** another proposed outcome or an existing capability that must work first; explain what is needed, or say `None`
- **Now / Later:** propose whether it belongs in this PRD or is deferred, with a reason

Split by complete user outcomes, not screens, frontend/backend layers, or arbitrary task counts. Keep validation, errors, and recovery with the outcome they make usable. One outcome is enough for a small feature; do not force several stories. Each included requirement needs one owning story; shared product constraints stay in Constraints.

Review the breakdown with the user before expanding it. Reuse scope decisions already agreed in this session or an approved source; ask only about gaps or proposed changes. Resolve overlaps, missing outcomes, and dependencies on deferred work. If two proposed outcomes require each other to deliver any usable result, propose combining them or redrawing their boundaries. If scope remains unresolved, show the proposed breakdown and questions and report `needs_input`; do not invent a settled PRD.

Turn each agreed **Now** outcome into one `US-###` story. Keep deferred work in `## Later`, without story headings, flows, or acceptance-criteria checkboxes. Reference included dependencies by story ID and needed outcome, and existing capabilities in plain words. On revisions, preserve existing story IDs, give new stories fresh IDs, and show any split, merge, removal, or deferral explicitly; never silently renumber stories.

## Step 3: Generate Draft

Use the template below. Write short prose; avoid big tables.

**Required content:**
- Feature name (3-8 words, no jargon) — this becomes the document **H1** and, after the ticket skill runs, the Linear summary ticket title prefix
- Description: one short paragraph under the H1
- Problem: 1-2 short paragraphs, no tech detail
- User Stories: `US-001`, `US-002`, ... for the agreed Now outcomes only, each with its scope boundaries, prerequisites, and exactly one colocated user flow followed by acceptance-criteria checkboxes
- Later: agreed deferred work and why it is deferred, or `None agreed`
- Constraints
- Success Criteria with confirmed, sourced numbers; use `TBD-###` when a target is unknown

Do not fill required sections by invention. Put unresolved assumptions in `## Open Questions` with their provenance and impact classification. A structurally complete review draft may contain permitted TBDs.

Before showing the draft, run the coverage gate: every agreed Now outcome has exactly one story, every acceptance criterion is satisfied by at least one step in its own story's flow, and deferred work has no executable story. Check that dependencies reference included stories or existing capabilities, with no self-dependency or cycle. This is a check, not a section — verify it, state the result in chat, and keep the mapping out of the spec body.

If the user requested a draft or review only, stop after showing it; do not ask to save and do not write any file. Report `needs_input` when an implementation-affecting TBD remains, otherwise `completed`. For creation requests, ask after the draft: **"Does this look good? Ready to save the PRD to the branch spec file?"**

### Template

```markdown
# [Feature Name]

Branch: [current branch name]

## Description

[1-2 sentences summarizing the feature]

## Problem

[1-2 short paragraphs explaining user pain and why this matters]

## User Stories

### US-001: [Title]

As a [user], I want [goal], so [benefit].

**In scope:** [Behavior owned by this story]
**Out of scope:** [Agreed exclusions or work owned elsewhere; otherwise None agreed]
**Depends on:** [Included story IDs and needed outcomes, existing capabilities, or None]

**User Flow:**

1. **Entry:** [which screen, and its starting state]. [User action and what they see]
2. [which screen or field]. [User action and what they see]
3. **Exit:** [observable end state]

**Acceptance Criteria:**

- [ ] [Specific testable criterion]
- [ ] [Another specific criterion]

### US-002: [Title]

As a [user], I want [goal], so [benefit].

**In scope:** [Behavior owned by this story]
**Out of scope:** [Agreed exclusions or work owned elsewhere; otherwise None agreed]
**Depends on:** [Included story IDs and needed outcomes, existing capabilities, or None]

**User Flow:**

1. **Entry:** [which screen, and its starting state]. [User action and what they see]
2. [which screen or field]. [User action and what they see]
3. **Exit:** [observable end state]

**Acceptance Criteria:**

- [ ] ...
- [ ] ...

## Later

* [Agreed deferred outcome and reason, or None agreed]

## Constraints

* [Constraint with reason — what cannot change]
* [Constraint about backend, design, timeline, etc.]

## Success Criteria

* [Confirmed measurable target with a sourced number, or `TBD-###`]
* [Another confirmed target, or `TBD-###`]

## Open Questions

* `TBD-001` — [question] — Impact: [implementation-affecting | non-blocking]
```

### Flow rules

- Every user story represents one end-to-end user outcome and contains exactly one `**User Flow:**`
- Place the user flow after the story statement and scope fields, before its acceptance criteria
- Number the flow steps `1.`, `2.`, `3.`
- Each step names three things: what the user did, which screen or field it happened on, and what they saw as a result
- Mark the first step `Entry` and an observable terminal step `Exit`; write a retry or loop in plain English when it is part of the same outcome
- Split materially different flows or outcomes into separate user stories instead of adding another flow to one story
- Keep the single flow readable without deleting branches, retries, loops, or requirements that belong to its outcome

### Plain-language rules (whole document)

The PRD is written for a non-technical reader, in ADHD-friendly shape. Simplify the wording, never the substance — every rule, limit, and number survives, said simply.

- Plain everyday words. Short sentences, one idea each. High-level: say what must be true for users, not how the code does it
- **No file paths, component names, folder names, API routes, or library names anywhere in the PRD.** Name screens, buttons, and fields the way the user sees them. The epic plan rediscovers the technical anchors during its codebase study — that is where they belong
- Each constraint is one short sentence in product words: what must stay true, plus why when it helps. "Dashboard pages keep their current header; only Settings changes" — not the component that enforces it
- Exact values stay exact: numbers, language codes (en, ko, zh-TW), time targets
- A PRD that needs two screens of constraints or reads like an engineering plan is doing the epic's job — move that content out

### Identifier and coverage rules

- User story IDs are document-unique: `US-001`, `US-002`, ...
- Acceptance criteria carry no IDs. They are plain checkboxes under their story; the story heading already identifies them
- Flow steps carry no IDs. Reference them outside the document as `US-001, flow step 2`
- Coverage gate: every acceptance criterion is satisfied by at least one step in its own story's flow. Resolve any gap before confirmation. Run it as a check and report the result in chat; never write the mapping into the spec

## Step 4: Confirm Draft

Only proceed after the user confirms the draft and any implementation-affecting TBDs are resolved. If they ask for changes, edit the draft in chat and re-confirm. A request for a draft, review, or analysis is not approval to write the spec file.

## Step 5: Write the Branch Spec File

1. Resolve the spec folder and run the write guards per `references/shared/spec-files.md`: worktree root, current branch, protected-branch check, `.gitignore` line.
2. Create `.vorbit/` when missing.
3. Write the full approved document to `prd.md`, starting at the H1, with the `Branch:` line filled in.
4. When revising an existing `prd.md`, preserve any `## Linear Sync` section verbatim at the end of the file — it belongs to the ticket skill.
5. Re-read the written file and confirm it matches the schema (story count, one flow per story, required sections).

No direct Linear write happens in this skill. Ticket creation is the `/vorbit:ticket` workflow: one summary ticket per story, detail stays in the spec files. If the user asked for a ticket in this request, run `/vorbit:ticket` right after the PRD is written; otherwise offer it as the next step.

## Step 6: Report

- Spec file **path** and branch name
- Quick summary: X user stories, X colocated flows, Z success criteria
- If `.gitignore` was updated, say so
- Reminder: the file lives only in this worktree and is gitignored; deleting the worktree deletes it, and Linear holds only summaries
- Source note: the spec file is now canonical; include legacy import provenance when applicable
- Suggested next steps:
  - `/vorbit:epic` to break the PRD into an ordered task plan
  - `/vorbit:ticket` to post short human-readable Linear summaries
  - `/vorbit:journey` to draw a flow diagram in FigJam

---

## Coverage Review Mode

When asked to review whether the epic plan fulfills the branch PRD:

1. Resolve the spec folder per `references/shared/spec-files.md` and read both `prd.md` and `epic.md`. If either is missing, report which one and stop — check `git worktree list` for a sibling worktree that may hold them.
2. Verify one `## US-###` story section in `epic.md` per PRD story, and map every acceptance criterion to task(s) inside that story's section.
3. Flag missing or duplicate story sections, tasks that quote criteria from a different story, deferred or excluded work turned into tasks, lost prerequisites, duplicate shared work, and work that **cannot be bundled** into an existing task as gaps; bundle-able housekeeping is not a gap.
4. Report: topology check, coverage matrix (story → tasks), gaps, verdict (covered / has gaps).

---

# Schema & Validation

All sections below are required.

| Section | Rules |
|---------|-------|
| Title (H1) | 3-8 words, no jargon. Becomes the spec title and the ticket title prefix |
| Description | 1-2 short sentences, plain English, no tech detail |
| Problem | 1-2 short paragraphs of user pain, not the technical fix |
| User Stories | One per agreed Now outcome; story statement, In scope, Out of scope, Depends on, exactly one colocated flow, then testable acceptance-criteria checkboxes |
| Later | Deferred outcomes and reasons, or None agreed; no executable stories or criteria |
| Constraints | Plain-language product limits — what must stay true; no file paths or component names |
| Success Criteria | Sourced numbers (percentages, times, counts), or classified `TBD-###` placeholders |

- **AC coverage**: every acceptance criterion is satisfied by at least one step in its own story's flow. Verified before the draft is shown; reported in chat, never persisted as a section
- **TBD**: allowed in Constraints, Success Criteria numbers, and flow details that depend on later design decisions only — never in Problem, Users, or User Stories. Every `TBD-###` has a matching question attempt and impact classification

## Common Mistakes

| Wrong | Right | Why |
|-------|-------|-----|
| "We need JWT auth" | "Users cannot access personalized features without accounts" | Problem describes user pain, not the technical fix |
| "Users should be happy with login" | `TBD-001` — target completion rate and time threshold — Impact: non-blocking | Unknown targets stay explicit until the user supplies real numbers |
| "OAuth2 JWT Token Auth Implementation" | "User Login and Signup" | Title avoids jargon |
| Flow as one arrow chain (`Entry → Submit → Home`) | A numbered list: `1.` Entry, `2.` Submit, `3.` Exit | One step per line, each naming what the user did, which screen, and what they saw |
| A standalone `## User Flows` section | One `**User Flow:**` inside each user story | The outcome, flow, and acceptance criteria stay together |
| Multiple flows inside one user story | Split materially different flows into separate user stories | One story owns one end-to-end user outcome |
| Prefixing criteria or flow steps with IDs | `- [ ] Clicking Create shows an error` | The story heading and the list position already identify them. IDs only earn their keep when something *outside* the document points at them |
| "Reuse `src/components/ui/`; no new UI library" | "Use today's building blocks; do not add a new design system" | File paths and folder names are epic language, not PRD language |
| "`PageHeader` is deliberately title-less for dashboards" | "Dashboard pages keep their current header; only Settings changes" | State the product rule, not the component that enforces it |
