// The tabs everyone sees: overview, heating, hot water and district heating.
// Every view returns nodes built from entity states.
import { h, icon, moreInfo, num } from "./util.js";

const card = (title, ...children) => h("div", { class: "card" }, title ? h("h3", {}, title) : null, ...children);
const hint = (text) => h("p", { class: "hint" }, text);
const isParam = (item) => item.key.startsWith("param_");
const stepDigits = (step) => (String(step).split(".")[1] ?? "").length;
const hasOff = (item) => item.off !== null && item.off !== undefined;

export class Views {
  constructor(panel) {
    this.p = panel;
    this.drafts = new Map(); // entity ID -> { value, busy, error }: not written yet
  }

  get t() {
    return this.p.t;
  }

  // ── States ──────────────────────────────────────────────────────────────
  state(key) {
    return this.stateOf(this.p.items.get(key));
  }

  stateOf(item) {
    const st = item && this.p.hass.states[item.entity_id];
    return st && st.state !== "unavailable" && st.state !== "unknown" ? st : null;
  }

  value(key) {
    return num(this.state(key)?.state);
  }

  on(key) {
    return this.state(key)?.state === "on";
  }

  temp(key) {
    const value = this.value(key);
    return value === null ? "–" : `${this.p.number(value)}°`;
  }

  // Entity name without the controller and, if asked, without its group.
  name(item, short = false) {
    const st = this.p.hass.states[item.entity_id];
    let name = st?.attributes.friendly_name || item.entity_id;
    const title = `${this.p.controller.title} `;
    if (name.startsWith(title)) name = name.slice(title.length);
    const prefix = short && (this.t.prefixes[item.group] ?? []).find((p) => name.startsWith(p) && name.length > p.length);
    if (prefix) name = name.slice(prefix.length);
    return name.charAt(0).toUpperCase() + name.slice(1);
  }

  option(st, option) {
    const shown = this.p.hass.formatEntityState?.(st, option) ?? option;
    return shown !== option ? shown : this.t.optionWords[option] || option;
  }

  // A value as the controller's display shows it: OFF for a number at its off
  // value, list entries with their words.
  text(item, value) {
    const st = this.stateOf(item);
    if (!st) return "–";
    if (item.kind === "select") return this.option(st, value ?? st.state);
    if (item.kind === "number") {
      const shown = Number(value ?? st.state);
      if (hasOff(item) && shown === item.off) return this.t.offValue;
      return `${this.p.number(shown, stepDigits(item.step))}${item.unit ? ` ${item.unit}` : ""}`;
    }
    if (item.kind === "climate" || item.kind === "water_heater") {
      const target = st.attributes.temperature;
      if (target !== null && target !== undefined) return `${this.p.number(target)} °C`;
    }
    if (this.p.hass.formatEntityState) return this.p.hass.formatEntityState(st);
    const unit = st.attributes.unit_of_measurement;
    return `${st.state}${unit ? ` ${unit}` : ""}`;
  }

  textOf(key) {
    const item = this.p.items.get(key);
    return item ? this.text(item) : "–";
  }

  // Thermostat and water heater: mode and actual temperature.
  subline(item) {
    const st = this.stateOf(item);
    if (!st) return "";
    const a = st.attributes;
    const mode = item.kind === "water_heater"
      ? this.p.hass.formatEntityState?.(st) ?? st.state
      : a.preset_mode && (this.p.hass.formatEntityAttributeValue?.(st, "preset_mode") ?? a.preset_mode);
    const actual = a.current_temperature ?? null;
    return [mode, actual === null ? null : `${this.t.actual} ${this.p.number(actual)} °C`].filter(Boolean).join(" · ");
  }

  // Why the heating circuit does what it does.
  reason() {
    const a = this.state("circuit_1_thermostat")?.attributes;
    const template = this.t.reasons[a?.reason_code];
    if (!template) return a?.reason || null;
    return Object.entries(a.reason_params || {}).reduce((text, [k, v]) => text.replace(`{${k}}`, typeof v === "number" ? this.p.number(v) : v), template);
  }

  // ── Controls ────────────────────────────────────────────────────────────
  // A row with name and value; a tap opens the history.
  kv(item) {
    const st = this.stateOf(item);
    const cls = item.kind === "binary_sensor" && st ? st.state : "";
    const sub = item.kind === "climate" || item.kind === "water_heater" ? this.subline(item) : "";
    return h("button", { class: "st-kv", onclick: () => moreInfo(this.p, item.entity_id) },
      h("span", { class: "k" }, this.name(item, true), sub ? h("span", { class: "sub" }, sub) : null),
      h("span", { class: `v ${cls}` }, this.text(item)));
  }

  editRow(item) {
    const name = this.name(item, true);
    return h("div", { class: "st-kv edit" },
      h("button", { class: "k", onclick: () => moreInfo(this.p, item.entity_id) }, name),
      h("span", { class: "v" }, this.text(item)),
      h("button", { class: "icon-btn", title: `${this.t.change}: ${name}`, disabled: !this.stateOf(item), onclick: () => this.edit(item) }, icon("pencil-outline")));
  }

  stepper(item) {
    const st = this.stateOf(item);
    const label = this.name(item, true);
    const draft = this.drafts.get(item.entity_id);
    const shown = draft?.value ?? num(st?.state);
    const locked = shown === null || !!draft?.busy;
    const move = (dir) => () => {
      const value = Math.min(item.max, Math.max(item.min, shown + dir * item.step));
      this.setDraft(item, Number(value.toFixed(stepDigits(item.step))));
    };
    return [
      h("div", { class: "stepper" },
        h("button", { class: "lbl", onclick: () => moreInfo(this.p, item.entity_id) }, label),
        h("button", { class: "icon-btn", title: `${label} −`, disabled: locked || shown <= item.min, onclick: move(-1) }, icon("minus")),
        h("button", { class: `val ${draft ? "draft" : ""}`, title: `${this.t.change}: ${label}`, disabled: locked, onclick: () => this.edit(item) },
          this.text(item, shown)),
        h("button", { class: "icon-btn", title: `${label} +`, disabled: locked || shown >= item.max, onclick: move(1) }, icon("plus"))),
      this.deferred(item),
      this.draftBar(item),
    ];
  }

  segment(item) {
    const st = this.stateOf(item);
    if (!st) return h("p", { class: "hint" }, this.t.unavailable);
    const draft = this.drafts.get(item.entity_id);
    const current = draft?.value ?? st.state;
    return [
      h("div", { class: `segment ${item.options.length > 4 ? "many" : ""} ${draft?.busy ? "pending" : ""}` },
        item.options.map((option) => h("button", {
          class: option === current ? "active" : "", "aria-pressed": String(option === current), disabled: !!draft?.busy,
          onclick: () => this.setDraft(item, option),
        }, this.option(st, option)))),
      this.deferred(item),
      this.draftBar(item),
    ];
  }

  // A change that waits for the end of a calibration.
  deferred(item) {
    const value = this.stateOf(item)?.attributes.deferred_value;
    if (value === undefined || value === null) return null;
    return h("div", { class: "deferred" }, icon("timer-sand"), this.t.deferred.replace("{value}", () => this.text(item, value)));
  }

  // ── Changes: prepared by a tap, written after the user confirms ─────────
  setDraft(item, value) {
    const st = this.stateOf(item);
    const now = item.kind === "select" ? st?.state : num(st?.state);
    if (value === now) this.drafts.delete(item.entity_id);
    else this.drafts.set(item.entity_id, { value });
    this.p.update();
  }

  discardAll() {
    for (const [id, draft] of this.drafts) if (!draft.busy) this.drafts.delete(id);
  }

  draftBar(item) {
    const { t } = this;
    const draft = this.drafts.get(item.entity_id);
    if (!draft) return null;
    return h("div", { class: "draft-bar" },
      h("div", { class: "change" }, `${this.text(item)} → ${this.text(item, draft.value)}`),
      draft.error ? h("div", { class: "error" }, draft.error) : null,
      h("button", { class: "chip act primary", disabled: !!draft.busy, onclick: () => this.commit(item) },
        icon("check"), draft.busy ? t.writing : t.write),
      h("button", { class: "chip act", disabled: !!draft.busy, onclick: () => { this.drafts.delete(item.entity_id); this.p.update(); } }, t.discard),
      hint(t.confirmNote));
  }

  async commit(item) {
    const { value } = this.drafts.get(item.entity_id);
    this.drafts.set(item.entity_id, { value, busy: true });
    this.p.update();
    try {
      await this.write(item, value);
      this.drafts.delete(item.entity_id);
    } catch (err) {
      this.drafts.set(item.entity_id, { value, error: err?.message ?? String(err) });
    }
    this.p.update();
  }

  write(item, value) {
    return item.kind === "select"
      ? this.p.hass.callService("select", "select_option", { entity_id: item.entity_id, option: value })
      : this.p.hass.callService("number", "set_value", { entity_id: item.entity_id, value });
  }

  // Editor in the sheet: choose a value, then confirm it.
  edit(item) {
    const { t } = this;
    const st = this.stateOf(item);
    if (!st) return;
    const name = this.name(item);
    const { sheet, close } = this.p.openSheet(name);
    const cancel = (onclick) => h("button", { class: "chip act", onclick }, t.cancel);
    let chosen = this.drafts.get(item.entity_id)?.value ?? (item.kind === "select" ? st.state : Number(st.state));

    const confirm = (value) => {
      chosen = value;
      const error = h("div", { class: "error" });
      const back = cancel(show);
      const write = h("button", { class: "chip act primary", onclick: async () => {
        write.disabled = back.disabled = true;
        write.textContent = t.writing;
        try {
          await this.write(item, value);
          this.drafts.delete(item.entity_id);
          close();
          this.p.update();
        } catch (err) {
          error.textContent = err?.message ?? String(err);
          write.disabled = back.disabled = false;
          write.textContent = t.write;
        }
      } }, t.write);
      const question = t.confirm.replace("{name}", () => name).replace("{from}", () => this.text(item)).replace("{to}", () => this.text(item, value));
      sheet.replaceChildren(h("div", { class: "question" }, question), hint(t.confirmNote), error, h("div", { class: "actions" }, write, back));
    };

    const showOptions = () => sheet.replaceChildren(
      h("div", { class: "options" }, item.options.map((option) => h("button", {
        class: `chip act ${option === chosen ? "active" : ""}`, "aria-pressed": String(option === chosen), onclick: () => confirm(option),
      }, this.option(st, option)))),
      h("div", { class: "actions" }, cancel(close)));

    const showNumber = () => {
      const digits = stepDigits(item.step);
      const lowest = hasOff(item) ? Number((item.off + item.step).toFixed(digits)) : item.min;
      const clamp = (v) => Math.min(item.max, Math.max(lowest, v));
      const input = h("input", { type: "number", inputmode: "decimal", min: String(lowest), max: String(item.max), step: String(item.step), "aria-label": name });
      input.value = hasOff(item) && chosen === item.off ? lowest : chosen;
      const bump = (dir) => () => { input.value = clamp((Number(input.value) || 0) + dir * item.step).toFixed(digits); };
      const range = hint(`${hasOff(item) ? `${t.offValue}, ` : ""}${this.p.number(lowest, digits)} … ${this.p.number(item.max, digits)}${item.unit ? ` ${item.unit}` : ""}`);
      const next = () => {
        const v = Number(input.value);
        if (input.value === "" || !Number.isFinite(v) || v < lowest || v > item.max) range.className = "error";
        else confirm(Number(v.toFixed(digits)));
      };
      sheet.replaceChildren(
        h("div", { class: "stepper" },
          h("button", { class: "icon-btn", title: "−", onclick: bump(-1) }, icon("minus")), input,
          h("button", { class: "icon-btn", title: "+", onclick: bump(1) }, icon("plus")),
          hasOff(item) ? h("button", { class: `chip act ${chosen === item.off ? "active" : ""}`, onclick: () => confirm(item.off) }, t.offValue) : null),
        range,
        h("div", { class: "actions" }, h("button", { class: "chip act primary", onclick: next }, t.change), cancel(close)));
    };
    const show = () => (item.kind === "select" ? showOptions() : showNumber());
    show();
  }

  // ── Overview ────────────────────────────────────────────────────────────
  overview() {
    const { t } = this;
    const has = (group) => this.p.controller.groups.some((g) => g.key === group);
    const tile = (tab, ico, name, cls, big, target, badges) =>
      h("button", { class: `tile ${cls}`, onclick: () => this.p.setTab(tab) },
        h("div", { class: "top" }, icon(ico), h("span", { class: "name" }, name), icon("chevron-right")),
        h("div", { class: "temps" }, h("span", { class: "big" }, big), h("span", { class: "target" }, target)),
        h("div", { class: "badges" }, badges.filter(Boolean).map(([i, text]) => h("span", { class: "badge" }, icon(i), text))));
    const badge = (key, ico, label = "") => (this.state(key) ? [ico, `${label}${label ? " " : ""}${this.textOf(key)}`] : null);
    const pump = (key) => (this.state(key) ? [this.on(key) ? "pump" : "pump-off", this.on(key) ? t.pumpOn : t.pumpOff] : null);
    const valve = (group) =>
      this.on(`${group}_valve_opening`) ? ["valve-open", t.valveOpening] : this.on(`${group}_valve_closing`) ? ["valve-closed", t.valveClosing] : null;
    const target = (key) => (this.state(key) ? `${t.setpoint} ${this.temp(key)}` : "");
    const power = this.value("supply_power");
    return [
      this.chips(),
      h("div", { class: "grid" },
        has("supply") ? tile("supply", "home-import-outline", t.groups.supply,
          this.on("supply_return_limit_active") ? "alert" : power > 0 ? "heating" : "",
          power === null ? this.temp("supply_flow_temperature") : this.textOf("supply_power"), power === null ? t.flow : t.power, [
            power === null ? null : badge("supply_flow_temperature", "arrow-right-bottom", t.flow),
            badge("supply_return_temperature", "arrow-u-left-bottom", t.ret),
            badge("supply_flow_rate", "waves"),
          ]) : null,
        has("master") ? tile("supply", "valve", t.groups.master, "", this.temp("master_flow_temperature"), target("master_flow_target"), [
          valve("master"),
          this.on("master_dhw_priority") ? ["water-boiler", t.dhwPriority] : null,
        ]) : null,
        has("circuit_1") ? tile("heating", "radiator", t.groups.circuit_1,
          this.on("circuit_1_return_limit_active") ? "alert" : this.on("circuit_1_pump") ? "heating" : "",
          this.temp("circuit_1_flow_temperature"), target("circuit_1_flow_target"), [
            badge("circuit_1_mode", "cog-outline"),
            badge("circuit_1_comfort_setpoint", "home-thermometer-outline", t.comfort),
            pump("circuit_1_pump"),
            valve("circuit_1"),
          ]) : null,
        has("dhw") ? tile("hot_water", "water-boiler", t.groups.dhw, this.on("dhw_pump") ? "heating" : "",
          this.temp("dhw_temperature"), target("dhw_setpoint"), [badge("dhw_mode", "cog-outline"), pump("dhw_pump")]) : null),
    ];
  }

  chips() {
    const { t } = this;
    const online = [...this.p.items.values()].some((item) => this.stateOf(item));
    if (!online) return h("div", { class: "summary" }, h("span", { class: "chip bad" }, icon("lan-disconnect"), t.offline));
    const limit = ["supply_return_limit_active", "circuit_1_return_limit_active"].find((key) => this.on(key));
    return h("div", { class: "summary" },
      h("span", { class: "chip ok" }, icon("check-circle-outline"), t.online),
      this.state("outdoor_temperature")
        ? h("button", { class: "chip narrow-only", onclick: () => moreInfo(this.p, this.p.items.get("outdoor_temperature").entity_id) },
            icon("thermometer"), this.temp("outdoor_temperature"))
        : null,
      limit ? h("button", { class: "chip warn", onclick: () => moreInfo(this.p, this.p.items.get(limit).entity_id) }, icon("thermometer-alert"), t.returnLimit) : null);
  }

  // ── Groups ──────────────────────────────────────────────────────────────
  section(...cards) {
    return h("div", { class: "cards" }, ...cards);
  }

  // Cards of a group: modes, settings, live values, catalog parameters.
  group(key, { live = this.t.live, params = this.t.parameters, note = null } = {}) {
    const { t } = this;
    const items = [...this.p.items.values()].filter((item) => item.group === key);
    const own = items.filter((item) => item.writable && !isParam(item));
    const modes = own.filter((item) => item.kind === "select");
    const settings = own.filter((item) => item.kind === "number");
    const parameters = items.filter((item) => item.writable && isParam(item));
    const values = items.filter((item) => !item.writable);
    return [
      modes.length ? card(t.mode, ...modes.map((item) => this.segment(item)), note ? hint(note) : null) : null,
      settings.length ? card(t.settings, ...settings.map((item) => this.stepper(item))) : null,
      values.length ? card(live, h("div", {}, values.map((item) => this.kv(item)))) : null,
      parameters.length ? card(params, h("div", {}, parameters.map((item) => this.editRow(item)))) : null,
    ];
  }

  heating() {
    return this.section(...this.group("circuit_1", { note: this.reason() }));
  }

  hot_water() {
    return this.section(...this.group("dhw"));
  }

  supply() {
    const { groups, parameters } = this.t;
    return this.section(...["supply", "master", "general"].flatMap((key) =>
      this.group(key, { live: groups[key], params: `${groups[key]} · ${parameters}` })));
  }
}
