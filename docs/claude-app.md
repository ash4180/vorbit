# Vorbit in the Claude app

Add vorbit to your Claude account once.
Then it works in the Claude app on the web, on the desktop and on the phone.
It updates by itself when `main` changes.

## Add it

1. Open [your plugins](https://claude.ai/customize/plugins/yours).
2. Press "Add", then "Add marketplace".
3. Type `ash4180/vorbit`.
4. Add the plugin `vorbit-app`. Skip the plugin `vorbit`: that one is for Claude Code.
5. In "Add", then "Manage marketplaces", turn on "Sync automatically".

On a Team plan, the owner decides which marketplaces are allowed.
Claude refuses this one? Ask the owner to allow `ash4180/vorbit`.

## What works in the app

`explore`, `prd`, `epic`, `ticket`, `concept`, `prototype`, `figma`, `journey`, `webflow`, `ux`, `ui-patterns`, `teach` and `adhd`.

Type `/` in the message box and pick one. Or describe what you want.

## What stays in Claude Code

`implement`, `implement-loop`, `review`, `qa`, `prepare-pr`, `pr-watch` and `tutorial`.
They need a terminal, git and a project folder.

## Good to know

- A skill gives you its file in the chat, such as `prd.md`. Save it. The next chat cannot see it.
- `epic` and `prototype` read your code. Open the project folder in the app first. Or use them in Claude Code.
- ADHD output mode does not start by itself in the app. Ask for it in the chat.
- Skills that use Figma, Linear, Mobbin, Notion or Webflow need those connected.
- Claude Code also gets the plugins of your account. It keeps the vorbit you installed and skips this copy, so nothing shows twice.

To use only one skill, see [download-a-skill.md](download-a-skill.md).
