// Sidebar panel for ECL Comfort controllers.
// Plain ES module, no build step. Structure comes from the `ecl_modbus/get`
// websocket command, live values from entity states. Every write goes through
// a confirmation step and the matching select/number service.
// Admins also get a "Registers" tab that chooses which registers are read
// (`ecl_modbus/registers`, `ecl_modbus/set_registers`) and a "Backup" tab
// for parameter snapshots (`ecl_modbus/snapshots`, `snapshot_create`,
// `snapshot_get`, `snapshot_delete`), which only read the controller, and a
// "Mixer" tab, the mixer workshop in ecl-modbus-mixer.js (loaded on demand).

const TEXT = {
  en: {
    title: "ECL heating",
    loading: "Loading…",
    none: "No ECL controller is set up.",
    change: "Change",
    cancel: "Cancel",
    write: "Write to controller",
    confirm: "Write {name}: {from} → {to}?",
    confirmNote: "The controller stores the value; the integration reads it back to check.",
    writing: "Writing…",
    unavailable: "unavailable",
    on: "on",
    offValue: "OFF",
    optionWords: {},
    off: "off",
    tabOverview: "Overview",
    tabRegisters: "Registers",
    search: "Search: name or ID",
    activeCount: "{n} of {total} registers read",
    defaults: "Defaults",
    save: "Save and reload",
    saving: "Saving…",
    saved: "Saved. The controller was reloaded.",
    unsaved: "{n} unsaved changes",
    standard: "default",
    range: "Range",
    factory: "Factory",
    page: "manual p.",
    registersNote: "Only registers that are switched on are read from the controller and get an entity. Turning one off removes its entity.",
    nothingFound: "No register matches.",
    tabBackup: "Backup",
    tabMixer: "Mixer",
    backupNote: "A backup reads every parameter once and keeps it in Home Assistant. Nothing is written to the controller. Keep one before changing settings at the controller.",
    backupNow: "Back up now",
    backingUp: "Reading parameters…",
    backups: "Backups",
    noBackups: "No backup yet.",
    readOf: "{read} of {total} read",
    onlyChanged: "Changed since previous",
    onlyFactory: "Differs from factory",
    all: "All",
    previous: "before",
    raw: "raw",
    delete: "Delete",
    deleteConfirm: "Delete this backup?",
    notRead: "not read",
    setpoint: "Setpoint",
    actual: "Actual",
    reasons: {
      frost_protection: "Frost protection: the circuit only heats to keep it from freezing.",
      manual: "Manual mode: the controller's outputs are set by hand.",
      pump_off: "Pump off: no heat demand (summer cut-out, setback period or optimised stop).",
      dhw_priority: "Hot water priority: the circuit is held back while the tank charges.",
      return_limit: "Return limit: return {return_temp} °C has reached its limit {limit} °C.",
      flow_above: "Flow {flow} °C is {deviation} K above its target {target} °C.",
      flow_below: "Flow {flow} °C is {deviation} K below its target {target} °C.",
      heat_curve: "Following the heat curve: flow target {target} °C at {outdoor} °C outside.",
      heat_curve_no_outdoor: "Following the heat curve: flow target {target} °C.",
    },
    groups: {
      general: "General",
      supply: "District heating supply",
      master: "Master",
      circuit_1: "Heating circuit 1",
      dhw: "Hot water",
    },
  },
  de: {
    title: "ECL Heizung",
    loading: "Lade…",
    none: "Es ist kein ECL-Regler eingerichtet.",
    change: "Ändern",
    cancel: "Abbrechen",
    write: "An Regler schreiben",
    confirm: "{name} schreiben: {from} → {to}?",
    confirmNote: "Der Regler speichert den Wert; die Integration liest ihn zur Kontrolle zurück.",
    writing: "Schreibe…",
    unavailable: "nicht verfügbar",
    on: "an",
    offValue: "AUS",
    optionWords: { OFF: "AUS", ON: "EIN" },
    off: "aus",
    tabOverview: "Übersicht",
    tabRegisters: "Register",
    search: "Suchen: Name oder ID",
    activeCount: "{n} von {total} Registern werden gelesen",
    defaults: "Standard",
    save: "Speichern und neu laden",
    saving: "Speichere…",
    saved: "Gespeichert. Der Regler wurde neu geladen.",
    unsaved: "{n} ungespeicherte Änderungen",
    standard: "Standard",
    range: "Bereich",
    factory: "Werk",
    page: "Anleitung S.",
    registersNote: "Nur eingeschaltete Register werden vom Regler gelesen und bekommen eine Entität. Ausschalten entfernt die Entität.",
    nothingFound: "Kein Register gefunden.",
    tabBackup: "Sicherung",
    tabMixer: "Mischer",
    backupNote: "Eine Sicherung liest alle Parameter einmal und speichert sie in Home Assistant. Auf den Regler wird nichts geschrieben. Vor Änderungen am Regler eine Sicherung anlegen.",
    backupNow: "Jetzt sichern",
    backingUp: "Lese Parameter…",
    backups: "Sicherungen",
    noBackups: "Noch keine Sicherung.",
    readOf: "{read} von {total} gelesen",
    onlyChanged: "Geändert seit vorher",
    onlyFactory: "Abweichend von Werk",
    all: "Alle",
    previous: "vorher",
    raw: "roh",
    delete: "Löschen",
    deleteConfirm: "Diese Sicherung löschen?",
    notRead: "nicht gelesen",
    setpoint: "Soll",
    actual: "Ist",
    reasons: {
      frost_protection: "Frostschutz: Der Heizkreis heizt nur, damit nichts einfriert.",
      manual: "Handbetrieb: Die Ausgänge des Reglers werden von Hand gesetzt.",
      pump_off: "Pumpe aus: kein Wärmebedarf (Sommer-Aus, Absenkzeit oder optimierter Stopp).",
      dhw_priority: "Warmwasser-Vorrang: Der Heizkreis wird zurückgehalten, solange der Speicher lädt.",
      return_limit: "Rücklaufbegrenzung: Rücklauf {return_temp} °C hat die Grenze {limit} °C erreicht.",
      flow_above: "Vorlauf {flow} °C liegt {deviation} K über dem Soll {target} °C.",
      flow_below: "Vorlauf {flow} °C liegt {deviation} K unter dem Soll {target} °C.",
      heat_curve: "Folgt der Heizkurve: Vorlauf-Soll {target} °C bei {outdoor} °C außen.",
      heat_curve_no_outdoor: "Folgt der Heizkurve: Vorlauf-Soll {target} °C.",
    },
    groups: {
      general: "Allgemein",
      supply: "Fernwärme Bezug",
      master: "Master",
      circuit_1: "Heizkreis 1",
      dhw: "Warmwasser",
    },
  },
};

const SUMMARY_KEYS = [
  "outdoor_temperature",
  "supply_power",
  "circuit_1_flow_temperature",
  "dhw_temperature",
];

const STYLE = `
  :host {
    display: block;
    min-height: 100vh;
    background: var(--primary-background-color);
    color: var(--primary-text-color);
    font-family: var(--paper-font-body1_-_font-family, inherit);
  }
  .toolbar {
    display: flex;
    align-items: center;
    gap: 8px;
    height: var(--header-height, 56px);
    padding: 0 12px;
    padding-top: env(safe-area-inset-top);
    background: var(--app-header-background-color, var(--primary-color));
    color: var(--app-header-text-color, var(--text-primary-color));
    font-size: 20px;
    box-sizing: border-box;
  }
  .content {
    max-width: 960px;
    margin: 0 auto;
    padding: 12px;
    padding-bottom: calc(24px + env(safe-area-inset-bottom));
  }
  .controller-title {
    margin: 8px 4px 12px;
    font-size: 16px;
    color: var(--secondary-text-color);
  }
  .summary {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 8px;
    margin-bottom: 12px;
  }
  .tile, .card {
    background: var(--ha-card-background, var(--card-background-color));
    border-radius: var(--ha-card-border-radius, 12px);
    border: 1px solid var(--divider-color);
    box-shadow: var(--ha-card-box-shadow, none);
  }
  .tile {
    padding: 12px;
    cursor: pointer;
    min-height: 44px;
  }
  .tile .label { font-size: 13px; color: var(--secondary-text-color); }
  .tile .value { font-size: 24px; margin-top: 4px; }
  .cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: 12px;
    align-items: start;
  }
  .card h2 {
    margin: 0;
    padding: 12px 16px 4px;
    font-size: 16px;
    font-weight: 500;
  }
  .row {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 44px;
    padding: 0 8px 0 16px;
    border-top: 1px solid var(--divider-color);
  }
  .row:first-of-type { border-top: none; }
  .row .name {
    flex: 1;
    cursor: pointer;
    padding: 10px 0;
  }
  .row .val { text-align: right; white-space: nowrap; }
  .chip {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 12px;
    font-size: 13px;
    background: var(--secondary-background-color);
    color: var(--secondary-text-color);
  }
  .chip.on {
    background: var(--state-active-color, var(--primary-color));
    color: var(--text-primary-color);
  }
  button {
    font: inherit;
    min-height: 44px;
    min-width: 44px;
    padding: 0 14px;
    border-radius: 22px;
    border: 1px solid var(--divider-color);
    background: transparent;
    color: var(--primary-color);
    cursor: pointer;
  }
  button.primary {
    background: var(--primary-color);
    border-color: var(--primary-color);
    color: var(--text-primary-color);
  }
  button.option.selected {
    border-color: var(--primary-color);
    background: var(--secondary-background-color);
  }
  button:disabled { opacity: 0.5; cursor: default; }
  .unavailable { color: var(--disabled-text-color); }
  .backdrop {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.4);
    display: flex;
    align-items: flex-end;
    justify-content: center;
    z-index: 10;
  }
  .sheet {
    width: 100%;
    max-width: 480px;
    max-height: 85vh;
    overflow: auto;
    background: var(--card-background-color);
    color: var(--primary-text-color);
    border-radius: 16px 16px 0 0;
    padding: 16px;
    padding-bottom: calc(16px + env(safe-area-inset-bottom));
    box-sizing: border-box;
  }
  @media (min-width: 600px) {
    .backdrop { align-items: center; }
    .sheet { border-radius: 16px; }
  }
  .sheet h3 { margin: 0 0 12px; font-size: 18px; font-weight: 500; }
  .sheet .options { display: grid; gap: 8px; }
  .sheet .stepper { display: flex; align-items: center; gap: 8px; }
  .sheet input {
    flex: 1;
    min-height: 44px;
    font: inherit;
    font-size: 20px;
    text-align: center;
    border: 1px solid var(--divider-color);
    border-radius: 8px;
    background: var(--secondary-background-color);
    color: var(--primary-text-color);
  }
  .sheet .hint { font-size: 13px; color: var(--secondary-text-color); margin: 8px 0; }
  .sheet .error { color: var(--error-color); margin: 8px 0; }
  .sheet .actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 16px; }
  .tabs { display: flex; gap: 8px; margin: 4px 0 12px; }
  .tabs button.active {
    background: var(--primary-color);
    border-color: var(--primary-color);
    color: var(--text-primary-color);
  }
  .reg-tools { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 8px; }
  .reg-tools input {
    flex: 1 1 220px;
    min-height: 44px;
    font: inherit;
    padding: 0 12px;
    border: 1px solid var(--divider-color);
    border-radius: 22px;
    background: var(--card-background-color);
    color: var(--primary-text-color);
    box-sizing: border-box;
  }
  .reg-note { font-size: 13px; color: var(--secondary-text-color); margin: 0 4px 12px; }
  .reg-row {
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 44px;
    padding: 6px 16px;
    border-top: 1px solid var(--divider-color);
    cursor: pointer;
  }
  .reg-row .text { flex: 1; min-width: 0; }
  .reg-row .meta { font-size: 12px; color: var(--secondary-text-color); }
  .reg-row .badge {
    font-size: 11px;
    padding: 1px 6px;
    margin-left: 6px;
    border-radius: 8px;
    background: var(--secondary-background-color);
    color: var(--secondary-text-color);
  }
  .toggle {
    flex: none;
    position: relative;
    width: 44px;
    height: 26px;
    border-radius: 13px;
    background: var(--disabled-color, var(--divider-color));
    transition: background 0.15s;
  }
  .toggle::after {
    content: "";
    position: absolute;
    top: 3px;
    left: 3px;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    background: var(--card-background-color, #fff);
    transition: left 0.15s;
  }
  .toggle.on { background: var(--primary-color); }
  .toggle.on::after { left: 21px; }
  .savebar {
    position: sticky;
    bottom: 0;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    justify-content: flex-end;
    margin-top: 12px;
    padding: 8px 4px calc(8px + env(safe-area-inset-bottom));
    background: var(--primary-background-color);
    border-top: 1px solid var(--divider-color);
  }
  .savebar .status { flex: 1; font-size: 13px; color: var(--secondary-text-color); }
  .savebar .status.error { color: var(--error-color); }
  .row .sub { font-size: 12px; color: var(--secondary-text-color); margin-top: 2px; }
  .snap-list { display: grid; gap: 8px; margin-bottom: 12px; }
  .snap {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 44px;
    padding: 4px 8px 4px 16px;
    cursor: pointer;
  }
  .snap.selected { border-color: var(--primary-color); }
  .snap .text { flex: 1; }
  .snap .meta { font-size: 12px; color: var(--secondary-text-color); }
  .param-row {
    display: flex;
    gap: 12px;
    align-items: center;
    min-height: 44px;
    padding: 6px 16px;
    border-top: 1px solid var(--divider-color);
  }
  .param-row .text { flex: 1; min-width: 0; }
  .param-row .meta { font-size: 12px; color: var(--secondary-text-color); }
  .param-row .val { text-align: right; white-space: nowrap; }
  .param-row .val .old { font-size: 12px; color: var(--secondary-text-color); }
  .mark { color: var(--warning-color, var(--primary-color)); }
`;

class EclModbusPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._structure = null;
    this._rows = new Map(); // entity_id -> [{ el, kind }]
    this._loading = false;
    this._view = "overview";
    this._reg = null; // { entryId, registers, enabled:Set, saved:Set, filter, status }
    this._mixer = null; // MixerWorkshop, kept while the panel is shown
    this._mixerEntry = null;
  }

  disconnectedCallback() {
    if (this._mixer) this._mixer.destroy();
    this._mixer = null;
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._renderShell();
    if (this._menuButton) this._menuButton.hass = hass;
    if (!this._structure && !this._loading) this._load();
    this._updateValues();
  }

  get hass() {
    return this._hass;
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this._menuButton) this._menuButton.narrow = narrow;
  }

  _t() {
    const lang = (this._hass && this._hass.language) || "en";
    return lang.startsWith("de") ? TEXT.de : TEXT.en;
  }

  async _load() {
    this._loading = true;
    try {
      this._structure = await this._hass.callWS({ type: "ecl_modbus/get" });
    } catch (err) {
      this._structure = { controllers: [], error: String(err && err.message ? err.message : err) };
    }
    this._loading = false;
    this._renderBody();
    this._updateValues();
  }

  _renderShell() {
    const t = this._t();
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <div class="toolbar"></div>
      <div class="content"><div>${t.loading}</div></div>`;
    const toolbar = this.shadowRoot.querySelector(".toolbar");
    this._menuButton = document.createElement("ha-menu-button");
    this._menuButton.hass = this._hass;
    this._menuButton.narrow = this._narrow;
    toolbar.appendChild(this._menuButton);
    const title = document.createElement("div");
    title.textContent = t.title;
    toolbar.appendChild(title);
  }

  _isAdmin() {
    return Boolean(this._hass && this._hass.user && this._hass.user.is_admin);
  }

  _renderTabs(content) {
    if (!this._isAdmin()) return;
    const t = this._t();
    const tabs = document.createElement("div");
    tabs.className = "tabs";
    tabs.setAttribute("role", "tablist");
    const controllers = (this._structure && this._structure.controllers) || [];
    const views = [
      ["overview", t.tabOverview],
      ["registers", t.tabRegisters],
      ["backup", t.tabBackup],
    ];
    if (controllers.some((c) => (c.mixers || []).length)) views.push(["mixer", t.tabMixer]);
    for (const [view, label] of views) {
      const b = document.createElement("button");
      b.textContent = label;
      b.setAttribute("role", "tab");
      b.setAttribute("aria-selected", String(this._view === view));
      if (this._view === view) b.className = "active";
      b.addEventListener("click", () => {
        if (this._view === view) return;
        this._view = view;
        this._renderBody();
        this._updateValues();
      });
      tabs.appendChild(b);
    }
    content.appendChild(tabs);
  }

  _renderBody() {
    const t = this._t();
    const content = this.shadowRoot.querySelector(".content");
    content.replaceChildren();
    this._rows.clear();
    if (this._mixer) this._mixer.unmount();
    const controllers = (this._structure && this._structure.controllers) || [];
    if (controllers.length) this._renderTabs(content);
    if (controllers.length && this._view === "registers" && this._isAdmin()) {
      this._renderRegisters(content, controllers);
      return;
    }
    if (controllers.length && this._view === "backup" && this._isAdmin()) {
      this._renderBackup(content, controllers);
      return;
    }
    if (controllers.length && this._view === "mixer" && this._isAdmin()) {
      this._renderMixer(content, controllers);
      return;
    }
    if (!controllers.length) {
      const empty = document.createElement("div");
      empty.textContent = this._structure && this._structure.error ? this._structure.error : t.none;
      content.appendChild(empty);
      return;
    }
    for (const controller of controllers) {
      const heading = document.createElement("div");
      heading.className = "controller-title";
      heading.textContent = `${controller.title} · ${controller.application}`;
      content.appendChild(heading);

      const items = new Map();
      for (const group of controller.groups) {
        for (const item of group.items) items.set(item.key, item);
      }

      const summary = document.createElement("div");
      summary.className = "summary";
      for (const key of SUMMARY_KEYS) {
        const item = items.get(key);
        if (!item) continue;
        const tile = document.createElement("div");
        tile.className = "tile";
        const label = document.createElement("div");
        label.className = "label";
        const value = document.createElement("div");
        value.className = "value";
        tile.append(label, value);
        tile.addEventListener("click", () => this._moreInfo(item.entity_id));
        summary.appendChild(tile);
        this._track(item.entity_id, { kind: "tile", label, value, controller });
      }
      content.appendChild(summary);

      const cards = document.createElement("div");
      cards.className = "cards";
      for (const group of controller.groups) {
        const card = document.createElement("div");
        card.className = "card";
        const h2 = document.createElement("h2");
        h2.textContent = t.groups[group.key] || group.key;
        card.appendChild(h2);
        for (const item of group.items) {
          card.appendChild(this._row(item, controller));
        }
        cards.appendChild(card);
      }
      content.appendChild(cards);
    }
  }

  async _renderMixer(content, controllers) {
    const t = this._t();
    const withMixers = controllers.filter((c) => (c.mixers || []).length);
    if (!withMixers.some((c) => c.entry_id === this._mixerEntry)) {
      this._mixerEntry = withMixers[0].entry_id;
    }
    if (withMixers.length > 1) {
      const pick = document.createElement("div");
      pick.className = "tabs";
      for (const c of withMixers) {
        const b = document.createElement("button");
        b.textContent = c.title;
        if (c.entry_id === this._mixerEntry) b.className = "active";
        b.addEventListener("click", () => {
          this._mixerEntry = c.entry_id;
          this._renderBody();
        });
        pick.appendChild(b);
      }
      content.appendChild(pick);
    }
    const area = document.createElement("div");
    area.textContent = t.loading;
    content.appendChild(area);
    if (!this._mixer) {
      // Same version query as this module, so an update reloads both.
      const url = new URL(`./ecl-modbus-mixer.js${new URL(import.meta.url).search}`, import.meta.url);
      const module = await import(url.href);
      if (!this.shadowRoot.querySelector("style.mx")) {
        const style = document.createElement("style");
        style.className = "mx";
        style.textContent = module.STYLE;
        this.shadowRoot.appendChild(style);
      }
      this._mixer = this._mixer || new module.MixerWorkshop(this);
    }
    if (this._view !== "mixer" || !area.isConnected) return;
    area.replaceChildren();
    this._mixer.mount(area, withMixers.find((c) => c.entry_id === this._mixerEntry));
  }

  _renderRegisters(content, controllers) {
    const t = this._t();
    const area = document.createElement("div");
    content.appendChild(area);
    this._regArea = area;
    if (!this._reg || !controllers.some((c) => c.entry_id === this._reg.entryId)) {
      this._reg = { entryId: controllers[0].entry_id, registers: null, filter: "", status: "" };
    }
    if (controllers.length > 1) {
      const pick = document.createElement("div");
      pick.className = "tabs";
      for (const c of controllers) {
        const b = document.createElement("button");
        b.textContent = c.title;
        if (c.entry_id === this._reg.entryId) b.className = "active";
        b.addEventListener("click", () => {
          this._reg = { entryId: c.entry_id, registers: null, filter: "", status: "" };
          this._renderBody();
        });
        pick.appendChild(b);
      }
      content.insertBefore(pick, area);
    }
    if (!this._reg.registers) {
      area.textContent = t.loading;
      this._loadRegisters();
      return;
    }
    this._drawRegisters();
  }

  async _loadRegisters() {
    const reg = this._reg;
    try {
      const result = await this._hass.callWS({
        type: "ecl_modbus/registers",
        entry_id: reg.entryId,
      });
      reg.registers = result.registers;
      reg.saved = new Set(result.registers.filter((r) => r.enabled).map((r) => r.key));
      reg.enabled = new Set(reg.saved);
    } catch (err) {
      reg.registers = [];
      reg.saved = new Set();
      reg.enabled = new Set();
      reg.status = (err && err.message) || String(err);
      reg.error = true;
    }
    if (this._reg === reg && this._view === "registers") this._drawRegisters();
  }

  _drawRegisters() {
    const t = this._t();
    const reg = this._reg;
    const area = this._regArea;
    area.replaceChildren();

    const tools = document.createElement("div");
    tools.className = "reg-tools";
    const search = document.createElement("input");
    search.type = "search";
    search.placeholder = t.search;
    search.value = reg.filter;
    search.setAttribute("aria-label", t.search);
    const defaults = document.createElement("button");
    defaults.textContent = t.defaults;
    defaults.addEventListener("click", () => {
      reg.enabled = new Set(reg.registers.filter((r) => r.default).map((r) => r.key));
      reg.status = "";
      this._drawList();
      this._drawSavebar();
    });
    tools.append(search, defaults);
    const note = document.createElement("div");
    note.className = "reg-note";
    note.textContent = t.registersNote;
    const list = document.createElement("div");
    list.className = "cards";
    const savebar = document.createElement("div");
    savebar.className = "savebar";
    area.append(tools, note, list, savebar);
    this._regList = list;
    this._regSavebar = savebar;
    search.addEventListener("input", () => {
      reg.filter = search.value;
      this._drawList();
    });
    this._drawList();
    this._drawSavebar();
  }

  _drawList() {
    const t = this._t();
    const reg = this._reg;
    const list = this._regList;
    list.replaceChildren();
    const query = reg.filter.trim().toLowerCase();
    const matches = reg.registers.filter(
      (r) => !query || r.name.toLowerCase().includes(query) || String(r.pnu).includes(query)
    );
    if (!matches.length) {
      const empty = document.createElement("div");
      empty.className = "reg-note";
      empty.textContent = t.nothingFound;
      list.appendChild(empty);
      return;
    }
    const groups = new Map();
    for (const r of matches) {
      if (!groups.has(r.group)) groups.set(r.group, []);
      groups.get(r.group).push(r);
    }
    for (const [group, registers] of groups) {
      const card = document.createElement("div");
      card.className = "card";
      const h2 = document.createElement("h2");
      h2.textContent = t.groups[group] || group;
      card.appendChild(h2);
      for (const r of registers) card.appendChild(this._registerRow(r));
      list.appendChild(card);
    }
  }

  _registerRow(r) {
    const t = this._t();
    const reg = this._reg;
    const row = document.createElement("div");
    row.className = "reg-row";
    row.setAttribute("role", "switch");
    row.tabIndex = 0;
    const text = document.createElement("div");
    text.className = "text";
    const title = document.createElement("div");
    title.textContent = r.name;
    if (r.default) {
      const badge = document.createElement("span");
      badge.className = "badge";
      badge.textContent = t.standard;
      title.appendChild(badge);
    }
    const meta = document.createElement("div");
    meta.className = "meta";
    const parts = [`ID ${r.pnu}`];
    if (r.range) parts.push(`${t.range} ${r.range}${r.unit ? " " + r.unit : ""}`);
    if (r.factory) parts.push(`${t.factory} ${r.factory}`);
    if (r.page) parts.push(`${t.page} ${r.page}`);
    meta.textContent = parts.join(" · ");
    text.append(title, meta);
    const toggle = document.createElement("div");
    toggle.className = "toggle";
    row.append(text, toggle);
    const paint = () => {
      const on = reg.enabled.has(r.key);
      toggle.classList.toggle("on", on);
      row.setAttribute("aria-checked", String(on));
    };
    const flip = () => {
      if (reg.enabled.has(r.key)) reg.enabled.delete(r.key);
      else reg.enabled.add(r.key);
      reg.status = "";
      paint();
      this._drawSavebar();
    };
    row.addEventListener("click", flip);
    row.addEventListener("keydown", (ev) => {
      if (ev.key === " " || ev.key === "Enter") {
        ev.preventDefault();
        flip();
      }
    });
    paint();
    return row;
  }

  _changes() {
    const reg = this._reg;
    let n = 0;
    for (const key of reg.enabled) if (!reg.saved.has(key)) n++;
    for (const key of reg.saved) if (!reg.enabled.has(key)) n++;
    return n;
  }

  _drawSavebar() {
    const t = this._t();
    const reg = this._reg;
    const bar = this._regSavebar;
    bar.replaceChildren();
    const status = document.createElement("div");
    const changes = this._changes();
    status.className = reg.error ? "status error" : "status";
    status.textContent =
      reg.status ||
      (changes
        ? t.unsaved.replace("{n}", changes)
        : t.activeCount.replace("{n}", reg.enabled.size).replace("{total}", reg.registers.length));
    const save = document.createElement("button");
    save.className = "primary";
    save.textContent = reg.saving ? t.saving : t.save;
    save.disabled = !changes || reg.saving;
    save.addEventListener("click", () => this._saveRegisters());
    bar.append(status, save);
  }

  async _saveRegisters() {
    const t = this._t();
    const reg = this._reg;
    // Keep the order of the register map so the stored list is stable.
    const keys = reg.registers.filter((r) => reg.enabled.has(r.key)).map((r) => r.key);
    reg.saving = true;
    reg.error = false;
    reg.status = "";
    this._drawSavebar();
    try {
      await this._hass.callWS({
        type: "ecl_modbus/set_registers",
        entry_id: reg.entryId,
        registers: keys,
      });
      reg.saved = new Set(keys);
      reg.status = t.saved;
      // The overview follows the new entities.
      this._structure = await this._hass.callWS({ type: "ecl_modbus/get" });
    } catch (err) {
      reg.status = (err && err.message) || String(err);
      reg.error = true;
    }
    reg.saving = false;
    if (this._reg === reg && this._view === "registers") this._drawSavebar();
  }

  _row(item, controller) {
    const t = this._t();
    const row = document.createElement("div");
    row.className = "row";
    const nameBox = document.createElement("div");
    nameBox.className = "name";
    nameBox.addEventListener("click", () => this._moreInfo(item.entity_id));
    const name = document.createElement("div");
    nameBox.appendChild(name);
    let sub = null;
    if (item.kind === "climate" || item.kind === "water_heater") {
      sub = document.createElement("div");
      sub.className = "sub";
      nameBox.appendChild(sub);
    }
    const val = document.createElement("div");
    val.className = "val";
    row.append(nameBox, val);
    let button = null;
    if (item.writable) {
      button = document.createElement("button");
      button.textContent = t.change;
      button.addEventListener("click", () => this._openSheet(item, controller));
      row.appendChild(button);
    }
    this._track(item.entity_id, { kind: "row", item, name, sub, val, button, controller });
    return row;
  }

  _track(entityId, ref) {
    if (!this._rows.has(entityId)) this._rows.set(entityId, []);
    this._rows.get(entityId).push(ref);
  }

  _name(stateObj, controller) {
    let name = (stateObj && stateObj.attributes.friendly_name) || "";
    const prefix = `${controller.title} `;
    if (name.startsWith(prefix)) name = name.slice(prefix.length);
    return name;
  }

  _format(stateObj, state) {
    if (!stateObj) return "–";
    if (this._hass.formatEntityState) return this._hass.formatEntityState(stateObj, state);
    const unit = stateObj.attributes.unit_of_measurement;
    return `${state ?? stateObj.state}${unit ? " " + unit : ""}`;
  }

  _updateValues() {
    if (!this._hass || !this._rows.size) return;
    const t = this._t();
    for (const [entityId, refs] of this._rows) {
      const stateObj = this._hass.states[entityId];
      const unavailable = !stateObj || stateObj.state === "unavailable" || stateObj.state === "unknown";
      for (const ref of refs) {
        const name = this._name(stateObj, ref.controller) || entityId;
        if (ref.kind === "tile") {
          ref.label.textContent = name;
          ref.value.textContent = unavailable ? t.unavailable : this._format(stateObj);
          ref.value.classList.toggle("unavailable", unavailable);
          continue;
        }
        ref.name.textContent = name;
        ref.val.replaceChildren();
        if (unavailable) {
          ref.val.textContent = t.unavailable;
          ref.val.className = "val unavailable";
        } else if (ref.item.kind === "binary_sensor") {
          ref.val.className = "val";
          const chip = document.createElement("span");
          chip.className = stateObj.state === "on" ? "chip on" : "chip";
          chip.textContent = this._format(stateObj);
          ref.val.appendChild(chip);
        } else if (ref.item.kind === "climate" || ref.item.kind === "water_heater") {
          ref.val.className = "val";
          const target = stateObj.attributes.temperature;
          ref.val.textContent = target == null ? this._format(stateObj) : `${target} °C`;
        } else {
          ref.val.className = "val";
          ref.val.textContent = this._display(ref.item, stateObj);
        }
        if (ref.sub) ref.sub.textContent = unavailable ? "" : this._subline(ref.item, stateObj);
        if (ref.button) ref.button.disabled = unavailable;
      }
    }
  }

  _optionLabel(stateObj, option) {
    const shown = this._format(stateObj, option);
    if (shown !== option) return shown;
    return this._t().optionWords[option] || option;
  }

  // A value as the controller's display shows it: OFF for a number at its
  // off value, list entries with their words.
  _display(item, stateObj) {
    if (item.off !== null && item.off !== undefined && Number(stateObj.state) === item.off) {
      return this._t().offValue;
    }
    if (item.kind === "select") return this._optionLabel(stateObj, stateObj.state);
    return this._format(stateObj);
  }

  _subline(item, stateObj) {
    const t = this._t();
    const a = stateObj.attributes;
    if (item.kind === "water_heater") {
      const parts = [this._format(stateObj)];
      if (a.current_temperature != null) parts.push(`${t.actual} ${a.current_temperature} °C`);
      return parts.join(" · ");
    }
    const parts = [];
    if (a.preset_mode && this._hass.formatEntityAttributeValue) {
      parts.push(this._hass.formatEntityAttributeValue(stateObj, "preset_mode"));
    } else if (a.preset_mode) {
      parts.push(a.preset_mode);
    }
    if (a.current_temperature != null) parts.push(`${t.actual} ${a.current_temperature} °C`);
    let reason = a.reason || "";
    if (a.reason_code && t.reasons[a.reason_code]) {
      reason = t.reasons[a.reason_code];
      for (const [k, v] of Object.entries(a.reason_params || {})) reason = reason.replace(`{${k}}`, v);
    }
    return [parts.join(" · "), reason].filter(Boolean).join(" — ");
  }

  // --- Backup tab -----------------------------------------------------------

  _renderBackup(content, controllers) {
    const t = this._t();
    if (!this._bak || !controllers.some((c) => c.entry_id === this._bak.entryId)) {
      this._bak = { entryId: controllers[0].entry_id, list: null, rows: null, selected: null, filter: "changed", busy: false, status: "" };
    }
    const bak = this._bak;
    if (controllers.length > 1) {
      const pick = document.createElement("div");
      pick.className = "tabs";
      for (const c of controllers) {
        const b = document.createElement("button");
        b.textContent = c.title;
        if (c.entry_id === bak.entryId) b.className = "active";
        b.addEventListener("click", () => {
          this._bak = { entryId: c.entry_id, list: null, rows: null, selected: null, filter: "changed", busy: false, status: "" };
          this._renderBody();
        });
        pick.appendChild(b);
      }
      content.appendChild(pick);
    }
    const area = document.createElement("div");
    content.appendChild(area);
    this._bakArea = area;
    if (!bak.list) {
      area.textContent = t.loading;
      this._loadBackups();
      return;
    }
    this._drawBackup();
  }

  async _loadBackups(selectId) {
    const bak = this._bak;
    try {
      const result = await this._hass.callWS({ type: "ecl_modbus/snapshots", entry_id: bak.entryId });
      bak.list = result.snapshots;
    } catch (err) {
      bak.list = [];
      bak.status = (err && err.message) || String(err);
    }
    const id = selectId || bak.selected || (bak.list[0] && bak.list[0].id);
    if (id) await this._loadRows(id, false);
    if (this._bak === bak && this._view === "backup") this._drawBackup();
  }

  async _loadRows(id, draw = true) {
    const bak = this._bak;
    bak.selected = id;
    bak.rows = null;
    try {
      const result = await this._hass.callWS({ type: "ecl_modbus/snapshot_get", entry_id: bak.entryId, snapshot_id: id });
      bak.rows = result.rows;
    } catch (err) {
      bak.rows = [];
      bak.status = (err && err.message) || String(err);
    }
    if (draw && this._bak === bak && this._view === "backup") this._drawBackup();
  }

  _date(iso) {
    try {
      return new Date(iso).toLocaleString(this._hass.language || undefined, { dateStyle: "medium", timeStyle: "short" });
    } catch (err) {
      return iso;
    }
  }

  _drawBackup() {
    const t = this._t();
    const bak = this._bak;
    const area = this._bakArea;
    area.replaceChildren();

    const note = document.createElement("div");
    note.className = "reg-note";
    note.textContent = t.backupNote;
    const tools = document.createElement("div");
    tools.className = "reg-tools";
    const now = document.createElement("button");
    now.className = "primary";
    now.textContent = bak.busy ? t.backingUp : t.backupNow;
    now.disabled = bak.busy;
    now.addEventListener("click", async () => {
      bak.busy = true;
      bak.status = "";
      this._drawBackup();
      try {
        const result = await this._hass.callWS({ type: "ecl_modbus/snapshot_create", entry_id: bak.entryId });
        bak.busy = false;
        await this._loadBackups(result.id);
        return;
      } catch (err) {
        bak.status = (err && err.message) || String(err);
      }
      bak.busy = false;
      this._drawBackup();
    });
    tools.appendChild(now);
    if (bak.status) {
      const status = document.createElement("div");
      status.className = "error";
      status.style.color = "var(--error-color)";
      status.textContent = bak.status;
      tools.appendChild(status);
    }
    area.append(note, tools);

    if (!bak.list.length) {
      const empty = document.createElement("div");
      empty.className = "reg-note";
      empty.textContent = t.noBackups;
      area.appendChild(empty);
      return;
    }

    const list = document.createElement("div");
    list.className = "snap-list";
    for (const snap of bak.list) {
      const row = document.createElement("div");
      row.className = snap.id === bak.selected ? "card snap selected" : "card snap";
      const text = document.createElement("div");
      text.className = "text";
      const when = document.createElement("div");
      when.textContent = this._date(snap.created);
      const meta = document.createElement("div");
      meta.className = "meta";
      meta.textContent = t.readOf.replace("{read}", snap.read).replace("{total}", snap.total);
      text.append(when, meta);
      const del = document.createElement("button");
      del.textContent = t.delete;
      del.addEventListener("click", async (ev) => {
        ev.stopPropagation();
        if (!window.confirm(t.deleteConfirm)) return;
        try {
          await this._hass.callWS({ type: "ecl_modbus/snapshot_delete", entry_id: bak.entryId, snapshot_id: snap.id });
        } catch (err) {
          bak.status = (err && err.message) || String(err);
        }
        if (bak.selected === snap.id) bak.selected = null;
        await this._loadBackups();
      });
      row.append(text, del);
      row.addEventListener("click", () => this._loadRows(snap.id));
      list.appendChild(row);
    }
    area.appendChild(list);

    const filters = document.createElement("div");
    filters.className = "tabs";
    for (const [key, label] of [["changed", t.onlyChanged], ["factory", t.onlyFactory], ["all", t.all]]) {
      const b = document.createElement("button");
      b.textContent = label;
      if (bak.filter === key) b.className = "active";
      b.addEventListener("click", () => {
        bak.filter = key;
        this._drawBackup();
      });
      filters.appendChild(b);
    }
    area.appendChild(filters);

    if (!bak.rows) {
      const loading = document.createElement("div");
      loading.textContent = t.loading;
      area.appendChild(loading);
      return;
    }
    const rows = bak.rows.filter((r) =>
      bak.filter === "all" ? true : bak.filter === "changed" ? r.changed : r.factory_state === "changed"
    );
    if (!rows.length) {
      const empty = document.createElement("div");
      empty.className = "reg-note";
      empty.textContent = t.nothingFound;
      area.appendChild(empty);
      return;
    }
    const groups = new Map();
    for (const r of rows) {
      if (!groups.has(r.group)) groups.set(r.group, []);
      groups.get(r.group).push(r);
    }
    const cards = document.createElement("div");
    cards.className = "cards";
    for (const [group, items] of groups) {
      const card = document.createElement("div");
      card.className = "card";
      const h2 = document.createElement("h2");
      h2.textContent = t.groups[group] || group;
      card.appendChild(h2);
      for (const r of items) card.appendChild(this._paramRow(r));
      cards.appendChild(card);
    }
    area.appendChild(cards);
  }

  _paramRow(r) {
    const t = this._t();
    const row = document.createElement("div");
    row.className = "param-row";
    const text = document.createElement("div");
    text.className = "text";
    const title = document.createElement("div");
    title.textContent = r.name;
    const meta = document.createElement("div");
    meta.className = "meta";
    const parts = [`ID ${r.pnu}`];
    if (r.factory != null) parts.push(`${t.factory} ${r.factory}${r.unit ? " " + r.unit : ""}`);
    if (r.range) parts.push(`${t.range} ${r.range}`);
    if (r.page) parts.push(`${t.page} ${r.page}`);
    meta.textContent = parts.join(" · ");
    text.append(title, meta);
    const val = document.createElement("div");
    val.className = "val";
    const now = document.createElement("div");
    const shown = (v, off) =>
      v === null || v === undefined
        ? t.notRead
        : off
          ? t.offValue
          : typeof v === "string"
            ? t.optionWords[v] || v
            : `${v}${r.unit ? " " + r.unit : ""}`;
    now.textContent = shown(r.value, r.off);
    if (r.factory_state === "changed") now.className = "mark";
    val.appendChild(now);
    const old = document.createElement("div");
    old.className = "old";
    const bits = [];
    if (r.changed) bits.push(`${t.previous} ${shown(r.previous)}`);
    if (r.raw !== null && r.raw !== undefined) bits.push(`${t.raw} ${r.raw}`);
    old.textContent = bits.join(" · ");
    val.appendChild(old);
    row.append(text, val);
    return row;
  }

  _moreInfo(entityId) {
    this.dispatchEvent(
      new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true })
    );
  }

  _openSheet(item, controller) {
    const t = this._t();
    const stateObj = this._hass.states[item.entity_id];
    if (!stateObj) return;
    const name = this._name(stateObj, controller);
    let chosen = item.kind === "select" ? stateObj.state : Number(stateObj.state);

    const backdrop = document.createElement("div");
    backdrop.className = "backdrop";
    const sheet = document.createElement("div");
    sheet.className = "sheet";
    sheet.setAttribute("role", "dialog");
    sheet.setAttribute("aria-modal", "true");
    backdrop.appendChild(sheet);
    const close = () => backdrop.remove();
    backdrop.addEventListener("click", (ev) => {
      if (ev.target === backdrop) close();
    });

    const showEdit = () => {
      sheet.replaceChildren();
      const h3 = document.createElement("h3");
      h3.textContent = name;
      sheet.appendChild(h3);
      if (item.kind === "select") {
        const options = document.createElement("div");
        options.className = "options";
        for (const option of item.options) {
          const b = document.createElement("button");
          b.className = option === chosen ? "option selected" : "option";
          b.textContent = this._optionLabel(stateObj, option);
          b.addEventListener("click", () => {
            chosen = option;
            showConfirm();
          });
          options.appendChild(b);
        }
        sheet.appendChild(options);
      } else {
        const stepper = document.createElement("div");
        stepper.className = "stepper";
        const minus = document.createElement("button");
        minus.textContent = "−";
        const input = document.createElement("input");
        input.type = "number";
        input.inputMode = "decimal";
        input.min = item.min;
        input.max = item.max;
        input.step = item.step;
        input.value = chosen;
        const plus = document.createElement("button");
        plus.textContent = "+";
        const decimals = String(item.step).includes(".") ? String(item.step).split(".")[1].length : 0;
        const hasOff = item.off !== null && item.off !== undefined;
        const lowest = hasOff ? item.off + item.step : item.min;
        if (hasOff && chosen === item.off) input.value = lowest;
        const clamp = (v) => Math.min(item.max, Math.max(lowest, v));
        const bump = (dir) => {
          const v = clamp((Number(input.value) || 0) + dir * item.step);
          input.value = v.toFixed(decimals);
        };
        minus.addEventListener("click", () => bump(-1));
        plus.addEventListener("click", () => bump(1));
        stepper.append(minus, input, plus);
        sheet.appendChild(stepper);
        const hint = document.createElement("div");
        hint.className = "hint";
        hint.textContent = `${hasOff ? t.offValue + ", " : ""}${lowest} … ${item.max}${item.unit ? " " + item.unit : ""}`;
        if (hasOff) {
          const off = document.createElement("button");
          off.className = chosen === item.off ? "option selected" : "option";
          off.textContent = t.offValue;
          off.addEventListener("click", () => {
            chosen = item.off;
            showConfirm();
          });
          stepper.appendChild(off);
        }
        sheet.appendChild(hint);
        const actions = document.createElement("div");
        actions.className = "actions";
        const cancel = document.createElement("button");
        cancel.textContent = t.cancel;
        cancel.addEventListener("click", close);
        const next = document.createElement("button");
        next.className = "primary";
        next.textContent = t.change;
        next.addEventListener("click", () => {
          const v = Number(input.value);
          if (!Number.isFinite(v) || v < lowest || v > item.max) {
            hint.className = "error";
            return;
          }
          chosen = Number(v.toFixed(decimals));
          showConfirm();
        });
        actions.append(cancel, next);
        sheet.appendChild(actions);
        return;
      }
      const actions = document.createElement("div");
      actions.className = "actions";
      const cancel = document.createElement("button");
      cancel.textContent = t.cancel;
      cancel.addEventListener("click", close);
      actions.appendChild(cancel);
      sheet.appendChild(actions);
    };

    const showConfirm = () => {
      sheet.replaceChildren();
      const h3 = document.createElement("h3");
      const toText =
        item.kind === "select"
          ? this._optionLabel(stateObj, chosen)
          : chosen === item.off
            ? t.offValue
            : `${chosen}${item.unit ? " " + item.unit : ""}`;
      h3.textContent = t.confirm
        .replace("{name}", name)
        .replace("{from}", this._display(item, stateObj))
        .replace("{to}", toText);
      const note = document.createElement("div");
      note.className = "hint";
      note.textContent = t.confirmNote;
      const error = document.createElement("div");
      error.className = "error";
      const actions = document.createElement("div");
      actions.className = "actions";
      const back = document.createElement("button");
      back.textContent = t.cancel;
      back.addEventListener("click", showEdit);
      const write = document.createElement("button");
      write.className = "primary";
      write.textContent = t.write;
      write.addEventListener("click", async () => {
        write.disabled = true;
        back.disabled = true;
        write.textContent = t.writing;
        try {
          if (item.kind === "select") {
            await this._hass.callService("select", "select_option", {
              entity_id: item.entity_id,
              option: chosen,
            });
          } else {
            await this._hass.callService("number", "set_value", {
              entity_id: item.entity_id,
              value: chosen,
            });
          }
          close();
        } catch (err) {
          error.textContent = (err && err.message) || String(err);
          write.disabled = false;
          back.disabled = false;
          write.textContent = t.write;
        }
      });
      actions.append(back, write);
      sheet.append(h3, note, error, actions);
    };

    showEdit();
    this.shadowRoot.appendChild(backdrop);
  }
}

if (!customElements.get("ecl-modbus-panel")) {
  customElements.define("ecl-modbus-panel", EclModbusPanel);
}
