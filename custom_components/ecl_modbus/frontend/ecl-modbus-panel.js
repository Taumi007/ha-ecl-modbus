// Sidebar panel for ECL Comfort controllers, in the look of the Vaillant panel
// (ha-vaillant-ebusd). Plain ES modules, no build step; panel.py serves them
// under a path with the version, so an update reloads all of them.
// Structure comes from the `ecl_modbus/get` websocket command, live values from
// entity states. A tap only prepares a change; it is written with the matching
// select/number service after the user confirms it.
// Admins also get the tabs "Registers" (which registers are read:
// `ecl_modbus/registers`, `set_registers`), "Backup" (parameter snapshots:
// `ecl_modbus/snapshots`, `snapshot_*`, which only read the controller) and
// "Mixer", the workshop in ecl-modbus-mixer.js (loaded on demand).
import { texts } from "./i18n.js";
import { STYLE } from "./style.js";
import { debounce, fireEvent, h, icon, moreInfo, num } from "./util.js";
import { AdminViews } from "./admin.js";
import { Views } from "./views.js";

const TABS = {
  overview: "view-grid-outline",
  heating: "radiator",
  hot_water: "water-boiler",
  supply: "home-import-outline",
  mixer: "tune-vertical",
  backup: "content-save-outline",
  registers: "format-list-checks",
};
// Tabs that own their content; state updates do not redraw them.
const ADMIN_TABS = ["mixer", "backup", "registers"];

class EclModbusPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.tab = "overview";
    this.controllers = [];
    this.controller = null;
    this.items = new Map(); // key -> item of the shown controller
    this.views = new Views(this);
    this.adminViews = new AdminViews(this);
    this.tick = debounce(() => this.update(), 200);
  }

  connectedCallback() {
    this._fit = () => {
      const vh = window.visualViewport?.height ?? window.innerHeight;
      this.style.height = `${Math.max(240, Math.floor(vh - Math.max(0, this.getBoundingClientRect().top)))}px`;
    };
    this._fit();
    requestAnimationFrame(this._fit);
    window.addEventListener("resize", this._fit);
    window.visualViewport?.addEventListener("resize", this._fit);
    if (this.shell && this.controller) this.update(true);
  }

  disconnectedCallback() {
    window.removeEventListener("resize", this._fit);
    window.visualViewport?.removeEventListener("resize", this._fit);
    this.adminViews.destroy();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    this.t = texts(hass);
    this.toggleAttribute("sidebar-hidden", hass?.dockedSidebar === "always_hidden");
    if (first) {
      this.renderShell();
      this.load();
    } else if (this.changed()) this.tick();
  }

  get hass() {
    return this._hass;
  }

  set narrow(v) {
    this.toggleAttribute("narrow", !!v);
  }

  set panel(_) {}

  set route(_) {}

  get admin() {
    return !!this._hass?.user?.is_admin;
  }

  // Only redraw when a state the panel shows has changed.
  changed() {
    if (!this.controller) return false;
    const now = [...this.items.values()].map((item) => this._hass.states[item.entity_id]);
    const before = this._seen;
    this._seen = now;
    return !before || before.length !== now.length || now.some((st, i) => st !== before[i]);
  }

  number(value, digits = 1) {
    const locale = this._hass.locale?.language ?? this._hass.language;
    return new Intl.NumberFormat(locale, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
  }

  async load(redraw = true) {
    try {
      const { controllers } = await this._hass.callWS({ type: "ecl_modbus/get" });
      this.controllers = controllers;
      this.select(controllers.find((c) => c.entry_id === this.controller?.entry_id) ?? controllers[0] ?? null);
    } catch (err) {
      if (!this.controller) this.main.replaceChildren(h("p", { class: "empty" }, err?.message ?? String(err)));
      return;
    }
    if (redraw) this.update(true);
  }

  select(controller) {
    this.controller = controller;
    this.items = new Map((controller?.groups ?? []).flatMap((g) => g.items.map((item) => [item.key, { ...item, group: g.key }])));
    this._seen = null;
  }

  renderShell() {
    const t = this.t;
    this.tabButtons = Object.fromEntries(Object.entries(TABS).map(([key, ico]) => [key,
      h("button", { class: "tab", role: "tab", title: t.tabs[key], hidden: true, onclick: () => this.setTab(key) },
        icon(ico, "ico tico"), h("span", { class: "tl" }, t.tabs[key]))]));
    this.main = h("main", {}, h("p", { class: "empty" }, t.loading));
    this.outdoor = h("button", { class: "outdoor", hidden: true, onclick: () => moreInfo(this, this.items.get("outdoor_temperature")?.entity_id) });
    this.scrim = h("div", { class: "scrim", onclick: () => this.closeSheet() });
    this.sheetTitle = h("div", { class: "grow" });
    this.sheetBody = h("div", { class: "sbody" });
    this.sheetEl = h("aside", { class: "sheet", role: "dialog", "aria-modal": "true" },
      h("div", { class: "shead" }, this.sheetTitle,
        h("button", { class: "icon-btn", title: t.close, onclick: () => this.closeSheet() }, icon("close"))),
      this.sheetBody);
    this.shadowRoot.replaceChildren(
      h("style", {}, STYLE),
      h("header", {},
        h("button", { class: "icon-btn menu-btn", title: t.menu, onclick: () => fireEvent(this, "hass-toggle-menu") }, icon("menu")),
        h("div", { class: "brand" }, icon("radiator"), h("span", {}, "ECL")),
        h("nav", { class: "tabs", role: "tablist" }, Object.values(this.tabButtons)),
        h("span", { class: "grow" }), this.outdoor),
      this.main, this.scrim, this.sheetEl);
    this.shadowRoot.addEventListener("keydown", (ev) => ev.key === "Escape" && this.closeSheet());
    this.shell = true;
  }

  tabVisible(key) {
    if (!this.controller) return false;
    if (key === "mixer" && !this.controller.mixers?.length) return false;
    return this.admin || !ADMIN_TABS.includes(key);
  }

  setTab(tab) {
    if (tab === this.tab) return;
    this.tab = tab;
    this.views.discardAll();
    this.shadowRoot.activeElement?.blur();
    this.update(true);
  }

  // `fresh`: another tab or controller, or a new structure.
  update(fresh = false) {
    if (!this.shell) return;
    for (const [key, el] of Object.entries(this.tabButtons)) el.hidden = !this.tabVisible(key);
    if (!this.controller) {
      this.main.replaceChildren(h("p", { class: "empty" }, this.t.none));
      return;
    }
    if (!this.tabVisible(this.tab)) this.tab = "overview";
    for (const [key, el] of Object.entries(this.tabButtons)) {
      el.classList.toggle("active", key === this.tab);
      el.setAttribute("aria-selected", String(key === this.tab));
    }
    const outdoor = num(this._hass.states[this.items.get("outdoor_temperature")?.entity_id]?.state);
    this.outdoor.hidden = outdoor === null;
    if (outdoor !== null) this.outdoor.replaceChildren(icon("thermometer"), `${this.number(outdoor)}°`);

    const admin = ADMIN_TABS.includes(this.tab);
    if (admin && !fresh) return;
    this.adminViews.unmount();
    const scroll = fresh ? 0 : this.main.querySelector(".view")?.scrollTop ?? 0;
    const view = h("div", { class: "view" }, this.controllerPicker());
    this.main.replaceChildren(view);
    if (admin) {
      const area = h("div", { class: "area" });
      view.append(area);
      this.adminViews[this.tab](area);
    } else view.append(...[this.views[this.tab]()].flat(Infinity).filter(Boolean));
    view.scrollTop = scroll;
  }

  controllerPicker() {
    if (this.controllers.length < 2) return null;
    return h("div", { class: "summary" }, this.controllers.map((c) => h("button", {
      class: `chip act ${c === this.controller ? "active" : ""}`,
      onclick: () => {
        this.views.discardAll();
        this.select(c);
        this.update(true);
      },
    }, c.title)));
  }

  // Open the sheet with a title; returns its empty body and a close function
  // that does nothing once another sheet has taken its place.
  openSheet(title) {
    const token = {};
    this._sheetToken = token;
    this.sheetTitle.textContent = title;
    this.sheetBody.replaceChildren();
    this.sheetBody.scrollTop = 0;
    this.sheetEl.classList.add("open");
    this.scrim.classList.add("open");
    return { sheet: this.sheetBody, close: () => this._sheetToken === token && this.closeSheet() };
  }

  closeSheet() {
    this._sheetToken = null;
    this.sheetEl.classList.remove("open");
    this.scrim.classList.remove("open");
  }
}

if (!customElements.get("ecl-modbus-panel")) customElements.define("ecl-modbus-panel", EclModbusPanel);
