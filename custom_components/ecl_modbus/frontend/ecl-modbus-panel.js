// Sidebar panel for ECL Comfort controllers.
// Plain ES module, no build step. Structure comes from the `ecl_modbus/get`
// websocket command, live values from entity states. Every write goes through
// a confirmation step and the matching select/number service.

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
    off: "off",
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
    off: "aus",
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
`;

class EclModbusPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._structure = null;
    this._rows = new Map(); // entity_id -> [{ el, kind }]
    this._loading = false;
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

  _renderBody() {
    const t = this._t();
    const content = this.shadowRoot.querySelector(".content");
    content.replaceChildren();
    this._rows.clear();
    const controllers = (this._structure && this._structure.controllers) || [];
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

  _row(item, controller) {
    const t = this._t();
    const row = document.createElement("div");
    row.className = "row";
    const name = document.createElement("div");
    name.className = "name";
    name.addEventListener("click", () => this._moreInfo(item.entity_id));
    const val = document.createElement("div");
    val.className = "val";
    row.append(name, val);
    let button = null;
    if (item.writable) {
      button = document.createElement("button");
      button.textContent = t.change;
      button.addEventListener("click", () => this._openSheet(item, controller));
      row.appendChild(button);
    }
    this._track(item.entity_id, { kind: "row", item, name, val, button, controller });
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
        } else {
          ref.val.className = "val";
          ref.val.textContent = this._format(stateObj);
        }
        if (ref.button) ref.button.disabled = unavailable;
      }
    }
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
          b.textContent = this._format(stateObj, option);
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
        const clamp = (v) => Math.min(item.max, Math.max(item.min, v));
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
        hint.textContent = `${item.min} … ${item.max}${item.unit ? " " + item.unit : ""}`;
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
          if (!Number.isFinite(v) || v < item.min || v > item.max) {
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
          ? this._format(stateObj, chosen)
          : `${chosen}${item.unit ? " " + item.unit : ""}`;
      h3.textContent = t.confirm
        .replace("{name}", name)
        .replace("{from}", this._format(stateObj))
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
