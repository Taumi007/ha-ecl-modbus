// The administrators' tabs: registers, backup and the mixer workshop. They
// keep their own state and are not redrawn when entity states change.
import { h, icon } from "./util.js";

const message = (err) => err?.message ?? String(err);

function byGroup(rows) {
  const groups = new Map();
  for (const row of rows) {
    if (!groups.has(row.group)) groups.set(row.group, []);
    groups.get(row.group).push(row);
  }
  return groups;
}

export class AdminViews {
  constructor(panel) {
    this.p = panel;
    this.reg = null; // { entryId, registers, enabled: Set, saved: Set, filter, status }
    this.bak = null; // { entryId, list, rows, selected, filter, busy, status }
    this.workshop = null; // MixerWorkshop, kept while the panel is shown
  }

  get t() {
    return this.p.t;
  }

  get entryId() {
    return this.p.controller.entry_id;
  }

  ws(type, data = {}) {
    return this.p.hass.callWS({ type: `ecl_modbus/${type}`, entry_id: this.entryId, ...data });
  }

  // Leave a tab: a measurement keeps running until destroy().
  unmount() {
    this.workshop?.unmount();
  }

  destroy() {
    this.workshop?.destroy();
    this.workshop = null;
  }

  groupCards(rows, row) {
    return [...byGroup(rows)].map(([group, items]) =>
      h("div", { class: "card" }, h("h3", {}, this.t.groups[group] || group), h("div", { class: "list" }, items.map(row))));
  }

  // ── Mixer ───────────────────────────────────────────────────────────────
  async mixer(area) {
    area.textContent = this.t.loading;
    const { MixerWorkshop, STYLE } = await import("./ecl-modbus-mixer.js");
    if (!this.p.shadowRoot.querySelector("style.mx")) this.p.shadowRoot.append(h("style", { class: "mx" }, STYLE));
    // Another tab may have been opened while the module was loading.
    if (!area.isConnected) return;
    this.workshop ??= new MixerWorkshop(this.p);
    area.replaceChildren();
    this.workshop.mount(area, this.p.controller);
  }

  // ── Registers ───────────────────────────────────────────────────────────
  registers(area) {
    this.regArea = area;
    if (this.reg?.entryId !== this.entryId) this.reg = { entryId: this.entryId, registers: null, filter: "", status: "" };
    if (this.reg.registers) this.drawRegisters();
    else {
      area.textContent = this.t.loading;
      this.loadRegisters();
    }
  }

  async loadRegisters() {
    const reg = this.reg;
    try {
      reg.registers = (await this.ws("registers")).registers;
    } catch (err) {
      reg.registers = [];
      reg.status = message(err);
      reg.error = true;
    }
    reg.saved = new Set(reg.registers.filter((r) => r.enabled).map((r) => r.key));
    reg.enabled = new Set(reg.saved);
    if (this.reg === reg && this.p.tab === "registers") this.drawRegisters();
  }

  drawRegisters() {
    const { t, reg } = this;
    this.regList = h("div", { class: "cards" });
    this.regSavebar = h("div", { class: "savebar" });
    this.regArea.replaceChildren(
      h("div", { class: "tools" },
        h("input", { type: "search", placeholder: t.search, value: reg.filter, "aria-label": t.search, oninput: (e) => { reg.filter = e.target.value; this.drawList(); } }),
        h("button", { class: "chip act", onclick: () => {
          reg.enabled = new Set(reg.registers.filter((r) => r.default).map((r) => r.key));
          reg.status = "";
          this.drawList();
          this.drawSavebar();
        } }, icon("restore"), t.defaults)),
      h("p", { class: "hint" }, t.registersNote),
      this.regList, this.regSavebar);
    this.drawList();
    this.drawSavebar();
  }

  drawList() {
    const { t, reg } = this;
    const query = reg.filter.trim().toLowerCase();
    const matches = reg.registers.filter((r) => !query || r.name.toLowerCase().includes(query) || String(r.pnu).includes(query));
    if (matches.length) this.regList.replaceChildren(...this.groupCards(matches, (r) => this.registerRow(r)));
    else this.regList.replaceChildren(h("p", { class: "hint" }, t.nothingFound));
  }

  registerRow(r) {
    const { t, reg } = this;
    const toggle = h("div", { class: "toggle" });
    const paint = () => {
      const on = reg.enabled.has(r.key);
      toggle.classList.toggle("on", on);
      row.setAttribute("aria-checked", String(on));
    };
    const flip = () => {
      if (!reg.enabled.delete(r.key)) reg.enabled.add(r.key);
      reg.status = "";
      paint();
      this.drawSavebar();
    };
    const meta = [
      `ID ${r.pnu}`,
      r.range && `${t.range} ${r.range}${r.unit ? ` ${r.unit}` : ""}`,
      r.factory && `${t.factory} ${r.factory}`,
      r.page && `${t.page} ${r.page}`,
    ];
    const row = h("div", {
      class: "list-row", role: "switch", tabindex: "0", onclick: flip,
      onkeydown: (ev) => {
        if (ev.key !== " " && ev.key !== "Enter") return;
        ev.preventDefault();
        flip();
      },
    },
    h("div", { class: "text" },
      h("div", {}, r.name, r.default ? h("span", { class: "tag" }, t.standard) : null),
      h("div", { class: "meta" }, meta.filter(Boolean).join(" · "))),
    toggle);
    paint();
    return row;
  }

  drawSavebar() {
    const { t, reg } = this;
    const changes = [...reg.enabled].filter((key) => !reg.saved.has(key)).length + [...reg.saved].filter((key) => !reg.enabled.has(key)).length;
    const status = reg.status || (changes
      ? t.unsaved.replace("{n}", changes)
      : t.activeCount.replace("{n}", reg.enabled.size).replace("{total}", reg.registers.length));
    this.regSavebar.replaceChildren(
      h("div", { class: `status ${reg.error ? "error" : ""}` }, status),
      h("button", { class: "chip act primary", disabled: !changes || !!reg.saving, onclick: () => this.saveRegisters() },
        icon("content-save-outline"), reg.saving ? t.saving : t.save));
  }

  async saveRegisters() {
    const reg = this.reg;
    // Keep the order of the register map so the stored list is stable.
    const keys = reg.registers.filter((r) => reg.enabled.has(r.key)).map((r) => r.key);
    Object.assign(reg, { saving: true, error: false, status: "" });
    this.drawSavebar();
    try {
      await this.ws("set_registers", { registers: keys });
      reg.saved = new Set(keys);
      reg.status = this.t.saved;
      await this.p.load(false); // the other tabs follow the new entities
    } catch (err) {
      reg.status = err?.code === "busy" ? this.t.calibrationRunning : message(err);
      reg.error = true;
    }
    reg.saving = false;
    if (this.reg !== reg) return;
    if (this.p.tab === "registers") this.drawSavebar();
    else this.p.update(true);
  }

  // ── Backup ──────────────────────────────────────────────────────────────
  backup(area) {
    this.bakArea = area;
    if (this.bak?.entryId !== this.entryId) {
      this.bak = { entryId: this.entryId, list: null, rows: null, selected: null, filter: "changed", busy: false, status: "" };
    }
    if (this.bak.list) this.drawBackup();
    else {
      area.textContent = this.t.loading;
      this.loadBackups();
    }
  }

  redrawBackup(bak) {
    if (this.bak === bak && this.p.tab === "backup") this.drawBackup();
  }

  async loadBackups(selectId) {
    const bak = this.bak;
    try {
      bak.list = (await this.ws("snapshots", { entry_id: bak.entryId })).snapshots;
    } catch (err) {
      bak.list = [];
      bak.status = message(err);
    }
    const id = selectId || bak.selected || bak.list[0]?.id;
    if (id) await this.loadRows(bak, id);
    this.redrawBackup(bak);
  }

  async loadRows(bak, id) {
    bak.selected = id;
    bak.rows = null;
    let rows = [];
    try {
      rows = (await this.ws("snapshot_get", { entry_id: bak.entryId, snapshot_id: id })).rows;
    } catch (err) {
      bak.status = message(err);
    }
    if (bak.selected === id) bak.rows = rows; // else another one was chosen meanwhile
  }

  async createBackup() {
    const bak = this.bak;
    Object.assign(bak, { busy: true, status: "" });
    this.drawBackup();
    let id = null;
    try {
      id = (await this.ws("snapshot_create", { entry_id: bak.entryId })).id;
    } catch (err) {
      bak.status = message(err);
    }
    bak.busy = false;
    if (id && this.bak === bak) await this.loadBackups(id);
    else this.redrawBackup(bak);
  }

  async deleteBackup(id) {
    const bak = this.bak;
    if (!window.confirm(this.t.deleteConfirm)) return;
    try {
      await this.ws("snapshot_delete", { entry_id: bak.entryId, snapshot_id: id });
    } catch (err) {
      bak.status = message(err);
    }
    if (bak.selected === id) bak.selected = null;
    if (this.bak === bak) await this.loadBackups();
  }

  date(iso) {
    try {
      return new Date(iso).toLocaleString(this.p.hass.language || undefined, { dateStyle: "medium", timeStyle: "short" });
    } catch {
      return iso;
    }
  }

  drawBackup() {
    const { t, bak } = this;
    const rows = bak.rows?.filter((r) => bak.filter === "all" || (bak.filter === "changed" ? r.changed : r.factory_state === "changed"));
    this.bakArea.replaceChildren(...[
      h("p", { class: "hint" }, t.backupNote),
      h("div", { class: "tools" },
        h("button", { class: "chip act primary", disabled: bak.busy, onclick: () => this.createBackup() },
          icon("content-save-outline"), bak.busy ? t.backingUp : t.backupNow),
        h("div", { class: "error" }, bak.status)),
      !bak.list.length ? h("p", { class: "hint" }, t.noBackups) : [
        h("div", { class: "cards snaps" }, bak.list.map((snap) => h("div", { class: `card snap ${snap.id === bak.selected ? "selected" : ""}` },
          h("button", { class: "pick", "aria-pressed": String(snap.id === bak.selected), onclick: async () => {
            const loading = this.loadRows(bak, snap.id);
            this.drawBackup();
            await loading;
            this.redrawBackup(bak);
          } },
          h("div", {}, this.date(snap.created)),
          h("div", { class: "meta" }, t.readOf.replace("{read}", snap.read).replace("{total}", snap.total))),
          h("button", { class: "icon-btn", title: t.delete, onclick: () => this.deleteBackup(snap.id) }, icon("delete-outline"))))),
        h("div", { class: "tools" }, h("div", { class: "segment grow" },
          [["changed", t.onlyChanged], ["factory", t.onlyFactory], ["all", t.all]].map(([key, label]) => h("button", {
            class: key === bak.filter ? "active" : "", "aria-pressed": String(key === bak.filter),
            onclick: () => { bak.filter = key; this.drawBackup(); },
          }, label)))),
        !rows ? h("p", { class: "hint" }, t.loading)
          : rows.length ? h("div", { class: "cards" }, this.groupCards(rows, (r) => this.paramRow(r)))
            : h("p", { class: "hint" }, t.nothingFound),
      ],
    ].flat());
  }

  paramRow(r) {
    const { t } = this;
    const unit = r.unit ? ` ${r.unit}` : "";
    const shown = (v, off) => {
      if (v === null || v === undefined) return t.notRead;
      if (off) return t.offValue;
      return typeof v === "string" ? t.optionWords[v] || v : `${v}${unit}`;
    };
    const meta = [
      `ID ${r.pnu}`,
      r.factory != null && `${t.factory} ${r.factory}${unit}`,
      r.range && `${t.range} ${r.range}`,
      r.page && `${t.page} ${r.page}`,
    ];
    const old = [r.changed && `${t.previous} ${shown(r.previous)}`, r.raw != null && `${t.raw} ${r.raw}`];
    return h("div", { class: "list-row" },
      h("div", { class: "text" }, h("div", {}, r.name), h("div", { class: "meta" }, meta.filter(Boolean).join(" · "))),
      h("div", { class: "val" },
        h("div", { class: r.factory_state === "changed" ? "mark" : "" }, shown(r.value, r.off)),
        h("div", { class: "meta" }, old.filter(Boolean).join(" · "))));
  }
}
