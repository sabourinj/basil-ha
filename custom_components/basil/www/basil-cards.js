/**
 * Basil cards for Home Assistant dashboards: the shopping list, stock that needs using up, the meal plan and
 * chores due. They read the Basil integration's entities, so the API key stays in Home Assistant and each card
 * finds its entity by itself. The integration loads this file on every dashboard: there's no resource to add.
 *
 * Every card takes basil_colors: true for Basil's own plum and cream, sage green and type, in place of the
 * dashboard theme's colours.
 */

const BASIL_CARDS_VERSION = "0.3.3";

const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
  );

const TODO_CREATE = 1;
const TODO_DELETE = 2;
const TODO_UPDATE = 4;
// A tap waits this long for Basil's answer before the row stops looking busy
const BUSY_MS = 10000;

/** The Basil entity with this translation key: the integration's entities say which they are. */
function findBasil(hass, translationKey, domain) {
  const found = Object.values(hass?.entities || {}).filter(
    (e) =>
      e.platform === "basil" &&
      e.translation_key === translationKey &&
      (!domain || e.entity_id.startsWith(domain + ".")) &&
      hass.states[e.entity_id]
  );
  // shopping lists: the first list (lowest id) is the household's main one
  found.sort(
    (a, b) =>
      (hass.states[a.entity_id].attributes.list_id ?? 0) - (hass.states[b.entity_id].attributes.list_id ?? 0) ||
      a.entity_id.localeCompare(b.entity_id)
  );
  return found[0]?.entity_id;
}

const unavailable = (s) => !s || s.state === "unavailable" || s.state === "unknown";
const list = (v) => (Array.isArray(v) ? v : []);

function localDay(d = new Date()) {
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

function parseDay(s) {
  const [y, m, d] = String(s).slice(0, 10).split("-").map(Number);
  return new Date(y, (m || 1) - 1, d || 1);
}

const validDay = (s) => /^\d{4}-\d{2}-\d{2}/.test(String(s || ""));

function daysFromToday(s) {
  return Math.round((parseDay(s) - parseDay(localDay())) / 86400000);
}

function lang(hass) {
  return hass?.locale?.language || hass?.language || navigator.language;
}

/** "Today", "Tomorrow", "Yesterday", "Friday", "Dec 31" */
function dayWords(hass, s, { long = false } = {}) {
  if (!validDay(s)) return "";
  const n = daysFromToday(s);
  if (n === 0) return "Today";
  if (n === 1) return "Tomorrow";
  if (n === -1) return "Yesterday";
  const d = parseDay(s);
  try {
    if (n > 1 && n < 7) return d.toLocaleDateString(lang(hass), { weekday: long ? "long" : "short" });
    const opts = long ? { weekday: "short", month: "short", day: "numeric" } : { month: "short", day: "numeric" };
    if (Math.abs(n) > 300) opts.year = "numeric";
    return d.toLocaleDateString(lang(hass), opts);
  } catch {
    return String(s).slice(0, 10);
  }
}

function timeWords(hass, hhmm) {
  const m = /^(\d{1,2}):(\d{2})/.exec(String(hhmm || ""));
  if (!m) return String(hhmm || "");
  try {
    return new Date(2000, 0, 1, +m[1], +m[2]).toLocaleTimeString(lang(hass), { hour: "numeric", minute: "2-digit" });
  } catch {
    return `${m[1]}:${m[2]}`;
  }
}

/* ------------------------------------------------------------------ Basil's type */

// Plus Jakarta Sans and JetBrains Mono (both SIL OFL), served by the integration next to this file. Loaded
// only when a card asks for Basil's look. Fonts in a shadow root's own @font-face are ignored, so they go on
// the document.
let fontsAdded = false;
function addBasilFonts() {
  if (fontsAdded || typeof FontFace === "undefined") return;
  fontsAdded = true;
  const add = (family, file, weight) => {
    try {
      const face = new FontFace(family, `url(${new URL(`fonts/${file}`, import.meta.url)})`, { weight, display: "swap" });
      document.fonts.add(face);
      face.load().catch(() => {});
    } catch {
      /* the theme's font stays */
    }
  };
  add("Basil Jakarta", "PlusJakartaSans.ttf", "200 800");
  add("Basil Mono", "JetBrainsMono.ttf", "400 700");
}

/* ------------------------------------------------------------------ styles */

const STYLE = `
  :host {
    /* the dashboard theme's colours, with fallbacks for themes that leave some out */
    --b-text: var(--primary-text-color, #212121);
    --b-text-2: var(--secondary-text-color, #727272);
    --b-border: var(--divider-color, rgba(127, 127, 127, .25));
    --b-sunken: var(--secondary-background-color, rgba(127, 127, 127, .12));
    --b-tag: var(--secondary-background-color, rgba(127, 127, 127, .14));
    --b-accent: #2e7d32;
    --b-accent-ink: #ffffff;
    --b-accent-soft: rgba(46, 125, 50, .12);
    --b-warn: #a15c00;
    --b-warn-soft: rgba(161, 92, 0, .12);
    --b-danger: #c62828;
    --b-danger-soft: rgba(198, 40, 40, .12);
    --b-font: inherit;
    --b-label-font: inherit;
    display: block;
    height: 100%;
  }
  :host([dark]) {
    --b-accent: #a5d6a7;
    --b-accent-ink: #1f3d22;
    --b-accent-soft: rgba(165, 214, 167, .16);
    --b-warn: #ffd59a;
    --b-warn-soft: rgba(255, 213, 154, .14);
    --b-danger: #ef9a9a;
    --b-danger-soft: rgba(239, 154, 154, .16);
  }

  /* Basil's own look: cream with plum ink, or Basil's deep plum in dark mode (Basil Web's two themes) */
  :host([basil]) {
    --b-bg: #f7f1f4;
    --b-text: #2b1724;
    --b-text-2: #6b5463;
    --b-border: #e6d8e1;
    --b-sunken: #ffffff;
    --b-tag: #efe3ea;
    --b-font: "Basil Jakarta", "Plus Jakarta Sans", "Segoe UI Variable", "Segoe UI", system-ui, -apple-system, sans-serif;
    --b-label-font: "Basil Mono", "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }
  :host([basil][dark]) {
    --b-bg: #5d3a50;
    --b-text: #fbf6f9;
    --b-text-2: rgba(251, 246, 249, .72);
    --b-border: rgba(255, 255, 255, .16);
    --b-sunken: rgba(0, 0, 0, .16);
    --b-tag: rgba(0, 0, 0, .22);
  }
  :host([basil]) ha-card {
    background: var(--b-bg);
    color: var(--b-text);
    border-radius: 20px;
    border: 1px solid var(--b-border);
    --ha-card-border-width: 0;
  }
  :host([basil]) .tag, :host([basil]) .group {
    font-family: var(--b-label-font);
    text-transform: uppercase;
    letter-spacing: .06em;
  }
  :host([basil]) .tag { border-radius: 6px; font-weight: 500; font-size: .72rem; padding: 2px 7px; }
  :host([basil]) .tick { border-radius: 8px; }
  :host([basil]) .pill { background: var(--b-accent); color: var(--b-accent-ink); }
  :host([basil]) .add input { border-radius: 14px; }

  ha-card {
    display: flex;
    flex-direction: column;
    height: 100%;
    box-sizing: border-box;
    overflow: hidden;
    font-family: var(--b-font);
    container-type: inline-size;
  }
  .head { display: flex; align-items: center; gap: 10px; padding: 14px 16px 6px; flex: none; min-width: 0; }
  .head ha-icon { color: var(--b-accent); --mdc-icon-size: 22px; flex: none; }
  .title { font-size: 1.15em; font-weight: 700; flex: 1; min-width: 0; line-height: 1.25; overflow: hidden; overflow-wrap: anywhere; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; }
  .count { color: var(--b-text-2); font-size: .9em; white-space: nowrap; flex: none; }
  .body {
    flex: 1 1 auto;
    min-height: 0;
    max-height: var(--b-max-height, none);
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: 0 16px 14px;
    scrollbar-width: thin;
  }
  .foot { flex: none; padding: 0 16px 14px; }
  .foot:empty { display: none; }
  .empty { color: var(--b-text-2); padding: 8px 0 2px; }
  .group { font-size: .75em; font-weight: 600; letter-spacing: .05em; text-transform: uppercase; color: var(--b-text-2); margin: 12px 0 2px; display: flex; align-items: center; gap: 8px; }
  .group > span { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .chips + .group, .body > .group:first-child { margin-top: 4px; }
  .row { display: flex; align-items: center; gap: 12px; padding: 6px 0; min-height: 40px; }
  .row + .row { border-top: 1px solid var(--b-border); }
  .main { flex: 1; min-width: 0; }
  .name { overflow-wrap: anywhere; line-height: 1.3; }
  .sub { color: var(--b-text-2); font-size: .85em; margin-top: 1px; overflow-wrap: anywhere; }
  .side { color: var(--b-text-2); font-size: .85em; text-align: end; flex: none; max-width: 40%; overflow-wrap: anywhere; }
  .tag { display: inline-block; font-size: .75em; font-weight: 600; padding: 2px 8px; border-radius: 999px; white-space: nowrap; background: var(--b-accent-soft); color: var(--b-accent); flex: none; }
  .tag.warn { background: var(--b-warn-soft); color: var(--b-warn); }
  .tag.danger { background: var(--b-danger-soft); color: var(--b-danger); }
  .tag.muted { background: var(--b-tag); color: var(--b-text-2); }
  button { font: inherit; color: inherit; cursor: pointer; -webkit-tap-highlight-color: transparent; }
  button:focus-visible, input:focus-visible { outline: 2px solid var(--b-accent); outline-offset: 2px; }
  /* a 40px target round a 26px box */
  .tick { flex: none; width: 40px; height: 40px; margin-block: -6px; margin-inline-start: -7px; padding: 7px; border: none; background: none; display: grid; place-items: center; }
  .tick::before { content: ""; grid-area: 1 / 1; width: 22px; height: 22px; border-radius: 50%; border: 2px solid var(--b-text-2); transition: background .15s, border-color .15s; }
  :host([basil]) .tick::before { border-radius: 7px; }
  .tick ha-icon { grid-area: 1 / 1; --mdc-icon-size: 18px; color: var(--b-accent-ink); opacity: 0; transition: opacity .15s; }
  .done .tick::before { background: var(--b-accent); border-color: var(--b-accent); }
  .done .tick ha-icon { opacity: 1; }
  .done .name { text-decoration: line-through; color: var(--b-text-2); }
  .busy { opacity: .5; pointer-events: none; }
  .pill { flex: none; display: inline-flex; align-items: center; gap: 4px; min-height: 36px; border: none; border-radius: 999px; padding: 0 14px; font-weight: 700; background: var(--b-accent-soft); color: var(--b-accent); }
  .pill ha-icon { --mdc-icon-size: 18px; display: none; }
  .pill:hover { filter: brightness(1.06); }
  .link { border: none; background: none; color: var(--b-accent); font-weight: 700; padding: 6px 2px; letter-spacing: normal; text-transform: none; font-family: var(--b-font); font-size: 1.2em; }
  .add { display: flex; gap: 8px; }
  .add input { flex: 1; min-width: 0; min-height: 38px; box-sizing: border-box; font: inherit; color: var(--b-text); background: var(--b-sunken); border: 1px solid var(--b-border); border-radius: 10px; padding: 6px 12px; }
  .add input::placeholder { color: var(--b-text-2); }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 6px; }
  .day { font-weight: 700; margin: 12px 0 2px; }
  .body > .day:first-child { margin-top: 2px; }
  .section { flex: none; width: 82px; color: var(--b-text-2); font-size: .85em; }
  .section b { display: block; font-weight: 700; color: var(--b-text); font-size: 1.05em; overflow-wrap: anywhere; line-height: 1.25; }
  .tags { display: flex; flex-direction: column; align-items: flex-end; gap: 4px; flex: none; }
  .more { color: var(--b-text-2); font-size: .85em; padding-top: 6px; }
  .note { color: var(--b-text-2); padding: 4px 0; }

  /* Narrow cards (a phone in a sections view, a third of a tablet): stack, and shorten buttons */
  @container (max-width: 300px) {
    .row { gap: 10px; }
    .section { width: auto; display: flex; gap: 6px; align-items: baseline; margin-bottom: 1px; }
    .meal { flex-wrap: wrap; row-gap: 0; }
    .meal .section { flex-basis: 100%; }
    .chore .tag { display: none; }
    .chore .sub.danger { color: var(--b-danger); }
    .chore .sub.warn { color: var(--b-warn); }
    .pill.icon { padding: 0; width: 38px; justify-content: center; }
    .pill.icon ha-icon { display: block; }
    .pill.icon span { display: none; }
    .side { max-width: 34%; }
  }
  @media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
`;

const ICONS = { shopping: "mdi:cart", stock: "mdi:fridge-outline", meals: "mdi:silverware-fork-knife", chores: "mdi:broom" };

const COMMON_SCHEMA = [
  { name: "basil_colors", selector: { boolean: {} } },
  { name: "max_height", selector: { text: {} } },
];

class BasilCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._busy = new Map();
    this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
    this.shadowRoot.addEventListener("submit", (ev) => {
      ev.preventDefault();
      this._submit(ev.target);
    });
  }

  setConfig(config) {
    if (config && typeof config !== "object") throw new Error("Basil cards take a map of options");
    this._config = { ...this.constructor.defaults, ...(config || {}) };
    const height = this._config.max_height;
    const css = typeof height === "number" ? `${height}px` : /^\d+(\.\d+)?$/.test(String(height || "")) ? `${height}px` : height;
    if (css) this.style.setProperty("--b-max-height", String(css));
    else this.style.removeProperty("--b-max-height");
    this.toggleAttribute("basil", !!this._config.basil_colors);
    if (this._config.basil_colors) addBasilFonts();
    this._last = null;
    this._render();
  }

  set hass(hass) {
    const dark = !!hass?.themes?.darkMode;
    if (this.hasAttribute("dark") !== dark) this.toggleAttribute("dark", dark);
    this._hass = hass;
    if (!this._config) return;
    const watched = [...this._entities().map((e) => hass.states[e]), hass.locale?.language];
    if (this._last && watched.length === this._last.length && watched.every((s, i) => s === this._last[i])) return;
    this._last = watched;
    for (const t of this._busy.values()) clearTimeout(t);
    this._busy.clear();
    this._render();
  }

  get hass() {
    return this._hass;
  }

  getCardSize() {
    return this._size || 3;
  }

  getGridOptions() {
    // full width by default in a sections view; still narrows to a quarter, where rows stack
    return { columns: "full", min_columns: 3, rows: "auto", min_rows: 2 };
  }

  static getConfigElement() {
    const editor = document.createElement("basil-card-editor");
    editor.schema = [...this.schema, ...COMMON_SCHEMA];
    return editor;
  }

  _entities() {
    return [];
  }

  /** Builds the card once, then only swaps the head, body and foot, so a half-typed item, the focus and
   *  the scroll position survive every update. */
  _render() {
    if (!this._config || !this._hass) return;
    const root = this.shadowRoot;
    if (!this._card) {
      root.innerHTML = `<style>${STYLE}</style><ha-card><div class="head"></div><div class="body"></div><div class="foot"></div></ha-card>`;
      this._card = root.querySelector("ha-card");
      this._parts = { head: root.querySelector(".head"), body: root.querySelector(".body"), foot: root.querySelector(".foot") };
    }
    let out;
    try {
      out = this._content();
    } catch (err) {
      console.error("Basil card", err);
      out = this._missing(`This card hit a problem: ${err?.message || err}`);
    }
    const { head, body, foot } = this._parts;
    if (head.innerHTML !== out.head) head.innerHTML = out.head;
    const scroll = body.scrollTop;
    body.innerHTML = out.body;
    body.scrollTop = scroll;
    // the add box is only rebuilt when it appears or goes, never while someone types in it
    const footKey = out.foot || "";
    if (this._footKey !== footKey) {
      foot.innerHTML = footKey;
      this._footKey = footKey;
    }
    this._size = Math.min(12, 2 + Math.ceil((body.querySelectorAll(".row").length || 1) * 0.8));
  }

  _head(title, icon, count = "") {
    return `<ha-icon icon="${esc(this._config.icon || icon)}"></ha-icon>
      <div class="title">${esc(this._config.title || title)}</div>${count ? `<div class="count">${esc(count)}</div>` : ""}`;
  }

  _missing(what) {
    return { head: this._head(this._config.title || "Basil", "mdi:sprout"), body: `<div class="empty">${esc(what)}</div>` };
  }

  /** Why a card can't show its entity, or null when it can. */
  _problem(entityId, stateObj, what) {
    if (!entityId) return this._missing(`No ${what} from Basil. Set up the Basil integration, or check its account can see ${what}.`);
    if (!stateObj) return this._missing(`${entityId} doesn't exist.`);
    if (unavailable(stateObj)) return this._missing(`Can't reach Basil's ${what} right now.`);
    if (!Array.isArray(stateObj.attributes.items)) return this._missing(`${entityId} isn't one of Basil's ${what} entities.`);
    return null;
  }

  _isBusy(key) {
    return this._busy.has(String(key));
  }

  async _call(domain, service, data, key) {
    if (key) {
      key = String(key);
      clearTimeout(this._busy.get(key));
      this._busy.set(key, setTimeout(() => { this._busy.delete(key); this._render(); }, BUSY_MS));
      this._render();
    }
    try {
      await this._hass.callService(domain, service, data);
    } catch (err) {
      if (key) {
        clearTimeout(this._busy.get(key));
        this._busy.delete(key);
        this._render();
      }
      const message = err?.message || String(err);
      this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
    }
  }

  _click() {}
  _submit() {}
}

/* ------------------------------------------------------------------ shopping list */

class BasilShoppingListCard extends BasilCard {
  static defaults = { show_done: true, group: true, add: true };
  static schema = [
    { name: "entity", selector: { entity: { filter: { integration: "basil", domain: "todo" } } } },
    { name: "title", selector: { text: {} } },
    { name: "group", selector: { boolean: {} } },
    { name: "show_done", selector: { boolean: {} } },
    { name: "add", selector: { boolean: {} } },
  ];

  static getStubConfig() {
    return {};
  }

  _entity() {
    return this._config.entity || findBasil(this._hass, "shopping_list", "todo");
  }

  _entities() {
    const e = this._entity();
    return e ? [e] : [];
  }

  _content() {
    const id = this._entity();
    const s = this._hass.states[id];
    const problem = this._problem(id, s, "shopping list");
    if (problem) return problem;
    const items = list(s.attributes.items);
    const features = s.attributes.supported_features || 0;
    const canTick = (features & TODO_UPDATE) !== 0;
    const toBuy = items.filter((i) => !i.done);
    const done = items.filter((i) => i.done);

    const row = (i) => `<div class="row ${i.done ? "done" : ""} ${this._isBusy(i.id) ? "busy" : ""}">
        ${canTick ? `<button class="tick" data-act="tick" data-uid="${esc(i.id)}" data-done="${i.done ? 1 : 0}" role="checkbox" aria-checked="${i.done ? "true" : "false"}" aria-label="${esc(i.name)}"><ha-icon icon="mdi:check"></ha-icon></button>` : ""}
        <div class="main"><div class="name">${esc(i.name)}</div>${i.note ? `<div class="sub">${esc(i.note)}</div>` : ""}</div>
        ${i.amount_text ? `<div class="side">${esc(i.amount_text)}</div>` : ""}
      </div>`;

    let body = "";
    if (!toBuy.length) body = `<div class="empty">Nothing to buy.</div>`;
    else if (this._config.group) {
      const groups = new Map();
      for (const i of toBuy) {
        const g = i.group || "";
        if (!groups.has(g)) groups.set(g, []);
        groups.get(g).push(i);
      }
      // items with no product group (notes, mostly) go last, as in Basil
      const names = [...groups.keys()].sort((a, b) => (a === "") - (b === "") || a.localeCompare(b));
      for (const g of names) body += `<div class="group"><span>${esc(g || "Other")}</span></div>${groups.get(g).map(row).join("")}`;
    } else body = toBuy.map(row).join("");

    if (this._config.show_done && done.length) {
      body += `<div class="group"><span>In the cart (${done.length})</span>
        ${features & TODO_DELETE ? `<button class="link ${this._isBusy("clear") ? "busy" : ""}" data-act="clear">Clear</button>` : ""}</div>`;
      body += done.map(row).join("");
    }

    const foot =
      this._config.add && features & TODO_CREATE
        ? `<form class="add"><input name="item" placeholder="Add to the list" autocomplete="off" enterkeyhint="done" aria-label="Add to the list">
           <button class="pill icon" type="submit" aria-label="Add"><ha-icon icon="mdi:plus"></ha-icon><span>Add</span></button></form>`
        : "";
    const name = String(s.attributes.friendly_name || "Shopping list").replace(/^Basil\s+/, "");
    return { head: this._head(name, ICONS.shopping, toBuy.length ? `${toBuy.length} to buy` : ""), body, foot };
  }

  _click(ev) {
    const el = ev.target.closest("[data-act]");
    if (!el) return;
    const entity_id = this._entity();
    if (el.dataset.act === "tick") {
      const status = el.dataset.done === "1" ? "needs_action" : "completed";
      this._call("todo", "update_item", { entity_id, item: el.dataset.uid, status }, el.dataset.uid);
    } else if (el.dataset.act === "clear") {
      this._call("todo", "remove_completed_items", { entity_id }, "clear");
    }
  }

  _submit(form) {
    const input = form.querySelector("input");
    const item = input.value.trim();
    if (!item) return;
    input.value = "";
    this._call("todo", "add_item", { entity_id: this._entity(), item });
  }
}

/* ------------------------------------------------------------------ stock */

const STOCK_SECTIONS = [
  { key: "expired", label: "Expired", cls: "danger" },
  { key: "overdue", label: "Overdue", cls: "danger" },
  { key: "due_soon", label: "Due soon", cls: "warn" },
  { key: "low_stock", label: "Low stock", cls: "" },
];

class BasilStockCard extends BasilCard {
  static defaults = { show: ["expired", "overdue", "due_soon", "low_stock"], max_items: 5, show_location: true };
  static schema = [
    { name: "title", selector: { text: {} } },
    {
      name: "show",
      selector: {
        select: { multiple: true, mode: "list", options: STOCK_SECTIONS.map((s) => ({ value: s.key, label: s.label })) },
      },
    },
    { name: "max_items", selector: { number: { min: 1, max: 50, mode: "box" } } },
    { name: "show_location", selector: { boolean: {} } },
  ];

  static getStubConfig() {
    return {};
  }

  _sections() {
    const show = Array.isArray(this._config.show) ? this._config.show : String(this._config.show || "").split(/[\s,]+/);
    return STOCK_SECTIONS.filter((s) => show.includes(s.key)).map((s) => ({
      ...s,
      entity: this._config[`${s.key}_entity`] || findBasil(this._hass, s.key, "sensor"),
    }));
  }

  _entities() {
    return this._sections().map((s) => s.entity).filter(Boolean);
  }

  _dueText(section, item) {
    if (section.key === "low_stock" || !validDay(item.due) || String(item.due).startsWith("2999")) return "";
    let words = dayWords(this._hass, item.due);
    if (/^(Today|Tomorrow|Yesterday)$/.test(words)) words = words.toLowerCase();
    else if (daysFromToday(item.due) > 1) words = `on ${words}`;
    return `${{ expired: "Expired", overdue: "Was due" }[section.key] || "Due"} ${words}`;
  }

  _content() {
    const sections = this._sections().filter((s) => s.entity && this._hass.states[s.entity]);
    if (!sections.length) return this._missing("No stock from Basil. Set up the Basil integration, or check its account can see Stock.");
    const states = sections.map((s) => this._hass.states[s.entity]);
    if (states.every(unavailable)) return this._missing("Can't reach Basil's stock right now.");
    const max = Math.max(1, Number(this._config.max_items) || 5);
    const chips = sections
      .map((s, i) => [s, list(states[i]?.attributes?.items).length])
      .filter(([, n]) => n > 0)
      .map(([s, n]) => `<span class="tag ${s.cls}">${esc(s.label)} ${n}</span>`)
      .join("");
    let body = "";
    sections.forEach((s, i) => {
      const items = list(states[i]?.attributes?.items);
      if (!items.length) return;
      body += `<div class="group"><span>${esc(s.label)}</span></div>`;
      body += items
        .slice(0, max)
        .map((it) => {
          const sub = [this._dueText(s, it), this._config.show_location ? it.location : ""].filter(Boolean).join(" · ");
          return `<div class="row"><div class="main"><div class="name">${esc(it.name)}</div>${sub ? `<div class="sub">${esc(sub)}</div>` : ""}</div>
            ${it.amount_text ? `<div class="side">${esc(it.amount_text)}</div>` : ""}</div>`;
        })
        .join("");
      if (items.length > max) body += `<div class="more">and ${items.length - max} more</div>`;
    });
    const off = states.filter(unavailable).length;
    if (!body) body = `<div class="empty">Nothing to use up, and nothing running low.</div>`;
    if (off) body += `<div class="note">Can't reach some of Basil's stock right now.</div>`;
    return { head: this._head("Stock", ICONS.stock), body: `${chips ? `<div class="chips">${chips}</div>` : ""}${body}` };
  }
}

/* ------------------------------------------------------------------ meal plan */

class BasilMealsCard extends BasilCard {
  static defaults = { days: 1, show_done: true };
  static schema = [
    { name: "title", selector: { text: {} } },
    { name: "days", selector: { number: { min: 1, max: 14, mode: "box" } } },
    { name: "show_done", selector: { boolean: {} } },
  ];

  static getStubConfig() {
    return {};
  }

  _entity() {
    return this._config.entity || findBasil(this._hass, "meals_today", "sensor");
  }

  _entities() {
    const e = this._entity();
    return e ? [e] : [];
  }

  _content() {
    const id = this._entity();
    const s = this._hass.states[id];
    const problem = this._problem(id, s, "meal plan");
    if (problem) return problem;
    const today = localDay();
    const want = Math.max(1, Math.min(14, Number(this._config.days) || 1));
    // the sensor's days start on the day it last updated: skip any before today after midnight
    const days = list(s.attributes.days).filter((d) => d && validDay(d.date) && d.date >= today).slice(0, want);
    const several = want > 1;
    let body = "";
    for (const d of days) {
      const meals = list(d.meals).filter((m) => this._config.show_done || !m.done);
      if (several) body += `<div class="day">${esc(dayWords(this._hass, d.date, { long: true }))}</div>`;
      if (!meals.length) {
        body += `<div class="${several ? "sub" : "empty"}">Nothing planned.</div>`;
        continue;
      }
      body += meals
        .map((m) => {
          const time = timeWords(this._hass, m.time);
          const kids = list(m.kids).length ? `<div class="sub">${esc(list(m.kids).join(", "))}</div>` : "";
          const tags = [m.school ? `<span class="tag muted">School</span>` : "", m.done ? `<span class="tag">Eaten</span>` : ""].join("");
          return `<div class="row meal ${m.done ? "done" : ""}">
            <div class="section"><b>${esc(m.section || "Meal")}</b>${esc(time)}</div>
            <div class="main"><div class="name">${esc(m.title)}</div>${m.note ? `<div class="sub">${esc(m.note)}</div>` : ""}${kids}</div>
            ${tags ? `<div class="tags">${tags}</div>` : ""}</div>`;
        })
        .join("");
    }
    if (!days.length) body = `<div class="empty">Nothing planned${several ? "" : " today"}.</div>`;
    if (several && days.length < want) body += `<div class="more">Basil fetches ${days.length} day${days.length === 1 ? "" : "s"}: raise it in the integration's options.</div>`;
    return { head: this._head(several ? "Meal plan" : "Today’s meals", ICONS.meals), body };
  }
}

/* ------------------------------------------------------------------ chores */

const CHORE_TAG = { overdue: ["Overdue", "danger"], today: ["Today", "warn"], soon: ["Soon", ""], later: ["", ""], none: ["", ""], paused: ["Paused", "muted"] };

class BasilChoresCard extends BasilCard {
  static defaults = { show: "due", max_items: 10, show_assigned: true };
  static schema = [
    { name: "entity", selector: { entity: { filter: { integration: "basil", domain: "todo" } } } },
    { name: "title", selector: { text: {} } },
    {
      name: "show",
      selector: {
        select: {
          mode: "dropdown",
          options: [
            { value: "due", label: "Due today and overdue" },
            { value: "soon", label: "Due in the next few days too" },
            { value: "all", label: "Every chore" },
          ],
        },
      },
    },
    { name: "max_items", selector: { number: { min: 1, max: 50, mode: "box" } } },
    { name: "show_assigned", selector: { boolean: {} } },
  ];

  static getStubConfig() {
    return {};
  }

  _entity() {
    return this._config.entity || findBasil(this._hass, "chores", "todo");
  }

  _entities() {
    const e = this._entity();
    return e ? [e] : [];
  }

  _when(c) {
    if (c.paused_until) return `Paused until ${dayWords(this._hass, c.paused_until)}`;
    if (!validDay(c.due)) return "Not scheduled";
    const day = dayWords(this._hass, c.due);
    return c.date_only ? day : `${day} ${timeWords(this._hass, String(c.due).slice(11, 16))}`;
  }

  _content() {
    const id = this._entity();
    const s = this._hass.states[id];
    const problem = this._problem(id, s, "chores");
    if (problem) return problem;
    const want = { due: ["overdue", "today"], soon: ["overdue", "today", "soon"] }[this._config.show];
    const items = list(s.attributes.items);
    const shown = items.filter((c) => !want || want.includes(c.state));
    const max = Math.max(1, Number(this._config.max_items) || 10);
    const canDo = ((s.attributes.supported_features || 0) & TODO_UPDATE) !== 0;
    const due = items.filter((c) => c.state === "overdue" || c.state === "today").length;
    let body = shown
      .slice(0, max)
      .map((c) => {
        const [tag, cls] = CHORE_TAG[c.state] || ["", ""];
        const sub = [this._when(c), this._config.show_assigned && c.assigned ? `${c.assigned}’s turn` : ""].filter(Boolean).join(" · ");
        // ticked while Basil records it; then it drops off, or moves to its next due day
        const busy = this._isBusy(c.id);
        const tick = !canDo
          ? ""
          : c.state === "paused"
            ? `<span class="tick" aria-hidden="true" style="visibility: hidden"></span>`
            : `<button class="tick" data-act="done" data-uid="${esc(c.id)}" role="checkbox" aria-checked="${busy ? "true" : "false"}" aria-label="Done: ${esc(c.name)}"><ha-icon icon="mdi:check"></ha-icon></button>`;
        return `<div class="row chore ${busy ? "busy done" : ""}">
          ${tick}
          <div class="main"><div class="name">${esc(c.name)}</div><div class="sub ${cls === "muted" ? "" : cls}">${esc(sub)}</div></div>
          ${tag ? `<span class="tag ${cls}">${esc(tag)}</span>` : ""}
        </div>`;
      })
      .join("");
    if (shown.length > max) body += `<div class="more">and ${shown.length - max} more</div>`;
    if (!shown.length) body = `<div class="empty">${this._config.show === "all" ? "No chores." : "Nothing due. All done."}</div>`;
    return { head: this._head("Chores", ICONS.chores, due ? `${due} due` : ""), body };
  }

  _click(ev) {
    const el = ev.target.closest("[data-act=done]");
    if (!el) return;
    this._call("todo", "update_item", { entity_id: this._entity(), item: el.dataset.uid, status: "completed" }, el.dataset.uid);
  }
}

/* ------------------------------------------------------------------ editor */

const LABELS = {
  entity: "Entity (found by itself if left empty)",
  title: "Title",
  group: "Group by product group",
  show_done: "Show what's done",
  add: "Show the add box",
  show: "Show",
  max_items: "Most items per section",
  show_location: "Show where it's kept",
  days: "Days to show",
  show_assigned: "Show whose turn it is",
  basil_colors: "Basil's colours and type",
  max_height: "Most height before it scrolls (like 400px)",
};

class BasilCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._update();
  }

  set hass(hass) {
    this._hass = hass;
    this._update();
  }

  _update() {
    if (!this._config || !this._hass || !this.schema) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (s) => LABELS[s.name] || s.name;
      this._form.addEventListener("value-changed", (ev) => {
        const config = { ...ev.detail.value };
        for (const k of Object.keys(config)) if (config[k] === "" || config[k] === undefined) delete config[k];
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.schema = this.schema;
    this._form.data = this._config;
  }
}

/* ------------------------------------------------------------------ registration */

const CARDS = [
  ["basil-shopping-list-card", BasilShoppingListCard, "Basil shopping list", "The shopping list: tick things off and add to it."],
  ["basil-stock-card", BasilStockCard, "Basil stock", "What's expired, overdue, due soon or running low."],
  ["basil-meals-card", BasilMealsCard, "Basil meal plan", "Today's meals, or the next few days."],
  ["basil-chores-card", BasilChoresCard, "Basil chores", "Chores due: tick one off when it's done."],
];

if (!customElements.get("basil-card-editor")) customElements.define("basil-card-editor", BasilCardEditor);
window.customCards = window.customCards || [];
for (const [type, cls, name, description] of CARDS) {
  if (!customElements.get(type)) customElements.define(type, cls);
  if (!window.customCards.some((c) => c.type === type)) {
    window.customCards.push({ type, name, description, preview: true, documentationURL: "https://github.com/sabourinj/basil-ha" });
  }
}

console.info(`%c BASIL CARDS %c ${BASIL_CARDS_VERSION} `, "background:#5d3a50;color:#fbf6f9;font-weight:600", "background:#a5d6a7;color:#1f3d22");
