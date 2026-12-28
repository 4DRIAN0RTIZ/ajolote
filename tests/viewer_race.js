// Drives website/assets/js/docs.js with a minimal DOM: page "install" is slow and
// fails after the reader has already moved on to "intro".
"use strict";
const fs = require("fs");

const node = () => ({
  children: [], listeners: {}, style: {}, classList: { add() {}, remove() {}, toggle() {} },
  replaceChildren(...c) { this.children = c; this.innerHTML = ""; },
  append(...c) { this.children.push(...c); },
  addEventListener(type, fn) { this.listeners[type] = fn; },
  setAttribute() {}, getAttribute() { return "false"; }, removeAttribute() {},
  querySelectorAll() { return []; }, querySelector() { return null; },
  focus() {}, scrollIntoView() {},
});
const byId = new Map();
const windowListeners = {};
globalThis.document = {
  getElementById: (id) => byId.get(id) || byId.set(id, node()).get(id),
  createElement: node,
  addEventListener() {},
};
globalThis.window = { addEventListener: (t, fn) => { windowListeners[t] = fn; }, scrollTo() {}, matchMedia: () => ({ matches: false }) };
globalThis.location = { search: "", hash: "" };
globalThis.history = { pushState() {} };
globalThis.marked = { parse: (text) => text };

const nav = {
  sections: [{ title: "s", pages: ["intro", "install"] }],
  pages: { intro: { title: "Intro", file: "intro.md" }, install: { title: "Install", file: "install.md" } },
};
let failSlow;
globalThis.fetch = (path) => {
  if (path.endsWith("install.md")) return new Promise((_, reject) => { failSlow = reject; });
  const body = path.endsWith("versions.json")
    ? JSON.stringify({ default: "latest", versions: [{ id: "latest", label: "latest", contentDir: "c" }] })
    : path.endsWith("nav.json") ? JSON.stringify(nav) : "INTRO PAGE";
  return Promise.resolve({ ok: true, text: () => Promise.resolve(body) });
};
const settle = () => new Promise((resolve) => setTimeout(resolve, 10));

(async () => {
  eval(fs.readFileSync(process.argv[2], "utf8"));
  await settle();
  const go = async (page) => { location.search = `?p=${page}`; windowListeners.popstate(); await settle(); };
  await go("install");
  await go("intro");
  failSlow(new Error("slow network"));
  await settle();
  const doc = byId.get("doc");
  if (doc.innerHTML !== "INTRO PAGE") {
    console.error("current page was replaced:", doc.children.map((c) => c.textContent).join(" | "));
    process.exit(1);
  }
})();
