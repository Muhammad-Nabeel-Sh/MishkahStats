// Takes the website's hero snapshots (website/hero/) from the running app.
//
// 1. Start the engine on an empty data folder and the frontend dev server
//    (Svelte's class hashes are only stable there), open the app 1280 × 800.
// 2. Start the receiver:  python scripts/capture_hero_receiver.py
// 3. In the page's console:
//      const { save, saveCss } = await import("http://127.0.0.1:4177/capture_hero.js")
//    Put each page in the state to show, then  await save("data").  The names are
//    the page ids in website/app.js. After the last page:  await saveCss()
//    without reloading in between.

const RECEIVER = "http://127.0.0.1:4177";
const post = (name, body) => fetch(`${RECEIVER}/${name}`, { method: "POST", body }).then((r) => r.text());

const usedHashes = new Set();

// Styles of the spreadsheet and of maps (150 KB), which no hero page shows.
const unused = (style, css) => /preset-sheets|SpreadsheetView/.test(style.dataset.viteDevId ?? "") || css.startsWith(".maplibregl-");

function copy(node) {
  if (node.nodeType === Node.TEXT_NODE) return document.createTextNode(node.data);
  if (node.nodeType !== Node.ELEMENT_NODE || node.matches("script, link")) return null;
  const el = node.cloneNode(false);
  for (const c of el.classList) if (/^s-/.test(c)) usedHashes.add(c);
  if (node instanceof HTMLInputElement) {
    if (node.type === "checkbox" || node.type === "radio") el.toggleAttribute("checked", node.checked);
    else if (node.type !== "file") el.setAttribute("value", node.value);
  }
  if (node instanceof HTMLOptionElement) el.toggleAttribute("selected", node.selected);
  if (node instanceof HTMLCanvasElement) {
    const img = document.createElement("img");
    img.src = node.toDataURL();
    img.style.cssText = `${node.style.cssText};width:${node.clientWidth}px;height:${node.clientHeight}px`;
    img.className = node.className;
    return img;
  }
  if (node.scrollTop > 1 || node.scrollLeft > 1) el.dataset.scroll = `${node.scrollTop},${node.scrollLeft}`;
  if (node.shadowRoot) {
    const t = document.createElement("template");
    t.setAttribute("shadowrootmode", "open");
    const css = node.shadowRoot.adoptedStyleSheets.map(rulesText).join("\n");
    if (css) {
      const style = document.createElement("style");
      style.textContent = css;
      t.content.append(style);
    }
    appendCopies(t.content, node.shadowRoot);
    el.append(t);
  }
  if (node instanceof HTMLTextAreaElement) el.textContent = node.value;
  else appendCopies(el, node);
  return el;
}

function appendCopies(target, source) {
  for (const child of source.childNodes) {
    const c = copy(child);
    if (c) target.append(c);
  }
}

const rulesText = (sheet) => [...sheet.cssRules].map((r) => r.cssText).join("\n");

/** Save the page as it looks now. */
export function save(name) {
  return post(`${name}.html`, copy(document.getElementById("app")).outerHTML);
}

/** The app's CSS for the saved pages, for use inside the hero's shadow root. */
export function saveCss() {
  const parts = [];
  for (const style of document.head.querySelectorAll("style")) {
    // Written by Vite as text; CodeMirror and Plotly insert rules at run time.
    let css = style.textContent.trim() || (style.sheet ? rulesText(style.sheet) : "");
    if (unused(style, css)) continue;
    // The data grid ships a dozen themes; the app uses one.
    if (css.startsWith("@include perspective-viewer")) {
      css = [...style.sheet.cssRules]
        .filter((r) => !/\[theme=/.test(r.selectorText ?? "") || r.selectorText.includes("Pro Dark"))
        .map((r) => r.cssText).join("\n");
    }
    const scope = css.match(/\.(s-[\w-]{8,})/)?.[1];
    if (scope && !usedHashes.has(scope)) continue;
    css = css
      .replace(/\/\*[\s\S]*?\*\//g, "")
      .replace(/@font-face\s*\{[^}]*\}/g, "")
      .replace(/(^|[\s,}])(?::root|html)(?=[\s,{[.:])/g, "$1.sd-root")
      .replace(/(^|[\s,}])body(?=[\s,{[.:])/g, "$1.sd-body");
    if (css.trim()) parts.push(css.trim());
  }
  for (const sheet of document.adoptedStyleSheets) parts.push(rulesText(sheet));
  return post("app.css", parts.join("\n"));
}
