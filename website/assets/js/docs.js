(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const els = { version: $("version"), nav: $("nav"), toggle: $("nav-toggle"), doc: $("doc"),
    pager: $("pager"), outline: $("outline"), notice: $("notice"), main: $("contenido") };
  let registry;
  let request = 0;

  const el = (tag, props = {}, ...children) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  };
  const href = (v, p, hash = "") => `?v=${encodeURIComponent(v)}&p=${encodeURIComponent(p)}${hash}`;
  const slug = (text) => text.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9\s-]/g, "").trim().replace(/\s+/g, "-");

  async function load(path) {
    const response = await fetch(path, { cache: "no-cache" });
    if (!response.ok) throw new Error(`No se pudo cargar ${path} (${response.status}).`);
    return response.text();
  }

  function fail(error) {
    els.doc.replaceChildren(el("h1", { textContent: "No se pudo abrir la documentación" }),
      el("p", { textContent: error.message }),
      el("p", {}, el("a", { href: "docs.html", textContent: "Volver al inicio de la documentación" })));
    els.doc.removeAttribute("aria-busy");
    els.pager.replaceChildren();
    els.outline.replaceChildren();
  }

  // A navigation the reader already left must not paint its page nor its error.
  async function render(options) {
    const ticket = ++request;
    try {
      await draw(ticket, options);
    } catch (error) {
      if (ticket === request) throw error;
    }
  }

  async function draw(ticket, { focus = false } = {}) {
    const params = new URLSearchParams(location.search);
    const versionId = params.get("v") || registry.default;
    const version = registry.versions.find((v) => v.id === versionId);
    if (!version) throw new Error(`La versión ${versionId} no existe.`);
    const nav = JSON.parse(await load(`${version.contentDir}/nav.json`));
    const pageId = params.get("p") || "intro";
    if (!Object.hasOwn(nav.pages, pageId)) throw new Error(`La página ${pageId} no existe en ${versionId}.`);
    const page = nav.pages[pageId];
    const markdown = await load(`${version.contentDir}/${page.file}`);
    if (ticket !== request) return;

    els.version.value = versionId;
    document.title = `${page.title} · ajolote`;
    const old = version.channel === "release" && version.status !== "current";
    els.notice.hidden = !old;
    els.notice.textContent = old ? `Estás leyendo la documentación de ${version.label}, una versión anterior.` : "";

    renderNav(nav, versionId, pageId);
    els.doc.innerHTML = marked.parse(markdown);
    els.doc.removeAttribute("aria-busy");
    rewriteLinks(nav, versionId, page.file);
    decorate(versionId, pageId);
    renderPager(nav, versionId, pageId);

    const target = location.hash && document.getElementById(location.hash.slice(1));
    if (focus) els.main.focus({ preventScroll: true });
    if (target) target.scrollIntoView();
    else if (focus) window.scrollTo(0, 0);
  }

  function renderNav(nav, versionId, pageId) {
    els.nav.replaceChildren(...nav.sections.map((section) => el("div", {},
      el("p", { textContent: section.title }),
      el("ul", {}, ...section.pages.map((id) => {
        const link = el("a", { href: href(versionId, id), textContent: nav.pages[id].title });
        if (id === pageId) link.setAttribute("aria-current", "page");
        return el("li", {}, link);
      })))));
    setNav(false);
  }

  // Links between pages are written as relative .md paths so they also work on disk.
  function rewriteLinks(nav, versionId, file) {
    const base = new URL(file, "https://docs.invalid/");
    els.doc.querySelectorAll("a[href]").forEach((link) => {
      const raw = link.getAttribute("href");
      if (/^[a-z]+:/i.test(raw)) {
        link.rel = "noopener noreferrer";
        return;
      }
      const url = new URL(raw, base);
      const entry = Object.entries(nav.pages).find(([, meta]) => `/${meta.file}` === url.pathname);
      if (entry) link.setAttribute("href", href(versionId, entry[0], url.hash));
    });
  }

  function decorate(versionId, pageId) {
    const headings = [...els.doc.querySelectorAll("h2")];
    headings.forEach((h) => { h.id = slug(h.textContent); });
    els.outline.replaceChildren(...(headings.length ? [
      el("p", { textContent: "En esta página" }),
      el("ul", {}, ...headings.map((h) => el("li", {},
        el("a", { href: href(versionId, pageId, `#${h.id}`), textContent: h.textContent })))),
    ] : []));

    els.doc.querySelectorAll("table").forEach((table) => {
      const wrap = el("div", { className: "table", tabIndex: 0 });
      table.replaceWith(wrap);
      wrap.append(table);
    });

    els.doc.querySelectorAll("pre").forEach((pre) => {
      pre.tabIndex = 0;
      const code = pre.querySelector("code");
      // A console transcript copies only its command, not the output.
      const text = code.classList.contains("language-console")
        ? code.textContent.split("\n")[0].replace(/^\$ /, "") : code.textContent.trimEnd();
      const button = el("button", { type: "button", className: "copy", textContent: "Copiar" });
      button.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(text);
          button.textContent = "Copiado";
        } catch {
          button.textContent = "No se pudo copiar";
        }
        setTimeout(() => { button.textContent = "Copiar"; }, 1600);
      });
      const box = el("div", { className: "code" });
      pre.replaceWith(box);
      box.append(button, pre);
    });
  }

  function renderPager(nav, versionId, pageId) {
    const order = nav.sections.flatMap((section) => section.pages);
    const index = order.indexOf(pageId);
    els.pager.replaceChildren(...[[order[index - 1], "Anterior"], [order[index + 1], "Siguiente"]]
      .filter(([id]) => id)
      .map(([id, label]) => el("a", { href: href(versionId, id), className: label === "Siguiente" ? "next" : "" },
        el("span", { textContent: label }), nav.pages[id].title)));
  }

  function setNav(open) {
    els.toggle.setAttribute("aria-expanded", String(open));
    els.nav.classList.toggle("is-open", open);
  }

  function go(url) {
    history.pushState(null, "", url);
    render({ focus: true }).catch(fail);
  }

  async function boot() {
    registry = JSON.parse(await load("data/versions.json"));
    els.version.replaceChildren(...registry.versions.map((v) => el("option", { value: v.id, textContent: v.label })));
    els.version.addEventListener("change", () => {
      const page = new URLSearchParams(location.search).get("p") || "intro";
      go(href(els.version.value, page));
    });
    els.toggle.addEventListener("click", () => setNav(els.toggle.getAttribute("aria-expanded") !== "true"));
    document.addEventListener("click", (event) => {
      const link = event.target.closest("a[href^='?']");
      if (!link || event.button || event.ctrlKey || event.metaKey || event.shiftKey) return;
      event.preventDefault();
      go(link.getAttribute("href"));
    });
    window.addEventListener("popstate", () => render().catch(fail));
    await render();
  }

  boot().catch(fail);
})();
