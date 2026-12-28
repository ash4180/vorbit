// Temporary screenshot helper for one QA run. Copy it beside the flow tests and
// import it there. Delete it when the run ends. Never commit it.
import fs from 'node:fs';
import path from 'node:path';
import type { Page } from '@playwright/test';

const PARTS =
  'a,button,input,select,textarea,label,img,svg,h1,h2,h3,h4,h5,h6,p,li,td,th,tr,table,' +
  'form,nav,header,footer,main,section,article,aside,dialog,[role],[data-testid]';
const MOST_PARTS = 500;

// Saves <name>.png, the full page, and <name>.boxes.json, the place of each part
// of the page at that moment. Both go to the folder QA_OUT_DIR names.
// mark_bugs.py draws a bug's red box from the boxes file, so the box is never a guess.
export async function qaShot(page: Page, name: string): Promise<void> {
  const folder = process.env.QA_OUT_DIR;
  if (!folder) throw new Error('QA_OUT_DIR is not set. Run the test with the command in recording.md.');
  fs.mkdirSync(folder, { recursive: true });
  const boxes = await page.evaluate(
    ([selector, most]) => {
      const parts = [];
      // The full-page picture holds only the page's own scroll area. A row scrolled out of
      // view inside a list is not in it, and must not use up the places of what is.
      const pageWidth = document.documentElement.scrollWidth;
      const pageHeight = document.documentElement.scrollHeight;
      for (const element of document.querySelectorAll<HTMLElement>(selector as string)) {
        const box = element.getBoundingClientRect();
        const left = box.left + window.scrollX;
        const top = box.top + window.scrollY;
        if (left >= pageWidth || top >= pageHeight || left + box.width <= 0 || top + box.height <= 0) continue;
        const style = getComputedStyle(element);
        if (box.width < 1 || box.height < 1 || style.visibility === 'hidden' || style.opacity === '0') continue;
        const words =
          element.getAttribute('aria-label') || element.getAttribute('placeholder') ||
          element.getAttribute('alt') || element.innerText || '';
        parts.push({
          n: parts.length,
          tag: element.tagName.toLowerCase(),
          role: element.getAttribute('role'),
          text: words.replace(/\s+/g, ' ').trim().slice(0, 80),
          x: Math.round(left),
          y: Math.round(top),
          width: Math.round(box.width),
          height: Math.round(box.height),
        });
        if (parts.length === most) break;
      }
      return { scale: window.devicePixelRatio, parts };
    },
    [PARTS, MOST_PARTS],
  );
  await page.screenshot({ path: path.join(folder, `${name}.png`), fullPage: true });
  // One part per line, so a text search for a part's words prints its number.
  const lines = boxes.parts.map(part => JSON.stringify(part)).join(',\n');
  fs.writeFileSync(path.join(folder, `${name}.boxes.json`), `{"scale": ${boxes.scale}, "parts": [\n${lines}\n]}\n`);
}
