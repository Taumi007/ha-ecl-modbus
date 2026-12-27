// Styles: only Home Assistant theme variables. The look is that of
// ha-vaillant-ebusd and ClimateMesh; the block at the end is our own.
export const STYLE = `
:host {
  --cm-bg: var(--primary-background-color);
  --cm-card: var(--card-background-color, var(--ha-card-background, #fff));
  --cm-text: var(--primary-text-color);
  --cm-sub: var(--secondary-text-color);
  --cm-div: var(--divider-color);
  --cm-accent: var(--primary-color);
  --cm-raised: color-mix(in srgb, var(--cm-card) 88%, var(--cm-text) 12%);
  --cm-hover: color-mix(in srgb, var(--cm-card) 82%, var(--cm-text) 18%);
  --cm-sel: color-mix(in srgb, var(--cm-card) 75%, var(--cm-accent) 25%);
  --cm-heat: var(--state-climate-heat-color, #ff8100);
  --cm-cool: var(--state-climate-cool-color, #2b9af9);
  --cm-ok: var(--success-color, #43a047);
  --cm-warn: var(--warning-color, #ffa600);
  --cm-bad: var(--error-color, #db4437);
  position: relative; display: flex; flex-direction: column; height: 100vh; height: 100dvh; overflow: hidden;
  background: var(--cm-bg); color: var(--cm-text);
  font-family: var(--paper-font-body1_-_font-family, Roboto, system-ui, sans-serif); font-size: 14px;
  -webkit-tap-highlight-color: transparent;
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
button { font: inherit; color: inherit; cursor: pointer; }
button:disabled { opacity: .5; cursor: default; }
button:focus-visible, input:focus-visible { outline: 2px solid var(--cm-accent); outline-offset: 1px; }
.ico { flex: none; --mdc-icon-size: 20px; display: inline-flex; }
.muted { color: var(--cm-sub); }
.small { font-size: 12px; }
.grow { flex: 1; min-width: 0; }
.empty { padding: 32px; color: var(--cm-sub); line-height: 1.5; }

header { flex: none; display: flex; align-items: center; gap: 8px; height: var(--header-height, 56px); padding: 0 8px; padding-left: max(8px, env(safe-area-inset-left));
  background: var(--app-header-background-color, var(--cm-card)); color: var(--app-header-text-color, var(--cm-text)); border-bottom: 1px solid var(--cm-div); }
.icon-btn { display: inline-flex; align-items: center; justify-content: center; width: 44px; height: 44px; border-radius: 50%; border: 0; background: transparent; flex: none; }
.icon-btn:hover { background: var(--cm-hover); }
.menu-btn { display: none; }
:host([narrow]) .menu-btn, :host([sidebar-hidden]) .menu-btn { display: inline-flex; }
.brand { display: flex; align-items: center; gap: 8px; font-size: 20px; padding-left: 8px; white-space: nowrap; }
.tabs { display: flex; align-self: stretch; margin-left: 8px; overflow-x: auto; scrollbar-width: none; }
.tabs::-webkit-scrollbar { display: none; }
.tab { flex: none; background: none; border: 0; border-bottom: 2px solid transparent; padding: 0 12px; min-width: 56px; opacity: .7; font-weight: 500; }
.tab.active { opacity: 1; border-bottom-color: currentColor; }
.tab .tico { display: none; --mdc-icon-size: 22px; }
.outdoor { display: inline-flex; align-items: center; gap: 4px; border: 0; background: none; min-height: 44px; padding: 0 12px; font-variant-numeric: tabular-nums; white-space: nowrap; }
@media (max-width: 760px) { .tab .tl { display: none; } .tab .tico { display: inline-flex; } .tab { min-width: 44px; padding: 0 9px; } }
:host([narrow]) .brand { display: none; }
:host([narrow]) header { gap: 2px; }
:host([narrow]) .tabs { margin-left: 0; flex: 1; justify-content: space-between; }
:host([narrow]) .tab { min-width: 0; flex: 1 1 0; padding: 0; }
:host([narrow]) header > .grow { display: none; }
:host([narrow]) .outdoor { padding: 0 4px; }

main { flex: 1; min-height: 0; position: relative; }
.view { position: absolute; inset: 0; overflow-y: auto; overscroll-behavior: contain; -webkit-overflow-scrolling: touch;
  padding: 16px max(16px, env(safe-area-inset-right)) calc(24px + env(safe-area-inset-bottom)) max(16px, env(safe-area-inset-left)); }
.summary { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
.chip { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 32px; padding: 0 12px; border-radius: 22px; border: 1px solid var(--cm-div); background: var(--cm-card); font-size: 13px; font-weight: 500; }
.chip.act { min-height: 44px; color: var(--cm-accent); }
.chip.heat { color: var(--cm-heat); }
.chip.cool { color: var(--cm-cool); }
.chip.ok .ico { color: var(--cm-ok); }
.chip.warn { color: var(--cm-warn); }
.chip.bad { color: var(--cm-bad); border-color: var(--cm-bad); }
.chip.active, .chip.primary { background: var(--cm-sel); color: var(--cm-accent); border-color: var(--cm-accent); }
.floor { margin-top: 16px; }
.floor > h2 { margin: 0 0 8px 4px; font-size: 13px; font-weight: 500; color: var(--cm-sub); text-transform: uppercase; letter-spacing: .6px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 12px; }
.cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(340px, 100%), 1fr)); gap: 12px; align-items: start; }
.tile, .card { position: relative; border: 1px solid var(--cm-div); border-radius: var(--ha-card-border-radius, 12px); background: var(--cm-card); }
.tile { display: flex; flex-direction: column; gap: 8px; text-align: left; padding: 12px 14px 12px 16px; min-height: 120px; overflow: hidden; }
.tile::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px; background: var(--edge, transparent); }
.tile:hover { border-color: var(--cm-sub); }
.tile.heating { --edge: var(--cm-heat); }
.tile.alert { --edge: var(--cm-bad); }
.tile .top { display: flex; align-items: center; gap: 8px; color: var(--cm-sub); }
.tile.heating .top .ico { color: var(--cm-heat); }
.tile .name { flex: 1; font-weight: 600; font-size: 15px; color: var(--cm-text); }
.tile .temps { display: flex; align-items: baseline; gap: 8px; }
.big { font-size: 28px; font-weight: 600; font-variant-numeric: tabular-nums; line-height: 1.1; }
.tile .target { color: var(--cm-sub); font-variant-numeric: tabular-nums; }
.badges { display: flex; flex-wrap: wrap; gap: 6px 12px; color: var(--cm-sub); font-size: 12px; }
.badge { display: inline-flex; align-items: center; gap: 3px; --mdc-icon-size: 16px; }
.card { display: flex; flex-direction: column; gap: 10px; padding: 14px 16px; }
.card.wide { grid-column: 1 / -1; }
.card h3 { margin: 0; font-size: 12px; font-weight: 500; color: var(--cm-sub); text-transform: uppercase; letter-spacing: .6px; }
.card .headrow { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.hint { margin: 0; font-size: 12px; line-height: 1.45; color: var(--cm-sub); }
.hint.warnline { color: var(--cm-warn); }
.st-kv { display: flex; justify-content: space-between; gap: 12px; width: 100%; padding: 6px 0; min-height: 36px; align-items: center; text-align: left; border: 0; border-bottom: 1px solid var(--cm-div); background: none; }
.st-kv:last-child { border-bottom: none; }
.st-kv .k { color: var(--cm-sub); }
.st-kv .v { font-weight: 500; text-align: right; font-variant-numeric: tabular-nums; }
.stepper { display: flex; align-items: center; gap: 8px; }
.stepper .lbl { flex: 1; min-width: 0; color: var(--cm-sub); }
.stepper .val { min-width: 78px; text-align: center; font-size: 20px; font-weight: 600; font-variant-numeric: tabular-nums; }
.stepper .val.pending { opacity: .6; }
.stepper .icon-btn { border: 1px solid var(--cm-div); background: var(--cm-raised); }
.segment { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); border: 1px solid var(--cm-div); border-radius: 12px; overflow: hidden; }
.segment.many { display: flex; flex-wrap: wrap; gap: 1px; background: var(--cm-div); }
.segment.many button { flex: 1 1 130px; }
.segment button { min-height: 44px; padding: 4px 6px; border: 0; background: var(--cm-card); font-size: 13px; font-weight: 500; line-height: 1.2; }
.segment button.active { background: var(--cm-sel); color: var(--cm-accent); }
.segment.pending { opacity: .6; }
.field { display: flex; align-items: center; justify-content: space-between; gap: 12px; color: var(--cm-sub); }
input.text { min-height: 44px; width: 150px; padding: 0 10px; border: 1px solid var(--cm-div); border-radius: 10px; background: var(--cm-bg); color: var(--cm-text); font: inherit; font-size: 16px; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; }

.scrim { position: absolute; inset: 0; background: rgba(0,0,0,.4); opacity: 0; pointer-events: none; transition: opacity .2s; z-index: 5; }
.scrim.open { opacity: 1; pointer-events: auto; }
.sheet { position: absolute; z-index: 6; top: 0; right: 0; bottom: 0; width: min(420px, 100%); display: flex; flex-direction: column; background: var(--cm-card);
  border-left: 1px solid var(--cm-div); transform: translateX(105%); visibility: hidden; transition: transform .22s ease, visibility .22s; }
.sheet.open { transform: none; visibility: visible; }
.shead { display: flex; align-items: center; gap: 8px; padding: 8px 8px 8px 16px; border-bottom: 1px solid var(--cm-div); font-size: 16px; font-weight: 600; }
.sbody { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 16px; padding: 16px 16px calc(24px + env(safe-area-inset-bottom)); }
.sbody h3 { margin: 0 0 8px; font-size: 12px; font-weight: 500; color: var(--cm-sub); text-transform: uppercase; letter-spacing: .6px; }
@media (max-width: 760px) {
  .sheet { top: auto; left: 0; width: 100%; max-height: 88%; border-left: 0; border-radius: 16px 16px 0 0; transform: translateY(105%); }
}
@media (prefers-reduced-motion: reduce) { .sheet, .scrim { transition: none; } }

/* ── ECL ─────────────────────────────────────────────────────────────── */
.narrow-only { display: none; }
:host([narrow]) .narrow-only { display: inline-flex; }
/* Up to seven tabs: the outdoor temperature moves to the overview. */
:host([narrow]) .outdoor { display: none; }
@media (hover: hover) { .chip.act:hover:not(:disabled, .primary, .active), .segment button:hover:not(.active) { background: var(--cm-hover); } }
.chip.act { text-align: center; padding: 4px 14px; }
.chip.act.primary { background: var(--cm-sel); }
.segment { flex: none; }
.segment.grow { flex: 0 1 420px; }
.segment.compact { display: inline-grid; align-self: flex-start; min-width: min(100%, 280px); }
.st-kv .v.on { color: var(--cm-heat); }
.st-kv .v.off { color: var(--cm-sub); }
.st-kv .sub { display: block; font-size: 12px; }
.st-kv.edit { padding: 0; min-height: 44px; }
.st-kv.edit .k { flex: 1; min-width: 0; min-height: 44px; padding: 6px 0; border: 0; background: none; text-align: left; }
.st-kv.edit .icon-btn { color: var(--cm-accent); margin-left: -8px; }
.stepper .lbl { border: 0; background: none; text-align: left; padding: 0; min-height: 44px; }
.stepper button.val { border: 0; background: none; min-height: 44px; padding: 0; }
.stepper .val.draft { color: var(--cm-accent); }
.draft-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 10px 12px; border-radius: 12px; border: 1px solid var(--cm-accent); background: color-mix(in srgb, var(--cm-card) 92%, var(--cm-accent) 8%); }
.draft-bar .change { flex: 1 1 100%; font-weight: 500; font-variant-numeric: tabular-nums; }
.deferred { display: flex; align-items: center; gap: 8px; color: var(--cm-warn); font-size: 13px; }
.error { color: var(--cm-bad); font-size: 13px; }
.error:empty { display: none; }
.sbody .question { font-size: 15px; line-height: 1.45; }
.sbody .options { display: grid; gap: 8px; }
.sbody .stepper input { flex: 1; min-width: 0; min-height: 44px; font: inherit; font-size: 20px; font-weight: 600; text-align: center; border: 1px solid var(--cm-div); border-radius: 10px; background: var(--cm-bg); color: var(--cm-text); }
.shead .grow { overflow-wrap: anywhere; }
.tools { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 8px; }
.tools input { flex: 1 1 220px; min-width: 0; min-height: 44px; font: inherit; font-size: 16px; padding: 0 16px; border: 1px solid var(--cm-div); border-radius: 22px; background: var(--cm-card); color: var(--cm-text); }
.view > .hint, .area > .hint { margin: 0 4px 12px; }
.list { display: flex; flex-direction: column; }
.list-row { display: flex; align-items: center; gap: 12px; min-height: 44px; padding: 6px 0; border-bottom: 1px solid var(--cm-div); }
.list-row:last-child { border-bottom: none; }
.list-row[role="switch"] { cursor: pointer; }
.list-row .text { flex: 1; min-width: 0; }
.list-row .meta { font-size: 12px; color: var(--cm-sub); }
.list-row .val { text-align: right; font-weight: 500; font-variant-numeric: tabular-nums; }
.list-row .val .meta { font-weight: 400; }
.tag { font-size: 11px; padding: 1px 6px; margin-left: 6px; border-radius: 8px; background: var(--cm-raised); color: var(--cm-sub); white-space: nowrap; }
.mark { color: var(--cm-warn); }
.toggle { flex: none; position: relative; width: 44px; height: 26px; border-radius: 13px; background: var(--cm-hover); transition: background .15s; }
.toggle::after { content: ""; position: absolute; top: 3px; left: 3px; width: 20px; height: 20px; border-radius: 50%; background: var(--cm-card); transition: left .15s; }
.toggle.on { background: var(--cm-accent); }
.toggle.on::after { left: 21px; }
.savebar { position: sticky; bottom: calc(-24px - env(safe-area-inset-bottom)); z-index: 2; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 12px -16px 0; padding: 8px 16px calc(8px + env(safe-area-inset-bottom)); background: var(--cm-bg); border-top: 1px solid var(--cm-div); }
.savebar .status { flex: 1; font-size: 13px; color: var(--cm-sub); }
.savebar .status.error { color: var(--cm-bad); }
.snaps { margin-bottom: 12px; }
.snap { flex-direction: row; align-items: center; padding: 6px 6px 6px 16px; }
.snap.selected { border-color: var(--cm-accent); background: var(--cm-sel); }
.snap .pick { flex: 1; min-width: 0; min-height: 44px; border: 0; background: none; padding: 0; text-align: left; }
.snap .meta { font-size: 12px; color: var(--cm-sub); }
@media (prefers-reduced-motion: reduce) { .toggle, .toggle::after { transition: none; } }
`;
