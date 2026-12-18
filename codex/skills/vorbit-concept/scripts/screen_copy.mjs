#!/usr/bin/env node
/*
Copy a real screen into a concept frame, so nobody draws it by hand.

  node screen_copy.mjs copy <url> --out <frame.dc.html> [options]
  node screen_copy.mjs shot <frame.dc.html> --out <picture.png> [--select <css>]

copy options:
  --login <file>      Playwright storage state of a logged-in session
  --size <WxH>        browser size, default 1440x1080, the shape of the drawing
  --focus <selector>  the part the frame is about. Default: the whole page, made smaller
  --do <step>         a step before the copy. May repeat.
                      click:<selector>  hover:<selector>  fill:<selector>=<text>
                      press:<key>  show:<selector>  wait:<milliseconds>
  --tile <selector|title|line>   a small real picture of one part. May repeat, 4 at most
  --do and --tile run in the order they are written, so a tile shows the page as it is at that point.
  --kind, --chip, --title, --subtitle   the words of the frame
  --project <folder>  where Playwright is installed. Default: the current folder

Selectors are Playwright selectors, so text=Save works.
Exit codes: 0 done, 1 failed, 2 wrong use, 3 the login has expired.
*/

import { createRequire } from 'node:module';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const TEMPLATE = path.join(HERE, '..', 'examples', 'frame.dc.html');
const DRAWING = { width: 800, height: 600, margin: 24 };
const TILE = { width: 150, height: 112 };
const MAX_TILES = 4;
const TILE_ZOOM = 2;
const STRIP = 80;
const MAX_EXTRA_ZOOM = 1.1;
const SETTLE_MS = 400;
const QUIET_MS = 700;
const LOAD_TIMEOUT_MS = 30000;
const QUIET_TIMEOUT_MS = 10000;
const LOGIN_PATH = /\/(login|signin|sign-in|authorize|sso)\b/i;

class UseError extends Error {}
class LoginError extends Error {}

function parseArgs(argv) {
  const args = { _: [], actions: [] };
  for (let i = 0; i < argv.length; i += 1) {
    const word = argv[i];
    if (!word.startsWith('--')) {
      args._.push(word);
      continue;
    }
    const name = word.slice(2);
    const value = argv[i + 1];
    if (value === undefined) throw new UseError(`--${name} needs a value.`);
    i += 1;
    if (name === 'do' || name === 'tile') args.actions.push({ name, value });
    else args[name] = value;
  }
  return args;
}

function loadPlaywright(project) {
  const require = createRequire(path.join(path.resolve(project), 'package.json'));
  for (const name of ['playwright', '@playwright/test']) {
    try {
      return require(name).chromium;
    } catch {
      // try the next package name
    }
  }
  throw new UseError(
    `Playwright is not installed in ${path.resolve(project)}. ` +
      'Pass --project <folder of the app>, or install it there: npm install -D playwright',
  );
}

function parseSize(text) {
  const match = /^(\d+)x(\d+)$/.exec(text);
  if (!match) throw new UseError(`--size must look like 1440x900, found "${text}".`);
  return { width: Number(match[1]), height: Number(match[2]) };
}

async function runStep(page, step) {
  const cut = step.indexOf(':');
  const action = cut < 0 ? step : step.slice(0, cut);
  const rest = cut < 0 ? '' : step.slice(cut + 1);
  if (action === 'click') return page.locator(rest).first().click();
  if (action === 'hover') return page.locator(rest).first().hover();
  if (action === 'show') return page.locator(rest).first().scrollIntoViewIfNeeded();
  if (action === 'press') return page.keyboard.press(rest);
  if (action === 'wait') return page.waitForTimeout(Number(rest));
  if (action === 'fill') {
    const equals = rest.lastIndexOf('=');
    if (equals < 0) throw new UseError(`fill needs <selector>=<text>, found "${rest}".`);
    return page.locator(rest.slice(0, equals)).first().fill(rest.slice(equals + 1));
  }
  throw new UseError(`unknown step "${step}". Use click, hover, fill, press, show or wait.`);
}

// Wait until the page stops changing, so a half-loaded screen is not copied.
async function settle(page) {
  await page.evaluate(
    ({ quiet, limit }) =>
      new Promise((resolve) => {
        let timer = setTimeout(done, quiet);
        const watch = new MutationObserver(() => {
          clearTimeout(timer);
          timer = setTimeout(done, quiet);
        });
        const stop = setTimeout(done, limit);
        function done() {
          watch.disconnect();
          clearTimeout(timer);
          clearTimeout(stop);
          document.fonts.ready.then(resolve);
        }
        watch.observe(document.documentElement, { childList: true, subtree: true, characterData: true, attributes: true });
      }),
    { quiet: QUIET_MS, limit: QUIET_TIMEOUT_MS },
  );
}

async function openPage(chromium, { url, size, login }) {
  const browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: size,
    deviceScaleFactor: 1,
    storageState: login || undefined,
  });
  const page = await context.newPage();
  await page.goto(url, { waitUntil: 'load', timeout: LOAD_TIMEOUT_MS });
  await page.waitForLoadState('networkidle', { timeout: QUIET_TIMEOUT_MS }).catch(() => {});
  await settle(page);
  return { browser, context, page };
}

function checkLogin(asked, landed) {
  const from = new URL(asked);
  const to = new URL(landed);
  const moved = from.host !== to.host || (LOGIN_PATH.test(to.pathname) && !LOGIN_PATH.test(from.pathname));
  if (moved) {
    throw new LoginError(
      `The page sent the browser to ${to.origin}${to.pathname}. The login is missing or has expired. ` +
        "Log in again with the project's own login step, then run this again with --login <file>.",
    );
  }
}

// Runs inside the page. Returns the screen as HTML with every style written on its element.
// Sizes start free, so the copy still grows when someone edits it. Then the copy is laid out
// next to the real page, and only the parts that come out a different size get a fixed size.
async function serializeScreen() {
  const PROPS = [
    'display', 'position', 'top', 'right', 'bottom', 'left', 'z-index', 'float', 'clear',
    'box-sizing', 'width', 'height', 'min-width', 'min-height', 'max-width', 'max-height',
    'margin-top', 'margin-right', 'margin-bottom', 'margin-left',
    'padding-top', 'padding-right', 'padding-bottom', 'padding-left',
    'border-top-left-radius', 'border-top-right-radius', 'border-bottom-right-radius', 'border-bottom-left-radius',
    'background-color', 'background-image', 'background-size', 'background-position', 'background-repeat',
    'background-clip', 'box-shadow', 'opacity', 'transform', 'transform-origin', 'filter', 'backdrop-filter',
    'mix-blend-mode', 'clip-path', 'mask-image', 'mask-size', 'mask-repeat', 'mask-position',
    'appearance', 'overflow-x', 'overflow-y', 'visibility', 'aspect-ratio', 'object-fit', 'object-position',
    'vertical-align', 'flex-direction', 'flex-wrap', 'justify-content', 'align-items', 'align-content',
    'row-gap', 'column-gap', 'flex-grow', 'flex-shrink', 'flex-basis', 'align-self', 'justify-self',
    'justify-items', 'order', 'grid-template-columns', 'grid-template-rows', 'grid-auto-flow',
    'grid-auto-columns', 'grid-auto-rows', 'grid-column-start', 'grid-column-end', 'grid-row-start', 'grid-row-end',
    'color', 'font-family', 'font-size', 'font-weight', 'font-style', 'font-stretch', 'font-variant-numeric',
    'font-feature-settings', 'font-variation-settings', 'font-kerning', 'font-optical-sizing',
    'text-rendering', '-webkit-font-smoothing', 'word-spacing', 'line-height', 'letter-spacing', 'text-align',
    'text-transform', 'text-decoration-line', 'text-decoration-color', 'text-indent', 'text-overflow',
    'text-shadow', 'white-space', 'word-break', 'overflow-wrap', 'text-wrap', '-webkit-line-clamp',
    '-webkit-box-orient', '-webkit-text-fill-color', 'list-style-type', 'border-collapse', 'border-spacing',
    'table-layout', 'fill', 'stroke', 'stroke-width', 'stroke-linecap', 'stroke-linejoin', 'stroke-dasharray',
  ];
  const INHERITED = new Set([
    'visibility', 'color', 'font-family', 'font-size', 'font-weight', 'font-style', 'font-stretch',
    'font-variant-numeric', 'font-feature-settings', 'font-variation-settings', 'font-kerning',
    'font-optical-sizing', 'text-rendering', '-webkit-font-smoothing', 'word-spacing', 'line-height',
    'letter-spacing', 'text-align', 'text-transform', 'text-indent', 'text-shadow', 'white-space',
    'word-break', 'overflow-wrap', 'text-wrap', '-webkit-text-fill-color', 'list-style-type',
    'border-collapse', 'border-spacing', 'fill', 'stroke', 'stroke-width', 'stroke-linecap',
    'stroke-linejoin', 'stroke-dasharray',
  ]);
  const PAINT = new Set(['fill', 'stroke', 'stroke-width', 'stroke-linecap', 'stroke-linejoin', 'stroke-dasharray']);
  const INSETS = ['top', 'right', 'bottom', 'left'];
  const SIZES = ['width', 'height'];
  const MEASURED = new Set([...SIZES, ...INSETS]);
  const FORM_TAGS = new Set(['button', 'input', 'select', 'textarea']);
  const SKIP_TAGS = new Set(['script', 'style', 'link', 'meta', 'noscript', 'template', 'head', 'title', 'base']);
  const VOID_TAGS = new Set(['img', 'input', 'br', 'hr', 'wbr', 'col', 'source', 'track', 'area']);
  const SIZED_TAGS = new Set(['img', 'svg', 'input', 'textarea', 'select', 'canvas', 'video', 'iframe', 'object', 'embed']);
  const BOX_TAGS = new Set(['canvas', 'video', 'iframe', 'object', 'embed']);
  const KEEP_ATTRS = ['aria-label', 'aria-hidden', 'role', 'alt', 'title', 'type', 'placeholder', 'data-testid', 'colspan', 'rowspan'];
  const SVG_SKIP_ATTRS = new Set(['class', 'style', 'id']);
  // These SVG parts can hold a web page or change a link while the picture plays. A copy is a still picture.
  const SVG_SKIP_TAGS = new Set(['foreignobject', 'animate', 'animatemotion', 'animatetransform', 'set', 'discard']);
  const SVG_NS = 'http://www.w3.org/2000/svg';
  const CORNERS = ['top-left', 'top-right', 'bottom-right', 'bottom-left'];
  const MAX_ROUNDS = 80;
  // Rows past the screen are left out, so a table told to keep its full height would stretch the rows that stay.
  const ROW_HOLDERS = new Set(['table', 'tbody', 'thead', 'tfoot']);
  const SIZE_SLACK = 0.5;
  const PLACE_SLACK = 2;
  const viewport = { width: window.innerWidth, height: window.innerHeight };
  const assets = [];
  const placeholders = [];
  const pictureRules = [];
  const notes = new Set();
  const nodes = [];

  const still = document.createElement('style');
  still.textContent = '*,*::before,*::after{transition:none!important;animation:none!important;caret-color:transparent!important}';
  document.head.appendChild(still);

  function blankFrame(width, height) {
    const frame = document.createElement('iframe');
    frame.setAttribute(
      'style',
      `position:fixed;left:0;top:0;width:${width}px;height:${height}px;border:0;visibility:hidden;z-index:-1;pointer-events:none`,
    );
    document.documentElement.appendChild(frame);
    return frame;
  }
  function fillFrame(frame, head, body) {
    const doc = frame.contentDocument;
    doc.open();
    doc.write(`<!doctype html><html><head>${head}</head><body style="margin:0">${body}</body></html>`);
    doc.close();
    return doc;
  }

  const sandbox = blankFrame(100, 100);
  const blank = fillFrame(sandbox, '', '');
  const defaultsByTag = new Map();
  function defaultsFor(tag) {
    if (!defaultsByTag.has(tag)) {
      const probe = blank.createElement(tag);
      blank.body.appendChild(probe);
      const style = blank.defaultView.getComputedStyle(probe);
      const names = PROPS.concat(INSETS.map((side) => `border-${side}-style`));
      defaultsByTag.set(tag, Object.fromEntries(names.map((prop) => [prop, style.getPropertyValue(prop)])));
      probe.remove();
    }
    return defaultsByTag.get(tag);
  }
  const base = defaultsFor('div');

  const text = (value) => value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/\{\{/g, '{\u200b{');
  const attr = (value) => text(String(value)).replace(/"/g, '&quot;');

  function asset(url) {
    if (!url || url.startsWith('blob:')) return '';
    const absolute = url.startsWith('data:') ? url : new URL(url, document.baseURI).href;
    let index = assets.indexOf(absolute);
    if (index < 0) index = assets.push(absolute) - 1;
    return `@@ASSET${index}@@`;
  }
  // A link in CSS can hold an escaped quote (\"), so its end is found with its escapes, never at the first quote.
  const cssUrls = /url\(\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)'|([^"'()\s]*))\s*\)/gs;
  const unescapeCss = (value) =>
    value.replace(/\\([0-9a-fA-F]{1,6}) ?|\\(.)/gs, (_, hex, char) => (hex ? String.fromCodePoint(Math.min(parseInt(hex, 16), 0x10ffff) || 0xfffd) : char));
  const eachUrl = (value, change) => value.replace(cssUrls, (_, double, single, bare) => `url("${change(unescapeCss(double ?? single ?? bare))}")`);
  const withAssets = (value) => eachUrl(value, asset);

  function shorthand(out, name, parts) {
    const values = parts.map((part) => out.get(part));
    if (values.some((value) => value === undefined)) return;
    parts.forEach((part) => out.delete(part));
    const [a, b, c, d] = values;
    out.set(name, a === b && b === c && c === d ? a : b === d ? (a === c ? `${a} ${b}` : `${a} ${b} ${c}`) : values.join(' '));
  }

  function borders(out, style, defaults) {
    const drawn = INSETS.map((side) => {
      const width = style.getPropertyValue(`border-${side}-width`);
      const line = style.getPropertyValue(`border-${side}-style`);
      return line === 'none' || line === 'hidden' || width === '0px'
        ? null
        : `${width} ${line} ${style.getPropertyValue(`border-${side}-color`)}`;
    });
    if (drawn.every((border) => border === drawn[0])) {
      if (drawn[0]) out.set('border', drawn[0]);
      else if (INSETS.some((side) => defaults[`border-${side}-style`] !== 'none')) out.set('border', 'none');
      return;
    }
    INSETS.forEach((side, index) => {
      if (drawn[index]) out.set(`border-${side}`, drawn[index]);
      else if (defaults[`border-${side}-style`] !== 'none') out.set(`border-${side}`, 'none');
    });
  }

  function styleOf(style, tag, parentStyle, drop) {
    const defaults = defaultsFor(tag);
    const out = new Map();
    for (const prop of PROPS) {
      if (drop.has(prop)) continue;
      if (PAINT.has(prop) && tag !== 'svg') continue;
      const value = style.getPropertyValue(prop);
      if (value === '') continue;
      const ownDefault = defaults[prop] !== base[prop] || FORM_TAGS.has(tag);
      if (PAINT.has(prop) || MEASURED.has(prop)) {
        // a measured size is never a default, and an icon carries its own paint
      } else if (INHERITED.has(prop) && parentStyle && !ownDefault) {
        if (value === parentStyle.getPropertyValue(prop)) continue;
      } else if (value === defaults[prop]) {
        continue;
      }
      out.set(prop, value.includes('url(') ? withAssets(value) : value);
    }
    if (style.transform === 'none') out.delete('transform-origin');
    if (style.textDecorationLine === 'none') out.delete('text-decoration-color');
    if (out.get('-webkit-text-fill-color') === style.color) out.delete('-webkit-text-fill-color');
    if (tag === 'a') {
      // a link is blue and underlined unless the page says otherwise
      out.set('color', style.color);
      out.set('text-decoration-line', style.textDecorationLine);
    }
    if (out.get('min-width') === 'auto') out.delete('min-width');
    if (out.get('min-height') === 'auto') out.delete('min-height');
    borders(out, style, defaults);
    shorthand(out, 'margin', INSETS.map((side) => `margin-${side}`));
    shorthand(out, 'padding', INSETS.map((side) => `padding-${side}`));
    shorthand(out, 'border-radius', CORNERS.map((corner) => `border-${corner}-radius`));
    shorthand(out, 'gap', ['row-gap', 'column-gap']);
    shorthand(out, 'overflow', ['overflow-x', 'overflow-y']);
    return out;
  }

  function dropFor(style, tag) {
    const drop = new Set();
    if (style.position === 'static') [...INSETS, 'z-index'].forEach((prop) => drop.add(prop));
    if (style.position === 'relative' || style.position === 'sticky') {
      for (const side of INSETS) if (style.getPropertyValue(side) === 'auto') drop.add(side);
    }
    if (!SIZED_TAGS.has(tag)) SIZES.forEach((prop) => drop.add(prop));
    return drop;
  }

  function add(node) {
    node.key = nodes.push(node) - 1;
    return node;
  }

  function pseudo(el, which, parentStyle) {
    const style = getComputedStyle(el, which);
    const content = style.content;
    if (!content || content === 'none' || content === 'normal' || style.display === 'none') return '';
    const words = /^"(.*)"$/s.exec(content);
    const drop = dropFor(style, 'img');
    if (style.display === 'inline') SIZES.forEach((prop) => drop.add(prop));
    return add({
      name: 'span',
      attrs: ` data-pseudo="${which.slice(2)}" aria-hidden="true"`,
      css: styleOf(style, 'span', parentStyle, drop),
      kids: [words ? text(words[1]) : ''],
    });
  }

  function svgChild(node, parentStyle) {
    if (node.nodeType === Node.TEXT_NODE) return text(node.nodeValue);
    if (node.nodeType !== Node.ELEMENT_NODE) return '';
    const tag = node.tagName;
    const lower = tag.toLowerCase();
    if (node.namespaceURI !== SVG_NS || SKIP_TAGS.has(lower) || SVG_SKIP_TAGS.has(lower)) return '';
    const style = getComputedStyle(node);
    if (style.display === 'none') return '';
    const paint = [...PAINT, 'opacity']
      .filter((prop) => style.getPropertyValue(prop) !== parentStyle.getPropertyValue(prop))
      .filter((prop) => !(prop === 'opacity' && style.opacity === '1'))
      .map((prop) => `${prop}: ${style.getPropertyValue(prop)}`)
      .join('; ');
    const inner = [...node.childNodes].map((child) => svgChild(child, style)).join('');
    return `<${tag}${svgAttrs(node)}${paint ? ` style="${attr(paint)}"` : ''}>${inner}</${tag}>`;
  }
  // A link may run code (javascript:) or load another file, so only a link inside the same picture (#name) stays.
  const isLink = (name) => name === 'href' || name === 'xlink:href';
  const keepSvgAttr = (item) =>
    !SVG_SKIP_ATTRS.has(item.name) && !item.name.startsWith('on') && !item.name.startsWith('data-') &&
    (!isLink(item.name) || item.value.startsWith('#'));
  const svgAttrs = (node) =>
    [...node.attributes]
      .filter(keepSvgAttr)
      .map((item) => ` ${item.name}="${attr(item.value)}"`)
      .join('');

  function walk(node, parentStyle) {
    if (node.nodeType === Node.TEXT_NODE) {
      const keep = parentStyle && parentStyle.whiteSpace.startsWith('pre');
      return text(keep ? node.nodeValue : node.nodeValue.replace(/\s+/g, ' '));
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return '';
    const el = node;
    const tag = el.tagName.toLowerCase();
    if (SKIP_TAGS.has(tag) || el.tagName === 'IFRAME' && el.style.visibility === 'hidden' && el.style.zIndex === '-1') return '';
    const style = getComputedStyle(el);
    if (style.display === 'none') return '';
    const rect = el.getBoundingClientRect();
    const placed = style.position === 'absolute' || style.position === 'fixed';
    const off = rect.right <= 0 || rect.bottom <= 0 || rect.left >= viewport.width || rect.top >= viewport.height;
    if (placed && off) return '';
    const past = rect.top >= viewport.height || rect.left >= viewport.width;
    if (past && rect.width + rect.height > 0) return '';

    const kept = KEEP_ATTRS.filter((name) => el.hasAttribute(name)).map((name) => ` ${name}="${attr(el.getAttribute(name))}"`).join('');
    const made = { rect, fluid: style.display !== 'inline' && !SIZED_TAGS.has(tag), css: styleOf(style, tag, parentStyle, dropFor(style, tag)) };

    if (tag === 'svg') {
      const inner = [...el.childNodes].map((child) => svgChild(child, style)).join('');
      return add({ ...made, name: 'svg', attrs: svgAttrs(el), kids: [inner] });
    }
    if (tag === 'img') {
      return add({ ...made, name: 'img', attrs: ` src="${asset(el.currentSrc || el.src)}"${kept}`, kids: null });
    }
    if (BOX_TAGS.has(tag)) {
      if (tag === 'canvas') {
        try {
          return add({ ...made, name: 'img', attrs: ` src="${asset(el.toDataURL('image/png'))}" alt=""`, kids: null });
        } catch {
          notes.add('A <canvas> could not be read. It is an empty box in the copy.');
        }
      } else {
        notes.add(`A <${tag}> is an empty box in the copy.`);
      }
      return add({ ...made, name: 'div', attrs: ` data-was="${tag}"`, kids: [] });
    }
    if (FORM_TAGS.has(tag) && tag !== 'button') {
      let extra = kept;
      if (el.disabled) extra += ' disabled';
      if (el.readOnly) extra += ' readonly';
      if (el.placeholder && !el.value) {
        extra += ` data-ph="${placeholders.push(getComputedStyle(el, '::placeholder').color) - 1}"`;
      }
      const hidden = el.type === 'password' || !['', 'none'].includes(style.getPropertyValue('-webkit-text-security'));
      const value = hidden && el.value ? '••••••' : el.value;
      if (tag === 'input') {
        if (el.checked) extra += ' checked';
        return add({ ...made, name: 'input', attrs: ` value="${attr(value)}"${extra}`, kids: null });
      }
      if (tag === 'textarea') return add({ ...made, name: 'textarea', attrs: extra, kids: [text(value)] });
      const options = [...el.options].map((option) => `<option${option.selected ? ' selected' : ''}>${text(option.text)}</option>`);
      return add({ ...made, name: 'select', attrs: extra, kids: [options.join('')] });
    }

    const name = tag === 'body' || tag === 'html' ? 'div' : tag;
    const attrs = `${tag === 'a' ? ' href="#"' : ''}${kept}`;
    if (VOID_TAGS.has(tag)) return add({ ...made, name, attrs, kids: null });
    const kids = [pseudo(el, '::before', style), ...[...el.childNodes].map((child) => walk(child, style)), pseudo(el, '::after', style)];
    return add({ ...made, name, attrs, kids: kids.filter((kid) => kid !== '') });
  }

  function render(node, keyed) {
    if (typeof node === 'string') return node;
    const styles = [...node.css].map(([prop, value]) => `${prop}: ${value}`);
    // The canvas loads a picture only from a rule in the page head, never from a style on the part itself.
    const linked = keyed ? [] : styles.filter((line) => line.includes('url('));
    const css = styles.filter((line) => !linked.includes(line)).join('; ');
    let key = keyed ? ` data-k="${node.key}"` : '';
    if (linked.length) key = ` data-bg="${pictureRules.push(linked.join(';')) - 1}"`;
    const open = `<${node.name}${key}${node.attrs} style="${attr(css)}"\n>`;
    if (node.kids === null) return open;
    return `${open}${node.kids.map((kid) => render(kid, keyed)).join('')}</${node.name}>`;
  }

  const body = document.body;
  const bodyStyle = getComputedStyle(body);
  const rootStyle = getComputedStyle(document.documentElement);
  const clear = (color) => color === 'rgba(0, 0, 0, 0)' || color === 'transparent';
  const page = clear(bodyStyle.backgroundColor) ? rootStyle.backgroundColor : bodyStyle.backgroundColor;
  const rootCss = new Map([
    ['position', 'relative'],
    ['width', `${viewport.width}px`],
    ['height', `${viewport.height}px`],
    ['overflow', 'hidden'],
    ['box-sizing', 'border-box'],
    ['background-color', clear(page) ? 'rgb(255, 255, 255)' : page],
    ...[...INHERITED].filter((prop) => !PAINT.has(prop)).map((prop) => [prop, bodyStyle.getPropertyValue(prop)]),
  ]);
  // A fill colour equal to the text colour means "follow the text colour"; written out, it would paint every text below.
  if (rootCss.get('-webkit-text-fill-color') === bodyStyle.color) rootCss.delete('-webkit-text-fill-color');
  const root = {
    name: 'div',
    attrs: ' data-screen-body',
    css: rootCss,
    kids: [...body.childNodes].map((child) => walk(child, bodyStyle)).filter((kid) => kid !== ''),
  };

  const fontLinks = [...document.querySelectorAll('link[rel="stylesheet"]')]
    .map((link) => link.href)
    .filter((href) => href.startsWith('https://fonts.googleapis.com/'));
  const used = new Set();
  for (const face of document.fonts) if (face.status === 'loaded') used.add(face.family.replace(/["']/g, ''));
  const liveFaces = [];
  const fontFaces = [];
  const collect = (rules) => {
    for (const rule of rules) {
      if (rule.cssRules && !(rule instanceof CSSFontFaceRule)) collect(rule.cssRules);
      if (!(rule instanceof CSSFontFaceRule)) continue;
      if (!used.has(rule.style.getPropertyValue('font-family').replace(/["']/g, ''))) continue;
      const sheet = (rule.parentStyleSheet && rule.parentStyleSheet.href) || document.baseURI;
      liveFaces.push(eachUrl(rule.cssText, (url) => new URL(url, sheet).href));
      fontFaces.push(eachUrl(rule.cssText, (url) => asset(new URL(url, sheet).href)));
    }
  };
  for (const sheet of document.styleSheets) {
    try {
      collect(sheet.cssRules);
    } catch {
      // a style sheet from another site cannot be read
    }
  }

  // Lay the copy out in an empty page of the same size and fix what came out different.
  const stage = blankFrame(viewport.width, viewport.height);
  const links = fontLinks.map((href) => `<link rel="stylesheet" href="${attr(href)}">`).join('');
  const copy = fillFrame(stage, `${links}<style>${liveFaces.join('\n')}</style>`, render(root, true));
  await Promise.all([...copy.fonts].map((face) => face.load().catch(() => {})));
  await copy.fonts.ready;
  await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  const twins = new Map();
  for (const el of copy.querySelectorAll('[data-k]')) twins.set(Number(el.dataset.k), el);
  const real = nodes.filter((node) => node.rect && twins.has(node.key));
  const parentOf = new Map();
  for (const node of real) {
    const up = twins.get(node.key).parentElement.closest('[data-k]');
    parentOf.set(node.key, up ? Number(up.dataset.k) : -1);
  }
  let pinned = 0;
  for (let round = 0; round < MAX_ROUNDS; round += 1) {
    const now = new Map(real.map((node) => [node.key, twins.get(node.key).getBoundingClientRect()]));
    const touched = new Set();
    for (const node of real) {
      const up = parentOf.get(node.key);
      if (touched.has(up)) {
        touched.add(node.key);
        continue;
      }
      if (!node.fluid) continue;
      const size = now.get(node.key);
      const off = SIZES.filter((name) => Math.abs(size[name] - node.rect[name]) > SIZE_SLACK && !node.css.has(name))
        .filter((name) => !(name === 'height' && ROW_HOLDERS.has(node.name)));
      if (off.length === 0) continue;
      for (const prop of off) {
        const value = `${Math.round(node.rect[prop] * 100) / 100}px`;
        node.css.set(prop, value);
        twins.get(node.key).style.setProperty(prop, value);
      }
      node.css.set('box-sizing', 'border-box');
      twins.get(node.key).style.setProperty('box-sizing', 'border-box');
      touched.add(node.key);
      pinned += 1;
    }
    if (touched.size === 0) break;
  }
  const moved = real.filter((node) => {
    const now = twins.get(node.key).getBoundingClientRect();
    return Math.abs(now.x - node.rect.x) > PLACE_SLACK || Math.abs(now.y - node.rect.y) > PLACE_SLACK;
  }).length;
  if (moved) notes.add(`${moved} of ${real.length} parts sit more than ${PLACE_SLACK}px from their place on the real page.`);

  stage.remove();
  sandbox.remove();
  still.remove();
  return {
    html: render(root, false),
    viewport,
    assets,
    placeholders,
    pictureRules,
    fontLinks,
    fontFaces,
    elements: nodes.length,
    pinned,
    notes: [...notes],
    title: document.title,
  };
}

function extensionOf(url, type) {
  const byType = {
    'image/png': '.png', 'image/jpeg': '.jpg', 'image/gif': '.gif', 'image/webp': '.webp',
    'image/svg+xml': '.svg', 'image/avif': '.avif', 'font/woff2': '.woff2', 'font/woff': '.woff',
    'font/ttf': '.ttf', 'font/otf': '.otf', 'application/font-woff2': '.woff2',
  };
  const clean = (type || '').split(';')[0].trim();
  if (byType[clean]) return byType[clean];
  if (url.startsWith('data:')) return '.bin';
  const found = /\.(png|jpe?g|gif|webp|svg|avif|woff2?|ttf|otf)(?:$|[?#])/i.exec(new URL(url).pathname);
  return found ? `.${found[1].toLowerCase()}` : '.bin';
}

const SAVED_TYPES = /^\s*(image\/|font\/|application\/(x-)?font-|application\/vnd\.ms-fontobject)/i;

async function saveAssets(context, urls, folder) {
  const names = [];
  for (const url of urls) {
    let bytes;
    let type;
    try {
      if (url.startsWith('data:')) {
        const match = /^data:([^;,]*)(;base64)?,(.*)$/s.exec(url);
        type = match[1];
        bytes = match[2] ? Buffer.from(match[3], 'base64') : Buffer.from(decodeURIComponent(match[3]));
      } else {
        const response = await context.request.get(url);
        if (!response.ok()) throw new Error(`status ${response.status()}`);
        type = response.headers()['content-type'] || '';
        // The request carries the login, so a link to a private address would save private data. Keep pictures and fonts only.
        if (!SAVED_TYPES.test(type)) throw new Error(`not a picture or font: ${type || 'no type'}`);
        bytes = await response.body();
      }
    } catch (error) {
      names.push({ url, error: error.message });
      continue;
    }
    const name = `${createHash('sha1').update(bytes).digest('hex').slice(0, 12)}${extensionOf(url, type)}`;
    fs.mkdirSync(folder, { recursive: true });
    fs.writeFileSync(path.join(folder, name), bytes);
    names.push({ url, name });
  }
  return names;
}

// Where a column (such as a side menu) or a bar (such as a header) of the page ends.
function pageEdges() {
  const TALL = 0.6;
  const edges = { x: new Set(), y: new Set() };
  for (const el of document.body.querySelectorAll('*')) {
    const box = el.getBoundingClientRect();
    if (box.height >= window.innerHeight * TALL && box.right < window.innerWidth) edges.x.add(Math.round(box.right));
    if (box.width >= window.innerWidth * TALL && box.bottom < window.innerHeight) edges.y.add(Math.round(box.bottom));
  }
  return { x: [...edges.x], y: [...edges.y] };
}

function placeWindow(viewport, focus, edges) {
  const { width, height, margin } = DRAWING;
  // The page always covers the whole drawing. A page smaller than the drawing would leave an empty band beside it.
  const cover = Math.max(width / viewport.width, height / viewport.height);
  if (!focus) return { scale: cover, x: 0, y: 0 };
  const fit = Math.min(1, (width - 2 * margin) / focus.width, (height - 2 * margin) / focus.height);
  const axes = [
    { size: width, page: viewport.width, start: focus.x, length: focus.width, ends: edges.x },
    { size: height, page: viewport.height, start: focus.y, length: focus.height, ends: edges.y },
  ];
  const place = (scale) => axes.map(({ size, page, start, length, ends }) => {
    const shift = Math.min(0, Math.max(size - page * scale, size / 2 - (start + length / 2) * scale));
    // A window that starts just before a column or a bar ends shows a thin strip of it. Start at its end.
    const from = -shift / scale;
    const end = ends.filter((edge) => edge > from && edge - from <= STRIP / scale && edge <= start).sort((a, b) => a - b)[0];
    if (end === undefined) return { shift };
    if (page - end >= size / scale) return { shift: -end * scale };
    return { shift, wanted: size / (page - end) };
  });
  let scale = Math.max(cover, fit);
  // A little more zoom can be enough to leave the strip out.
  const wanted = Math.max(0, ...place(scale).map((axis) => axis.wanted || 0));
  if (wanted > scale && wanted <= scale * MAX_EXTRA_ZOOM) scale = wanted;
  const [x, y] = place(scale).map((axis) => axis.shift);
  return { scale, x, y };
}

function elementEnd(html, start) {
  const tags = /<(\/?)div\b/g;
  tags.lastIndex = start;
  let depth = 0;
  for (let match = tags.exec(html); match; match = tags.exec(html)) {
    depth += match[1] ? -1 : 1;
    if (depth === 0) return html.indexOf('>', match.index) + 1;
  }
  throw new Error('The frame template has a <div> that is never closed.');
}

function slotRange(html, slot) {
  const mark = html.indexOf(`data-cf="${slot}"`);
  if (mark < 0) throw new Error(`The frame template has no ${slot} slot.`);
  const start = html.lastIndexOf('<', mark);
  const innerStart = html.indexOf('>', mark) + 1;
  const end = elementEnd(html, start);
  return { start, innerStart, innerEnd: html.lastIndexOf('</', end - 1), end };
}

// The canvas reads {{ as the start of a value, so page words break it with a zero-width space, like text() does.
const escapeHtml = (value) =>
  String(value).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/\{\{/g, '{\u200b{');
const round = (value) => Math.round(value * 1000) / 1000;

function setSlotText(html, slot, value) {
  const range = slotRange(html, slot);
  return html.slice(0, range.innerStart) + escapeHtml(value) + html.slice(range.innerEnd);
}

function tileHtml(sample, tile) {
  const picture = slotRange(sample, 'tile-picture');
  let html =
    sample.slice(0, picture.innerStart) +
    `<img src="assets/${tile.name}" alt="" style="max-width: ${TILE.width}px; max-height: ${TILE.height}px; border-radius: 8px">` +
    sample.slice(picture.innerEnd);
  html = setSlotText(html, 'tile-title', tile.title);
  return setSlotText(html, 'tile-line', tile.line);
}

function buildFrame({ template, screen, placed, words, tiles, url }) {
  let html = template;
  const firstTile = slotRange(html, 'tile');
  const sample = html.slice(firstTile.start, firstTile.end);
  const column = html.lastIndexOf('<div', firstTile.start - 1);
  const columnEnd = elementEnd(html, column);
  const columnOpen = html.slice(column, html.indexOf('>', column) + 1);
  const cards = tiles.map((tile) => tileHtml(sample, tile)).join('\n');
  html = `${html.slice(0, column)}${columnOpen}\n${cards}\n</div>${html.slice(columnEnd)}`;

  const drawing = slotRange(html, 'drawing');
  const copy =
    `\n<div data-cf-screen="${escapeHtml(url)}" style="position: absolute; left: 0; top: 0; ` +
    `width: ${screen.viewport.width}px; height: ${screen.viewport.height}px; transform-origin: 0 0; ` +
    `transform: translate(${round(placed.x)}px, ${round(placed.y)}px) scale(${round(placed.scale)})"\n>${screen.html}</div>\n`;
  html = html.slice(0, drawing.innerStart) + copy + html.slice(drawing.innerEnd);

  html = html.replace(/data-cf-kind="[^"]*"/, `data-cf-kind="${words.kind}"`);
  html = html.replace(/<title>.*?<\/title>/s, () => `<title>${escapeHtml(words.title)}</title>`);
  html = setSlotText(html, 'chip', words.chip);
  html = setSlotText(html, 'title', words.title);
  html = setSlotText(html, 'subtitle', words.subtitle);

  const links = screen.fontLinks.map((href) => `<link rel="stylesheet" href="${escapeHtml(href)}">`).join('\n');
  const faces = screen.fontFaces.join('\n');
  const holders = screen.placeholders.map((color, index) => `[data-ph="${index}"]::placeholder{color:${color};opacity:1}`).join('\n');
  html = html.replace('<style>', () => `${links}${links ? '\n' : ''}<style>`);
  const pictures = screen.pictureRules.map((rule, index) => `[data-bg="${index}"]{${rule}}`).join('\n');
  // Page text never ends the <style>: a "<" is written as its CSS escape, which means the same inside a CSS string.
  const css = [faces, holders, pictures].filter(Boolean).map((part) => `${part.replace(/</g, '\\3C ')}\n`).join('');
  // A function, not a string: page text may hold $& or $', which a replacement string reads as codes.
  return html.replace('</style>', () => `${css}</style>`);
}

function firstWords(value, count) {
  return value.split(/\s+/).filter(Boolean).slice(0, count).join(' ');
}

async function copy(args) {
  const url = args._[1];
  if (!url || !args.out) throw new UseError('Use: screen_copy.mjs copy <url> --out <frame.dc.html>');
  if (args.actions.filter((action) => action.name === 'tile').length > MAX_TILES) throw new UseError(`A frame holds ${MAX_TILES} tiles at most.`);
  const out = path.resolve(args.out);
  const folder = path.dirname(out);
  const assetFolder = path.join(folder, 'assets');
  const stem = path.basename(out).replace(/\.dc\.html$|\.html$/, '');
  const size = parseSize(args.size || '1440x1080');
  if (args.login && !fs.existsSync(args.login)) throw new UseError(`The login file ${args.login} does not exist.`);
  const chromium = loadPlaywright(args.project || process.cwd());
  const { browser, context, page } = await openPage(chromium, { url, size, login: args.login });
  try {
    checkLogin(url, page.url());
    await keepLogin(context, args.login);
    fs.mkdirSync(assetFolder, { recursive: true });
    const tiles = [];
    for (const action of args.actions) {
      if (action.name === 'do') {
        await runStep(page, action.value);
        await settle(page);
        continue;
      }
      const [selector, title, line] = action.value.split('|');
      if (!selector || !title || !line) throw new UseError(`--tile needs <selector>|<title>|<line>, found "${action.value}".`);
      const part = page.locator(selector).first();
      if ((await part.count()) === 0) throw new UseError(`--tile "${selector}" matches nothing on the page.`);
      const name = `${stem}-tile-${tiles.length + 1}.png`;
      await part.scrollIntoViewIfNeeded();
      const box = await part.boundingBox();
      // A wide part made to fit the tile cannot be read, so the picture keeps only its start.
      const clip = { x: box.x, y: box.y, width: Math.min(box.width, TILE.width * TILE_ZOOM), height: Math.min(box.height, TILE.height * TILE_ZOOM) };
      await page.screenshot({ path: path.join(assetFolder, name), clip });
      tiles.push({ name, title, line });
    }
    let focus = null;
    if (args.focus) {
      const part = page.locator(args.focus).first();
      if ((await part.count()) === 0) throw new UseError(`--focus "${args.focus}" matches nothing on the page.`);
      await part.scrollIntoViewIfNeeded();
      focus = await part.boundingBox();
    }
    const real = path.join(folder, `${stem}.real.png`);
    await page.screenshot({ path: real });
    const edges = await page.evaluate(pageEdges);
    const screen = await page.evaluate(serializeScreen);
    const saved = await saveAssets(context, screen.assets, assetFolder);
    const failed = saved.filter((item) => item.error);
    const fill = (value) => value.replace(/@@ASSET(\d+)@@/g, (_, index) => (saved[index].name ? `assets/${saved[index].name}` : ''));
    screen.html = fill(screen.html);
    screen.fontFaces = screen.fontFaces.map(fill);
    screen.pictureRules = screen.pictureRules.map(fill);
    const placed = placeWindow(screen.viewport, focus, edges);
    const words = {
      kind: args.kind || 'today',
      chip: args.chip || 'Today',
      title: args.title || firstWords(screen.title, 8) || 'The screen today',
      subtitle: args.subtitle || 'Write the main point here.',
    };
    const frame = buildFrame({ template: fs.readFileSync(TEMPLATE, 'utf8'), screen, placed, words, tiles, url });
    fs.writeFileSync(out, frame);
    const report = {
      frame: out,
      real_picture: real,
      page: page.url(),
      size: screen.viewport,
      window: { scale: round(placed.scale), x: round(placed.x), y: round(placed.y), focus },
      elements: screen.elements,
      sizes_fixed: screen.pinned,
      bytes: Buffer.byteLength(frame),
      assets: saved.filter((item) => item.name).map((item) => `assets/${item.name}`).concat(tiles.map((tile) => `assets/${tile.name}`)),
      notes: screen.notes.concat(failed.map((item) => `Could not save ${item.url.slice(0, 120)} (${item.error}).`)),
    };
    console.log(JSON.stringify(report, null, 2));
  } finally {
    await browser.close();
  }
}

// A login may hand out a new key on every visit. Keep the newest one, or the next run is logged out.
async function keepLogin(context, login) {
  if (login) await context.storageState({ path: login });
}

async function shot(args) {
  const file = args._[1];
  if (!file || !args.out) throw new UseError('Use: screen_copy.mjs shot <frame.dc.html> --out <picture.png>');
  if (!fs.existsSync(file)) throw new UseError(`The frame file ${file} does not exist.`);
  const chromium = loadPlaywright(args.project || process.cwd());
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 760 }, deviceScaleFactor: 1 });
    await page.goto(pathToFileURL(path.resolve(file)).href, { waitUntil: 'load' });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(SETTLE_MS);
    const selector = args.select || '[data-cf="drawing"]';
    const part = page.locator(selector).first();
    if ((await part.count()) === 0) throw new UseError(`--select "${selector}" matches nothing in the frame.`);
    fs.mkdirSync(path.dirname(path.resolve(args.out)), { recursive: true });
    await part.screenshot({ path: path.resolve(args.out) });
    console.log(JSON.stringify({ picture: path.resolve(args.out) }));
  } finally {
    await browser.close();
  }
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args._[0] === 'copy') return copy(args);
  if (args._[0] === 'shot') return shot(args);
  throw new UseError('Use: screen_copy.mjs copy <url> --out <frame.dc.html>, or screen_copy.mjs shot <frame.dc.html> --out <picture.png>');
}

main().catch((error) => {
  console.error(error.message);
  process.exit(error instanceof LoginError ? 3 : error instanceof UseError ? 2 : 1);
});
