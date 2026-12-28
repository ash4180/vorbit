# Vorbit in the Claude app

Add vorbit to your Claude account once.
Then it works in the Claude app on the web, on the desktop and on the phone.
It updates by itself when `main` changes.

## Add it

Use a web browser for these steps. The desktop app would add it to your computer, not to your account.

1. Open [your plugins](https://claude.ai/customize/plugins/yours).
2. Press "Add", then "Add marketplace".
3. Type the full address: `https://github.com/ash4180/vorbit`. The list may not show it. Then press "Use" at the bottom.
4. Press "Sync". Add the plugin `vorbit-app`. Skip the plugin `vorbit`: that one is for Claude Code.
5. In "Add", then "Manage marketplaces", turn on "Sync automatically".

On a Team plan, the owner decides which marketplaces are allowed.
Claude refuses this one? Ask the owner to allow `ash4180/vorbit`.

## What works in a normal chat

`explore`, `prd`, `epic`, `ticket`, `concept`, `prototype`, `figma`, `journey`, `webflow`, `ux`, `ui-patterns`, `teach` and `adhd`.

Type `/` in the message box and pick one. Or describe what you want.

## What needs Claude Code

`implement`, `implement-loop`, `review`, `qa`, `prepare-pr`, `pr-watch` and `tutorial`.
They need a terminal, git and a project folder.
You see them in a normal chat too. There they tell you to open the project in Claude Code.
The Code tab of the desktop app also works.

## Good to know

- A skill gives you its file in the chat, such as `prd.md`. Save it. The next chat cannot see it.
- `epic` and `prototype` read your code. Open the project folder in the app first. Or use them in Claude Code.
- ADHD output mode does not start by itself in a normal chat. Ask for it there.
- Skills that use Figma, Linear, Mobbin, Notion or Webflow need those connected.
- The Code tab of the desktop app uses this copy, not the vorbit on your computer. It is complete, so nothing is missing and nothing shows twice.

To use only one skill, see [download-a-skill.md](download-a-skill.md).
