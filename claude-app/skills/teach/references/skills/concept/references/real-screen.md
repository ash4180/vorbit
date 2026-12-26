# The Real Screen

A frame about a screen that exists starts from a copy of that screen. A script makes the copy from the running app. The copy has the real components, colors, type and spacing, and every part of it can still be edited on the canvas.

The goal: one look, and the designer sees their own app.

## Step 1: Open the app, logged in

1. Use the app the project tests on: its DEV site, or the local app.
2. Find the project's own login step. It is often a setup or seed script of the browser tests. It saves a login file (a Playwright storage state).
3. Run that step yourself when the login file is missing.
   - Run it with no visible browser window. The user is working on the same computer, and a window that opens takes their screen and their keyboard.
   - When the project's command opens a window (a `--headed` flag, or `headless: false`), run the same step without that flag. Open a window only when the step fails without one, and tell the user first.
   - Log in once and use that one login file for the whole row. Never log in again for each frame.
4. Never stop to ask the user to log in. The test accounts of the project are enough.
5. Never print a password or a key.

## Step 2: Copy the screen

`node scripts/screen_copy.mjs copy <url> --out <NN-short-name.dc.html> --login <login file> --project <project folder>` (the script is in this skill's directory)

- `--project` is a folder that has Playwright installed. Most projects with browser tests have it.
- The script opens no visible window. Any browser script you write yourself must not open one either.
- `--focus <selector>` names the part the idea is about, such as a popup, a panel or a row. The drawing then shows that part at real size, with the page around it. Use it for most frames.
- Leave `--focus` out only when the idea is about the layout of the whole page. The whole page is then made smaller to fit.
- Keep the default browser size. It has the shape of the drawing, so the whole page fills it. With another `--size`, the page is cut at the right or at the bottom.
- `--do <step>` reaches a state before the copy: `click:<selector>`, `hover:<selector>`, `fill:<selector>=<text>`, `press:<key>`, `show:<selector>`, `wait:<milliseconds>`.
- `--tile "<selector>|<title>|<line>"` adds a tile with a real picture of one part.
- `--do` and `--tile` run in the order you write them. So a tile shows the page as it is at that point: write the tile of the closed menu before the click that opens it.
- `--kind`, `--chip`, `--title` and `--subtitle` set the words of the frame.

The script writes three things next to each other: the frame file, `<name>.real.png` (a picture of the real page), and an `assets` folder (fonts, pictures, tile pictures).

Then read its report:

- Exit code 3 means the login has expired. Run the login step again, then the copy again.
- Open `<name>.real.png`. An error page or a half-loaded page is not the screen. Fix the address or add a `--do wait:` step, and copy again.
- `notes` lists what the copy could not keep. Say so in your reply when it matters.

A screen that is not built yet: copy the nearest real page as the shell, and put the new content inside it.

## Step 3: Make each idea by editing the copy

- The `today` frame is the copy, unchanged.
- An idea frame starts as a copy of the `today` frame file. Change only what the idea changes. The copied screen is the part with `data-cf-screen`.
- A new part: copy a real element that is already in the copied screen, and change its text. Do not write a new button or a new row from memory.
- The component is not on this page: copy a page that has it with the script, and take the element from that file.
- A style the app does not have: write it by hand, and say "new style" in the subtitle.
- Many parts carry a fixed `width` and `height`. This keeps the copy exactly like the page. When your text is longer than the old one, remove the fixed size from that part.
- To show another part of the page, change only the `translate` values on the `data-cf-screen` element.
- The copied page must cover the whole drawing, 800 by 600 px. An empty band beside the page, or a thin strip of a side menu at the edge, is wrong. The script places the page so this does not happen. Check it again after you change `translate`, `scale` or `--size`.
- A state that exists today is a tile with a real picture (`--tile`). A new state is a tile with an edited copy of the part.
- In a looping frame the copy is the base. Animate only the parts that change.
- The data on the screen stays as it is on the test site. The canvas is private. Tell the user when a frame shows names or emails, so they know before they share it.

## Step 4: Look at it

1. `node scripts/screen_copy.mjs shot <frame file> --out <picture.png>`
2. Open that picture and `<name>.real.png`, and compare them.
3. A `today` frame must look like the real page. An idea frame must differ only where the idea differs.
4. Fix every clear difference, then look again.

## Step 5: The files on a canvas

The frame points at files in `assets/`. A canvas cannot load them from there.

1. Upload every file in `assets/` to the canvas as an asset.
2. Replace each `assets/<file>` in the frame with the address the canvas gives for it.
3. Then publish the frame.

Without a canvas, keep the `assets` folder next to the frame files.
