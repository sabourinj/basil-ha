/**
 * Basil cards for Home Assistant dashboards: the shopping list, stock that needs using up, the meal plan and
 * chores due. They read the Basil integration's entities, so the API key stays in Home Assistant and each card
 * finds its entity by itself. The integration loads this file on every dashboard: there's no resource to add.
 */

const BASIL_CARDS_VERSION = "0.1.0";

const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
  );

const TODO_CREATE = 1;
const TODO_UPDATE = 4;
const TODO_DELETE = 2;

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

function localDay(d = new Date()) {
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

function parseDay(s) {
  const [y, m, d] = String(s).slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
}

function daysFromToday(s) {
  return Math.round((parseDay(s) - parseDay(localDay())) / 86400000);
}

function lang(hass) {
  return hass?.locale?.language || hass?.language || navigator.language;
}

/** "Today", "Tomorrow", "Yesterday", "Friday", "Dec 31" */
function dayWords(hass, s, { long = false } = {}) {
  const n = daysFromToday(s);
  if (n === 0) return "Today";
  if (n === 1) return "Tomorrow";
  if (n === -1) return "Yesterday";
  const d = parseDay(s);
  if (n > 1 && n < 7) return d.toLocaleDateString(lang(hass), { weekday: long ? "long" : "short" });
  return d.toLocaleDateString(lang(hass), long ? { weekday: "short", month: "short", day: "numeric" } : { month: "short", day: "numeric" });
}

function timeWords(hass, iso) {
  const [h, m] = String(iso).slice(11, 16).split(":").map(Number);
  const d = new Date(2000, 0, 1, h, m);
  return d.toLocaleTimeString(lang(hass), { hour: "numeric", minute: "2-digit" });
}

const STYLE = `
  :host {
    --basil-accent: #2e7d32;
    --basil-accent-soft: rgba(46, 125, 50, .12);
    --basil-warn: #a15c00;
    --basil-warn-soft: rgba(161, 92, 0, .12);
    --basil-danger: #c62828;
    --basil-danger-soft: rgba(198, 40, 40, .12);
    --basil-muted: var(--secondary-text-color);
    display: block;
  }
  :host([dark]) {
    --basil-accent: #a5d6a7;
    --basil-accent-soft: rgba(165, 214, 167, .16);
    --basil-warn: #ffd59a;
    --basil-warn-soft: rgba(255, 213, 154, .14);
    --basil-danger: #ef9a9a;
    --basil-danger-soft: rgba(239, 154, 154, .16);
  }
  ha-card { padding: 16px; height: 100%; box-sizing: border-box; overflow: hidden; }
  .head { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
  .head ha-icon { color: var(--basil-accent); --mdc-icon-size: 22px; }
  .title { font-size: 1.15em; font-weight: 600; flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .count { color: var(--basil-muted); font-size: .9em; white-space: nowrap; }
  .empty { color: var(--basil-muted); padding: 10px 0 4px; }
  .group { font-size: .75em; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--basil-muted); margin: 12px 0 2px; }
  .row { display: flex; align-items: center; gap: 12px; padding: 7px 0; min-height: 36px; }
  .row + .row { border-top: 1px solid var(--divider-color); }
  .main { flex: 1; min-width: 0; }
  .name { overflow: hidden; text-overflow: ellipsis; }
  .sub { color: var(--basil-muted); font-size: .85em; margin-top: 1px; }
  .side { color: var(--basil-muted); font-size: .85em; text-align: right; white-space: nowrap; }
  .tag { display: inline-block; font-size: .75em; font-weight: 600; padding: 2px 8px; border-radius: 999px; white-space: nowrap; background: var(--basil-accent-soft); color: var(--basil-accent); }
  .tag.warn { background: var(--basil-warn-soft); color: var(--basil-warn); }
  .tag.danger { background: var(--basil-danger-soft); color: var(--basil-danger); }
  .tag.muted { background: var(--secondary-background-color); color: var(--basil-muted); }
  button { font: inherit; color: inherit; cursor: pointer; }
  .tick { flex: none; width: 28px; height: 28px; border-radius: 50%; border: 2px solid var(--basil-muted); background: none; padding: 0; display: grid; place-items: center; }
  .tick ha-icon { --mdc-icon-size: 18px; display: none; }
  .done .tick { background: var(--basil-accent); border-color: var(--basil-accent); color: var(--card-background-color, #fff); }
  .done .tick ha-icon { display: block; }
  .done .name { text-decoration: line-through; color: var(--basil-muted); }
  .busy { opacity: .5; pointer-events: none; }
  .pill { flex: none; border: none; border-radius: 999px; padding: 6px 14px; font-weight: 600; background: var(--basil-accent-soft); color: var(--basil-accent); }
  .pill:hover { filter: brightness(1.08); }
  .link { border: none; background: none; color: var(--basil-accent); font-weight: 600; padding: 4px 0; }
  .add { display: flex; gap: 8px; margin-top: 10px; }
  .add input { flex: 1; min-width: 0; font: inherit; color: var(--primary-text-color); background: var(--secondary-background-color); border: 1px solid var(--divider-color); border-radius: 10px; padding: 8px 12px; }
  .add input:focus { outline: 2px solid var(--basil-accent); outline-offset: -1px; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 2px 0 6px; }
  .day { font-weight: 600; margin: 12px 0 2px; }
  .day:first-of-type { margin-top: 4px; }
  .section { flex: none; width: 76px; color: var(--basil-muted); font-size: .85em; }
  .section b { display: block; font-weight: 600; color: var(--primary-text-color); font-size: 1.05em; overflow: hidden; text-overflow: ellipsis; }
  .more { color: var(--basil-muted); font-size: .85em; padding-top: 6px; }
  .warning { color: var(--basil-danger); }
`;

const ICONS = { shopping: "mdi:cart", stock: "mdi:fridge-outline", meals: "mdi:silverware-fork-knife", chores: "mdi:broom" };

class BasilCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._busy = new Set();
    this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
  }

  setConfig(config) {
    this._config = { ...this.constructor.defaults, ...(config || {}) };
    this._last = null;
    this._render();
  }

  set hass(hass) {
    const dark = !!hass?.themes?.darkMode;
    if (this.hasAttribute("dark") !== dark) this.toggleAttribute("dark", dark);
    this._hass = hass;
    const watched = this._entities().map((e) => hass.states[e]);
    if (this._last && watched.length === this._last.length && watched.every((s, i) => s === this._last[i])) return;
    this._last = watched;
    this._busy.clear();
    this._render();
  }

  get hass() {
    return this._hass;
  }

  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 6, min_columns: 4, rows: "auto" };
  }

  static getConfigElement() {
    const editor = document.createElement("basil-card-editor");
    editor.schema = this.schema;
    return editor;
  }

  /** The entities this card shows: the ones it's given, or the ones it finds. */
  _entities() {
    return [];
  }

  _render() {
    if (!this._config || !this._hass) return;
    const keepInput = this.shadowRoot.querySelector("input")?.value;
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>${this._body()}</ha-card>`;
    const input = this.shadowRoot.querySelector("input");
    if (input && keepInput) input.value = keepInput;
  }

  _head(title, icon, count = "") {
    return `<div class="head"><ha-icon icon="${esc(this._config.icon || icon)}"></ha-icon>
      <div class="title">${esc(this._config.title || title)}</div>${count ? `<div class="count">${esc(count)}</div>` : ""}</div>`;
  }

  _missing(what) {
    return `${this._head(this._config.title || "Basil", "mdi:sprout")}
      <div class="empty">${esc(what)}</div>`;
  }

  _unavailable(stateObj, what) {
    if (!stateObj) return this._missing(`No ${what} from Basil. Set up the Basil integration, or check its account can see ${what}.`);
    if (unavailable(stateObj)) return this._missing(`Basil's ${what} isn't available right now.`);
    return null;
  }

  async _call(domain, service, data, key) {
    if (key) {
      this._busy.add(key);
      this._render();
    }
    try {
      await this._hass.callService(domain, service, data);
    } catch (err) {
      this._busy.delete(key);
      this._render();
      const message = err?.message || String(err);
      this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
    }
  }

  _click() {}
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

  _body() {
    const s = this._hass.states[this._entity()];
    const problem = this._unavailable(s, "shopping list");
    if (problem) return problem;
    const items = s.attributes.items || [];
    const features = s.attributes.supported_features || 0;
    const canTick = (features & TODO_UPDATE) !== 0;
    const toBuy = items.filter((i) => !i.done);
    const done = items.filter((i) => i.done);

    const row = (i) => `<div class="row ${i.done ? "done" : ""} ${this._busy.has(String(i.id)) ? "busy" : ""}">
        ${canTick ? `<button class="tick" data-act="tick" data-uid="${i.id}" data-done="${i.done ? 1 : 0}" aria-label="${i.done ? "Not bought" : "Bought"}: ${esc(i.name)}"><ha-icon icon="mdi:check"></ha-icon></button>` : ""}
        <div class="main"><div class="name">${esc(i.name)}</div>${i.note ? `<div class="sub">${esc(i.note)}</div>` : ""}</div>
        ${i.amount_text ? `<div class="side">${esc(i.amount_text)}</div>` : ""}
      </div>`;

    let list = "";
    if (!toBuy.length) list = `<div class="empty">Nothing to buy.</div>`;
    else if (this._config.group) {
      const groups = new Map();
      for (const i of toBuy) {
        if (!groups.has(i.group || "")) groups.set(i.group || "", []);
        groups.get(i.group || "").push(i);
      }
      // items with no product group (notes, mostly) go last, as in Basil
      const names = [...groups.keys()].sort((a, b) => (a === "") - (b === "") || a.localeCompare(b));
      for (const g of names) list += `<div class="group">${esc(g || "Other")}</div>${groups.get(g).map(row).join("")}`;
    } else list = toBuy.map(row).join("");

    if (this._config.show_done && done.length) {
      list += `<div class="group" style="display:flex;align-items:center;gap:8px"><span style="flex:1">In the cart (${done.length})</span>
        ${features & TODO_DELETE ? `<button class="link" data-act="clear">Clear</button>` : ""}</div>`;
      list += done.map(row).join("");
    }

    const add =
      this._config.add && features & TODO_CREATE
        ? `<form class="add" data-act="add"><input name="item" placeholder="Add to the list" autocomplete="off" aria-label="Add to the list">
           <button class="pill" type="submit">Add</button></form>`
        : "";
    return `${this._head(s.attributes.friendly_name?.replace(/^Basil\s+/, "") || "Shopping list", ICONS.shopping, toBuy.length ? `${toBuy.length} to buy` : "")}${list}${add}`;
  }

  _click(ev) {
    const el = ev.target.closest("[data-act]");
    if (!el || el.tagName === "FORM") return;
    const entity_id = this._entity();
    if (el.dataset.act === "tick") {
      const status = el.dataset.done === "1" ? "needs_action" : "completed";
      this._call("todo", "update_item", { entity_id, item: el.dataset.uid, status }, el.dataset.uid);
    } else if (el.dataset.act === "clear") {
      this._call("todo", "remove_completed_items", { entity_id }, "clear");
    }
  }

  connectedCallback() {
    if (this._submitHooked) return;
    this._submitHooked = true;
    this.shadowRoot.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const input = ev.target.querySelector("input");
      const item = input.value.trim();
      if (!item) return;
      input.value = "";
      this._call("todo", "add_item", { entity_id: this._entity(), item });
    });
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
    const show = this._config.show || [];
    return STOCK_SECTIONS.filter((s) => show.includes(s.key)).map((s) => ({
      ...s,
      entity: this._config[`${s.key}_entity`] || findBasil(this._hass, s.key, "sensor"),
    }));
  }

  _entities() {
    return this._sections().map((s) => s.entity).filter(Boolean);
  }

  _dueText(section, item) {
    if (section.key === "low_stock" || !item.due) return "";
    if (String(item.due).startsWith("2999")) return "";
    let words = dayWords(this._hass, item.due);
    if (/^(Today|Tomorrow|Yesterday)$/.test(words)) words = words.toLowerCase();
    else if (daysFromToday(item.due) > 1) words = `on ${words}`;
    return `${{ expired: "Expired", overdue: "Was due" }[section.key] || "Due"} ${words}`;
  }

  _body() {
    const sections = this._sections().filter((s) => s.entity);
    if (!sections.length) return this._missing("No stock from Basil. Set up the Basil integration, or check its account can see Stock.");
    const states = sections.map((s) => this._hass.states[s.entity]);
    if (states.every(unavailable)) return this._missing("Basil's stock isn't available right now.");
    const max = Number(this._config.max_items) || 5;
    const chips = sections
      .map((s, i) => [s, Number(states[i]?.state) || 0])
      .filter(([, n]) => n > 0)
      .map(([s, n]) => `<span class="tag ${s.cls}">${esc(s.label)} ${n}</span>`)
      .join("");
    let body = "";
    sections.forEach((s, i) => {
      const items = states[i]?.attributes?.items || [];
      if (!items.length) return;
      body += `<div class="group">${esc(s.label)}</div>`;
      body += items
        .slice(0, max)
        .map((it) => {
          const due = this._dueText(s, it);
          const sub = [due, this._config.show_location ? it.location : ""].filter(Boolean).join(" · ");
          return `<div class="row"><div class="main"><div class="name">${esc(it.name)}</div>${sub ? `<div class="sub">${esc(sub)}</div>` : ""}</div>
            <div class="side">${esc(it.amount_text || "")}</div></div>`;
        })
        .join("");
      if (items.length > max) body += `<div class="more">and ${items.length - max} more</div>`;
    });
    if (!body) body = `<div class="empty">Nothing to use up, and nothing running low.</div>`;
    return `${this._head("Stock", ICONS.stock)}${chips ? `<div class="chips">${chips}</div>` : ""}${body}`;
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

  _body() {
    const s = this._hass.states[this._entity()];
    const problem = this._unavailable(s, "meal plan");
    if (problem) return problem;
    const today = localDay();
    // the sensor's days start on the day it last updated: skip any before today after midnight
    const days = (s.attributes.days || []).filter((d) => d.date >= today).slice(0, Math.max(1, Number(this._config.days) || 1));
    const several = days.length > 1;
    let body = "";
    for (const d of days) {
      const meals = d.meals.filter((m) => this._config.show_done || !m.done);
      if (several) body += `<div class="day">${esc(dayWords(this._hass, d.date, { long: true }))}</div>`;
      if (!meals.length) {
        body += `<div class="${several ? "sub" : "empty"}">Nothing planned.</div>`;
        continue;
      }
      body += meals
        .map((m) => {
          const time = m.time && /^\d{1,2}:\d{2}/.test(m.time) ? timeWords(this._hass, `2000-01-01T${m.time.padStart(5, "0")}`) : m.time;
          const kids = m.kids?.length ? `<div class="sub">${esc(m.kids.join(", "))}</div>` : "";
          const tags = [m.school ? `<span class="tag muted">School</span>` : "", m.done ? `<span class="tag">Eaten</span>` : ""].join(" ");
          return `<div class="row ${m.done ? "done" : ""}">
            <div class="section"><b>${esc(m.section || "Meal")}</b>${esc(time || "")}</div>
            <div class="main"><div class="name">${esc(m.title)}</div>${m.note ? `<div class="sub">${esc(m.note)}</div>` : ""}${kids}</div>
            ${tags.trim() ? `<div class="side">${tags}</div>` : ""}</div>`;
        })
        .join("");
    }
    if (!days.length) body = `<div class="empty">Nothing planned.</div>`;
    const title = several ? "Meal plan" : "Today’s meals";
    return `${this._head(title, ICONS.meals)}${body}`;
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
    if (!c.due) return "Not scheduled";
    const day = dayWords(this._hass, c.due);
    return c.date_only ? day : `${day} ${timeWords(this._hass, c.due)}`;
  }

  _body() {
    const s = this._hass.states[this._entity()];
    const problem = this._unavailable(s, "chores");
    if (problem) return problem;
    const want = { due: ["overdue", "today"], soon: ["overdue", "today", "soon"] }[this._config.show];
    const all = (s.attributes.items || []).filter((c) => !want || want.includes(c.state));
    const max = Number(this._config.max_items) || 10;
    const canDo = ((s.attributes.supported_features || 0) & TODO_UPDATE) !== 0;
    const due = (s.attributes.items || []).filter((c) => c.state === "overdue" || c.state === "today").length;
    let body = all
      .slice(0, max)
      .map((c) => {
        const [tag, cls] = CHORE_TAG[c.state] || ["", ""];
        const sub = [this._when(c), this._config.show_assigned && c.assigned ? `${c.assigned}’s turn` : ""].filter(Boolean).join(" · ");
        const busy = this._busy.has(String(c.id));
        return `<div class="row ${busy ? "busy" : ""}">
          <div class="main"><div class="name">${esc(c.name)}</div><div class="sub">${esc(sub)}</div></div>
          ${tag ? `<span class="tag ${cls}">${esc(tag)}</span>` : ""}
          ${canDo && c.state !== "paused" ? `<button class="pill" data-act="done" data-uid="${c.id}" aria-label="Done: ${esc(c.name)}">Done</button>` : ""}
        </div>`;
      })
      .join("");
    if (all.length > max) body += `<div class="more">and ${all.length - max} more</div>`;
    if (!all.length) body = `<div class="empty">${this._config.show === "all" ? "No chores." : "Nothing due. All done."}</div>`;
    return `${this._head("Chores", ICONS.chores, due ? `${due} due` : "")}${body}`;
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
  ["basil-chores-card", BasilChoresCard, "Basil chores", "Chores due, with a Done button."],
];

if (!customElements.get("basil-card-editor")) customElements.define("basil-card-editor", BasilCardEditor);
window.customCards = window.customCards || [];
for (const [type, cls, name, description] of CARDS) {
  if (!customElements.get(type)) customElements.define(type, cls);
  if (!window.customCards.some((c) => c.type === type)) {
    window.customCards.push({ type, name, description, preview: true, documentationURL: "https://github.com/sabourinj/basil-ha" });
  }
}

console.info(`%c BASIL CARDS %c ${BASIL_CARDS_VERSION} `, "background:#2e7d32;color:#fff;font-weight:600", "background:#e5f3e6;color:#1f3d22");
