---
description: Explain the last answer in plain words, teach one word, or explain a topic with pictures on a canvas. Add "draw it" for a picture of the last answer.
argument-hint: "[empty = last answer | draw it = last answer as a picture | a word | a topic = picture | pasted text]"
allowed-tools: Read, Grep, Glob, Write, Edit, Bash(python3:*), Bash(git log:*), Bash(git show:*), Bash(gh pr view:*), Artifact
---

Read `${CLAUDE_PLUGIN_ROOT}/skills/teach/SKILL.md` and follow it. Read the file directly, do not call the Skill tool for it.

**Input:** $ARGUMENTS
