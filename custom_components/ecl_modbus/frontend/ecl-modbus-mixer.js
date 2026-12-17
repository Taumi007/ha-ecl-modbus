// Mixer workshop tab of the ECL panel (admins only).
// Plain ES module, loaded on demand by ecl-modbus-panel.js. Measuring mode:
// `ecl_modbus/mixer_subscribe` streams one sample per second with an analysis
// computed in core/mixer.py. Parameters: `ecl_modbus/mixer_parameters`.
// Writes go through a confirmation step and `ecl_modbus/mixer_write`, which
// backs up every parameter before it writes one. The automatic calibration
// (`mixer_calibrate`, `mixer_calibrate_abort`, `mixer_restore`) runs in Home
// Assistant (calibration.py); this tab only starts it and shows its state.

const TEXT = {
  en: {
    circuits: { circuit_1: "Heating circuit 1", master: "Master" },
    measuring: "Measuring",
    start: "Start measuring",
    stop: "Stop",
    restart: "Start over",
    running: "Measuring since {time} · {duration} · every second",
    idle: "Not measuring. The measurement reads flow, flow target and the valve relays every second and stops by itself after 60 minutes.",
    stopped: {
      limit: "Stopped after 60 minutes.",
      errors: "Stopped: the controller does not answer.",
      unloaded: "Stopped: the integration was reloaded.",
    },
    window: "Window",
    legendFlow: "Flow",
    legendTarget: "Target",
    legendZone: "Neutral zone",
    legendValve: "Valve opens / closes",
    valve: "Valve",
    open: "opens",
    close: "closes",
    deviation: "Deviation",
    quality: "Control quality",
    inZone: "In neutral zone",
    meanError: "Mean deviation",
    maxError: "Largest deviation",
    oscillation: "Oscillation",
    noOscillation: "none",
    oscillationValue: "{period} s, ±{amplitude} K",
    pulses: "Valve pulses",
    perHour: "{n}/h",
    reversals: "Direction changes",
    travel: "Valve travel",
    travelValue: "{n} % of a full stroke",
    pulseNote: "The relays are read once a second; a shorter pulse (min. pulse {ms} ms) can fall between two reads, so pulse counts are lower bounds.",
    advice: "Assessment",
    apply: "Set {name} {from} → {to}",
    adviceText: {
      no_data: "No readings yet.",
      collect_more: "Measure {minutes} more min for an assessment. Heat must be drawn (pump running) while measuring.",
      stable: "Calm: {in_zone} % of the time in the neutral zone. Nothing to do.",
      no_excitation: "No excitation: the flow stays in the neutral zone ({in_zone} %) and the valve hardly moves, so Xp and Tn cannot be judged. The automatic calibration below creates a step on purpose.",
      acceptable: "Fine: {in_zone} % in the neutral zone, no oscillation.",
      oscillating: "Oscillates: period {period} s, ±{amplitude} K. A higher Xp, and Tn at least 0.85 × the period, calm the control.",
      critical: "Critical oscillation found (Tn = 999): period {period} s at Xp {xp}. Manual p. 96: Tn = 0.85 × period, Xp = 2.2 × Xp.",
      sluggish: "Sluggish: flow stays {mean_error} K off target without oscillating. Lower Xp by about 10 % (manual p. 96).",
      valve_busy: "Busy valve: {per_hour} pulses/h although the flow is calm. A wider neutral zone spares the actuator.",
      saturated_open: "The valve opens {share} % of the time and the flow stays too cold: it is at its end stop (for example the master flow is too cold). Control parameters cannot help.",
      saturated_closed: "The valve closes {share} % of the time and the flow stays too warm: it is at its end stop. Control parameters cannot help.",
    },
    parameters: "Control parameters",
    reread: "Read again",
    reading: "Reading…",
    change: "Change",
    cancel: "Cancel",
    write: "Write to controller",
    writing: "Writing…",
    confirm: "Write {name}: {from} → {to}?",
    confirmNote: "A backup of all parameters is taken first (Backup tab). The controller stores the value; the integration reads it back to check.",
    written: "{name} is now {value}. Start the measurement over to judge the new setting.",
    params: {
      xp: ["Proportional band Xp", "K", "Higher: more stable, slower."],
      tn: ["Integration time Tn", "s", "Higher: more stable, slower."],
      runtime: ["Valve run time", "s", "Time from fully closed to fully open."],
      nz: ["Neutral zone Nz", "K", "No valve pulses while the flow is within ±Nz/2."],
      min_pulse: ["Min. pulse", "× 20 ms", "Keep as high as acceptable to spare the actuator."],
    },
    calibration: "Automatic calibration",
    calIntro: "Raises the flow target by a step, watches how the mixer follows, adjusts Xp and Tn, steps back down, watches again and adjusts again (at most two rounds). Runs in Home Assistant: the panel may be closed; a notification reports the result.",
    calStep: "Step",
    calSuggestOnly: "Suggest only (do not change Xp and Tn)",
    calStart: "Start calibration",
    calConfirm: "Start the calibration of {circuit}?",
    calConfirmPoints: [
      "A backup of all parameters is taken first.",
      "The minimum flow temperature is raised to {step} K above the current flow target, later set back to its old value.",
      "{tuning}",
      "Takes up to about 90 minutes. Heat must be drawn: it stops when the pump stops, hot water priority starts or the circuit leaves automatic mode, and then sets everything back.",
    ],
    calTuning: "Xp and Tn are adjusted after each step and keep the tuned values at the end.",
    calNoTuning: "Xp and Tn stay as they are; you get a suggestion.",
    calAbort: "Stop calibration",
    calAbortConfirm: "Stop the calibration and set the minimum flow temperature, Xp and Tn back?",
    calRestore: "Restore Xp {xp} and Tn {tn}",
    calRestoreConfirm: "Set Xp back to {xp} K and Tn to {tn} s?",
    calRestored: "The old values are back.",
    calStarted: "Started {time}",
    calApply: "Apply suggestion",
    phases: {
      prepare: "Checking and backing up parameters…",
      baseline: "Watching the flow before the first step ({seconds} s)…",
      step_up: "Step {index}: raising the minimum flow temperature to {limit} °C…",
      step_down: "Step {index}: setting the minimum flow temperature back to {limit} °C…",
      watch_up: "Step {index}: flow target now {target} °C, waiting until the flow has settled…",
      watch_down: "Step {index}: flow target now {target} °C, waiting until the flow has settled…",
      tune: "Writing new control parameters…",
      restore: "Setting values back…",
      finished: "Finished.",
    },
    directions: { up: "up", down: "down" },
    stepLine: "Step {index} {direction}: {before} → {after} °C",
    stepFigures: "dead time {dead} s · rise {rise} s · overshoot {overshoot} % · settled after {settled} s",
    stepCodes: {
      good: "good",
      limit_reached: "at the limit of the setting range",
      oscillating: "oscillates",
      overshoot_high: "overshoots strongly",
      overshoot: "overshoots",
      offset: "does not reach the target",
      slow: "slow",
    },
    applied: "set",
    suggested: "suggested",
    results: {
      converged: "Done: the circuit now follows a step calmly.",
      limit_reached: "Done: further changes would leave the setting range.",
      not_converged: "Done, but not fully calm yet. The last suggestion was not written; run the calibration again or apply it by hand.",
      suggested: "Suggestion ready; Xp and Tn were not changed.",
      good: "The current setting is good; nothing to change.",
    },
    statuses: {
      aborted: "Stopped by you. Everything was set back.",
      failed: "Stopped: {error}. Everything was set back.",
      interrupted: "Interrupted by a restart or reload. The old values were set back.",
    },
    restoreFailed: "Could not set back: {names}. Please check at the controller.",
    calErrors: {
      user: "stopped by you",
      pump_off: "the circuit pump is off (no heat demand)",
      dhw_priority: "hot water priority is active",
      mode: "the circuit is not in automatic mode",
      no_readings: "no readings from the controller",
      parameters_unreadable: "parameters could not be read",
      target_not_moved: "the flow target did not follow the raised minimum flow temperature",
      target_changed: "the flow target changed during the test (schedule, outdoor temperature or a limit)",
      above_max_limit: "the step would exceed the maximum flow temperature",
      write_failed: "writing to the controller failed",
    },
    before: "before",
    after: "after",
    tools: "Calculators",
    runtimeCalc: "Valve run time (manual p. 94)",
    seat: "Seat valve",
    ball: "Ball valve",
    stroke: "Stroke (mm)",
    speedMm: "Actuator speed (s/mm)",
    angle: "Rotation (°)",
    speedDeg: "Actuator speed (s/°)",
    result: "Result",
    seconds: "{n} s",
    current: "now {n} s",
    znCalc: "Fine tuning by critical oscillation (manual p. 96)",
    znSteps: [
      "Set Tn to 999 s.",
      "Lower Xp until the flow oscillates with a constant amplitude. Heat must be drawn meanwhile.",
      "Measure here: the period of that oscillation is the critical period.",
      "Then Tn = 0.85 × period and Xp = 2.2 × Xp. If too slow, about 10 % less Xp.",
    ],
    criticalPeriod: "Critical period (s)",
    criticalXp: "Xp at the oscillation (K)",
    fromMeasurement: "from measurement",
    loading: "Loading…",
    failed: "Error: {error}",
  },
  de: {
    circuits: { circuit_1: "Heizkreis 1", master: "Master" },
    measuring: "Messung",
    start: "Messung starten",
    stop: "Stopp",
    restart: "Neu beginnen",
    running: "Misst seit {time} · {duration} · jede Sekunde",
    idle: "Keine Messung. Die Messung liest Vorlauf, Vorlauf-Soll und die Ventilrelais jede Sekunde und endet nach 60 Minuten von selbst.",
    stopped: {
      limit: "Nach 60 Minuten beendet.",
      errors: "Abgebrochen: Der Regler antwortet nicht.",
      unloaded: "Beendet: Die Integration wurde neu geladen.",
    },
    window: "Zeitfenster",
    legendFlow: "Vorlauf",
    legendTarget: "Soll",
    legendZone: "Neutralzone",
    legendValve: "Ventil auf / zu",
    valve: "Ventil",
    open: "auf",
    close: "zu",
    deviation: "Abweichung",
    quality: "Regelgüte",
    inZone: "In der Neutralzone",
    meanError: "Mittlere Abweichung",
    maxError: "Größte Abweichung",
    oscillation: "Schwingung",
    noOscillation: "keine",
    oscillationValue: "{period} s, ±{amplitude} K",
    pulses: "Ventilimpulse",
    perHour: "{n}/h",
    reversals: "Richtungswechsel",
    travel: "Ventilweg",
    travelValue: "{n} % eines vollen Hubs",
    pulseNote: "Die Relais werden einmal pro Sekunde abgefragt; ein kürzerer Impuls (Min. Stellimpuls {ms} ms) kann zwischen zwei Abfragen liegen. Impulszahlen sind daher Mindestwerte.",
    advice: "Bewertung",
    apply: "{name} {from} → {to} setzen",
    adviceText: {
      no_data: "Noch keine Messwerte.",
      collect_more: "Noch {minutes} min messen, dann gibt es eine Bewertung. Während der Messung muss Wärme abgenommen werden (Pumpe läuft).",
      stable: "Ruhig: {in_zone} % der Zeit in der Neutralzone. Nichts zu tun.",
      no_excitation: "Keine Anregung: Der Vorlauf bleibt in der Neutralzone ({in_zone} %) und das Ventil bewegt sich kaum, so lassen sich Xp und Tn nicht beurteilen. Die automatische Kalibrierung unten erzeugt gezielt einen Sprung.",
      acceptable: "In Ordnung: {in_zone} % in der Neutralzone, keine Schwingung.",
      oscillating: "Schwingt: Periode {period} s, ±{amplitude} K. Ein höheres Xp und Tn mindestens 0,85 × Periode beruhigen die Regelung.",
      critical: "Kritische Schwingung gefunden (Tn = 999): Periode {period} s bei Xp {xp}. Handbuch S. 96: Tn = 0,85 × Periode, Xp = 2,2 × Xp.",
      sluggish: "Träge: Der Vorlauf liegt im Mittel {mean_error} K neben dem Soll, ohne zu schwingen. Xp um etwa 10 % senken (Handbuch S. 96).",
      valve_busy: "Ventil sehr aktiv: {per_hour} Impulse/h, obwohl der Vorlauf ruhig ist. Eine breitere Neutralzone schont den Antrieb.",
      saturated_open: "Das Ventil fährt {share} % der Zeit auf und der Vorlauf bleibt zu kalt: Es steht am Anschlag (z. B. Master-Vorlauf zu kalt). Regelparameter helfen hier nicht.",
      saturated_closed: "Das Ventil fährt {share} % der Zeit zu und der Vorlauf bleibt zu warm: Es steht am Anschlag. Regelparameter helfen hier nicht.",
    },
    parameters: "Regelparameter",
    reread: "Neu lesen",
    reading: "Lese…",
    change: "Ändern",
    cancel: "Abbrechen",
    write: "An Regler schreiben",
    writing: "Schreibe…",
    confirm: "{name} schreiben: {from} → {to}?",
    confirmNote: "Vorher wird automatisch eine Sicherung aller Parameter angelegt (Tab Sicherung). Der Regler speichert den Wert; die Integration liest ihn zur Kontrolle zurück.",
    written: "{name} ist jetzt {value}. Für eine Bewertung der neuen Einstellung die Messung neu beginnen.",
    params: {
      xp: ["Proportionalband Xp", "K", "Höher: stabiler, aber langsamer."],
      tn: ["Integrationszeit Tn", "s", "Höher: stabiler, aber langsamer."],
      runtime: ["M Laufzeit", "s", "Zeit von ganz zu bis ganz offen."],
      nz: ["Neutralzone Nz", "K", "Keine Ventilimpulse, solange der Vorlauf innerhalb ±Nz/2 liegt."],
      min_pulse: ["Min. Stellimpuls", "× 20 ms", "So hoch wie vertretbar, das schont den Antrieb."],
    },
    calibration: "Automatische Kalibrierung",
    calIntro: "Hebt das Vorlauf-Soll um einen Sprung an, beobachtet, wie der Mischer folgt, passt Xp und Tn an, stellt zurück, beobachtet wieder und passt ggf. nach (höchstens zwei Runden). Läuft in Home Assistant: Das Panel darf geschlossen werden, am Ende kommt eine Meldung.",
    calStep: "Sprung",
    calSuggestOnly: "Nur vorschlagen (Xp und Tn nicht ändern)",
    calStart: "Kalibrierung starten",
    calConfirm: "Kalibrierung von {circuit} starten?",
    calConfirmPoints: [
      "Zuerst wird eine Sicherung aller Parameter angelegt.",
      "Die Min. Vorlauftemperatur wird vorübergehend {step} K über das aktuelle Vorlauf-Soll gesetzt und danach auf den alten Wert zurückgestellt.",
      "{tuning}",
      "Dauer bis etwa 90 Minuten. Es muss Wärme abgenommen werden: Bei Pumpe aus, Warmwasser-Vorrang oder ohne Automatikbetrieb bricht sie ab und stellt alles zurück.",
    ],
    calTuning: "Xp und Tn werden nach jedem Sprung angepasst und behalten am Ende die neuen Werte.",
    calNoTuning: "Xp und Tn bleiben unverändert, du bekommst einen Vorschlag.",
    calAbort: "Kalibrierung abbrechen",
    calAbortConfirm: "Kalibrierung abbrechen und Min. Vorlauftemperatur, Xp und Tn zurückstellen?",
    calRestore: "Xp {xp} und Tn {tn} wiederherstellen",
    calRestoreConfirm: "Xp auf {xp} K und Tn auf {tn} s zurückstellen?",
    calRestored: "Die alten Werte sind wieder eingestellt.",
    calStarted: "Gestartet {time}",
    calApply: "Vorschlag übernehmen",
    phases: {
      prepare: "Prüfe und sichere Parameter…",
      baseline: "Beobachte den Vorlauf vor dem ersten Sprung ({seconds} s)…",
      step_up: "Sprung {index}: Min. Vorlauftemperatur auf {limit} °C…",
      step_down: "Sprung {index}: Min. Vorlauftemperatur zurück auf {limit} °C…",
      watch_up: "Sprung {index}: Vorlauf-Soll jetzt {target} °C, warte bis der Vorlauf eingeschwungen ist…",
      watch_down: "Sprung {index}: Vorlauf-Soll jetzt {target} °C, warte bis der Vorlauf eingeschwungen ist…",
      tune: "Schreibe neue Regelparameter…",
      restore: "Stelle Werte zurück…",
      finished: "Fertig.",
    },
    directions: { up: "hoch", down: "runter" },
    stepLine: "Sprung {index} {direction}: {before} → {after} °C",
    stepFigures: "Totzeit {dead} s · Anstieg {rise} s · Überschwingen {overshoot} % · ausgeregelt nach {settled} s",
    stepCodes: {
      good: "gut",
      limit_reached: "am Rand des Einstellbereichs",
      oscillating: "schwingt",
      overshoot_high: "überschwingt stark",
      overshoot: "überschwingt",
      offset: "erreicht das Soll nicht",
      slow: "träge",
    },
    applied: "gesetzt",
    suggested: "Vorschlag",
    results: {
      converged: "Fertig: Der Kreis folgt einem Sprung jetzt ruhig.",
      limit_reached: "Fertig: Weitere Änderungen lägen außerhalb des Einstellbereichs.",
      not_converged: "Fertig, aber noch nicht ganz ruhig. Der letzte Vorschlag wurde nicht geschrieben; Kalibrierung erneut starten oder von Hand übernehmen.",
      suggested: "Vorschlag fertig; Xp und Tn wurden nicht verändert.",
      good: "Die aktuelle Einstellung ist gut, nichts zu ändern.",
    },
    statuses: {
      aborted: "Von dir abgebrochen. Alles wurde zurückgestellt.",
      failed: "Abgebrochen: {error}. Alles wurde zurückgestellt.",
      interrupted: "Durch Neustart oder Neuladen unterbrochen. Die alten Werte wurden zurückgestellt.",
    },
    restoreFailed: "Konnte nicht zurückstellen: {names}. Bitte am Regler prüfen.",
    calErrors: {
      user: "von dir beendet",
      pump_off: "die Heizkreispumpe ist aus (kein Wärmebedarf)",
      dhw_priority: "Warmwasser-Vorrang ist aktiv",
      mode: "der Heizkreis ist nicht im Automatikbetrieb",
      no_readings: "keine Messwerte vom Regler",
      parameters_unreadable: "Parameter konnten nicht gelesen werden",
      target_not_moved: "das Vorlauf-Soll ist der angehobenen Min. Vorlauftemperatur nicht gefolgt",
      target_changed: "das Vorlauf-Soll hat sich während des Versuchs verändert (Zeitprogramm, Außentemperatur oder Begrenzung)",
      above_max_limit: "der Sprung würde die Max. Vorlauftemperatur überschreiten",
      write_failed: "Schreiben auf den Regler fehlgeschlagen",
    },
    before: "vorher",
    after: "nachher",
    tools: "Rechner",
    runtimeCalc: "M Laufzeit berechnen (Handbuch S. 94)",
    seat: "Sitzventil",
    ball: "Kugelventil",
    stroke: "Hub (mm)",
    speedMm: "Antriebsgeschwindigkeit (s/mm)",
    angle: "Drehwinkel (°)",
    speedDeg: "Antriebsgeschwindigkeit (s/°)",
    result: "Ergebnis",
    seconds: "{n} s",
    current: "jetzt {n} s",
    znCalc: "Feineinstellung über die kritische Schwingung (Handbuch S. 96)",
    znSteps: [
      "Tn auf 999 s stellen.",
      "Xp senken, bis der Vorlauf mit gleichbleibender Amplitude schwingt. Dabei muss Wärme abgenommen werden.",
      "Hier messen: Die Periode dieser Schwingung ist die kritische Schwingungsdauer.",
      "Dann Tn = 0,85 × Periode und Xp = 2,2 × Xp. Zu langsam: Xp um etwa 10 % senken.",
    ],
    criticalPeriod: "Kritische Schwingungsdauer (s)",
    criticalXp: "Xp bei der Schwingung (K)",
    fromMeasurement: "aus Messung",
    loading: "Lade…",
    failed: "Fehler: {error}",
  },
};

const LIMITS = {
  xp: [5, 250],
  tn: [1, 999],
  runtime: [5, 250],
  nz: [1, 9],
  min_pulse: [2, 50],
};
const PARAM_ORDER = ["xp", "tn", "runtime", "nz", "min_pulse"];
const WINDOWS = [5, 15, 30, 60];
const MAX_SAMPLES = 3700;

export const STYLE = `
  .mx-bar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }
  .mx-status { flex: 1 1 220px; font-size: 13px; color: var(--secondary-text-color); }
  .mx-card { padding: 0 0 12px; margin-bottom: 12px; }
  .mx-card .body { padding: 4px 16px 0; }
  .mx-chart { position: relative; touch-action: pan-y; user-select: none; }
  .mx-chart svg { display: block; width: 100%; overflow: visible; }
  .mx-chart text { font-size: 11px; fill: var(--secondary-text-color); }
  .mx-tip {
    position: absolute;
    pointer-events: none;
    padding: 6px 8px;
    border-radius: 8px;
    font-size: 12px;
    line-height: 1.4;
    background: var(--card-background-color);
    color: var(--primary-text-color);
    border: 1px solid var(--divider-color);
    box-shadow: var(--ha-card-box-shadow, 0 2px 6px rgba(0, 0, 0, 0.2));
    white-space: nowrap;
  }
  .mx-legend { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 12px; color: var(--secondary-text-color); margin: 6px 0 0; }
  .mx-legend span { display: inline-flex; align-items: center; gap: 6px; }
  .mx-key { display: inline-block; width: 18px; height: 10px; }
  .mx-figures { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(150px, 100%), 1fr)); gap: 8px; }
  .mx-figure { padding: 8px 0; }
  .mx-figure .label { font-size: 12px; color: var(--secondary-text-color); }
  .mx-figure .value { font-size: 18px; margin-top: 2px; }
  .mx-note { font-size: 12px; color: var(--secondary-text-color); margin-top: 8px; }
  .mx-advice { padding: 8px 0; border-top: 1px solid var(--divider-color); }
  .mx-advice:first-child { border-top: none; }
  .mx-advice .actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
  .mx-param { display: flex; align-items: center; gap: 8px; min-height: 44px; border-top: 1px solid var(--divider-color); }
  .mx-param:first-child { border-top: none; }
  .mx-param .text { flex: 1; min-width: 0; padding: 6px 0; }
  .mx-param .meta { font-size: 12px; color: var(--secondary-text-color); }
  .mx-param .val { white-space: nowrap; }
  .mx-form { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(160px, 100%), 1fr)); gap: 8px; margin: 8px 0; }
  .mx-form label { display: grid; min-width: 0; gap: 4px; font-size: 12px; color: var(--secondary-text-color); }
  .mx-form input {
    width: 100%;
    min-width: 0;
    min-height: 44px;
    font: inherit;
    font-size: 16px;
    padding: 0 12px;
    border: 1px solid var(--divider-color);
    border-radius: 8px;
    background: var(--secondary-background-color);
    color: var(--primary-text-color);
    box-sizing: border-box;
  }
  .mx-result { font-size: 18px; margin: 4px 0 8px; }
  .mx-steps { margin: 4px 0 8px; padding-left: 20px; font-size: 13px; color: var(--secondary-text-color); }
  .mx-ok { color: var(--success-color, var(--primary-color)); font-size: 13px; margin-top: 8px; }
  .mx-error { color: var(--error-color); font-size: 13px; margin-top: 8px; }
  .mx-card h3 { margin: 12px 0 4px; font-size: 14px; font-weight: 500; }
  .mx-toggle { display: flex; align-items: center; gap: 12px; min-height: 44px; cursor: pointer; font-size: 14px; }
  .mx-phase { font-size: 15px; margin: 4px 0 8px; }
  .mx-steps-list { display: grid; gap: 6px; margin: 8px 0; }
  .mx-step { padding: 6px 0; border-top: 1px solid var(--divider-color); font-size: 13px; }
  .mx-step:first-child { border-top: none; }
  .mx-step .meta { color: var(--secondary-text-color); }
  .mx-sheet-list { margin: 0 0 8px; padding-left: 20px; font-size: 13px; color: var(--secondary-text-color); }
`;

function fill(template, params) {
  return template.replace(/\{(\w+)\}/g, (_, key) =>
    params[key] === undefined || params[key] === null ? "–" : String(params[key])
  );
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

const SVG = "http://www.w3.org/2000/svg";
function svg(tag, attrs) {
  const node = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
  return node;
}

export class MixerWorkshop {
  constructor(panel) {
    this._panel = panel;
    this._entryId = null;
    this._circuit = null;
    this._unsub = null;
    this._samples = [];
    this._analysis = {};
    this._params = {};
    this._started = null;
    this._running = false;
    this._stopReason = null;
    this._marks = []; // { t, label }
    this._window = 15;
    this._message = null; // { ok, text }
    this._cal = null; // calibration state from Home Assistant
    this._calStep = 4;
    this._calSuggestOnly = false;
    this._calc = { kind: "seat", stroke: "", speedMm: "", angle: "", speedDeg: "", period: "", xpCrit: "" };
    this._root = null;
    this._resize = new ResizeObserver(() => this._drawChart());
  }

  get _hass() {
    return this._panel.hass;
  }

  _t() {
    const lang = (this._hass && this._hass.language) || "en";
    return lang.startsWith("de") ? TEXT.de : TEXT.en;
  }

  _num(value, digits = 1) {
    if (value === null || value === undefined || Number.isNaN(value)) return "–";
    const lang = (this._hass && this._hass.locale && this._hass.locale.language) || this._hass.language || "en";
    return Number(value).toLocaleString(lang, { maximumFractionDigits: digits });
  }

  // Show the workshop for `controller` in `container`.
  mount(container, controller) {
    const circuits = controller.mixers || [];
    if (this._entryId !== controller.entry_id || !circuits.includes(this._circuit)) {
      this._select(controller.entry_id, circuits[0]);
    }
    this._controller = controller;
    this._root = el("div");
    container.appendChild(this._root);
    this._render();
  }

  // Leave the tab: the measurement keeps running until destroy().
  unmount() {
    this._resize.disconnect();
    this._root = null;
  }

  destroy() {
    this.unmount();
    this._stop();
  }

  _select(entryId, circuit) {
    this._stop();
    this._entryId = entryId;
    this._circuit = circuit;
    this._samples = [];
    this._analysis = {};
    this._params = {};
    this._marks = [];
    this._stopReason = null;
    this._message = null;
    this._cal = null;
    this._readParameters();
  }

  async _readParameters() {
    const entryId = this._entryId;
    const circuit = this._circuit;
    this._paramStatus = "reading";
    this._renderParams();
    try {
      const result = await this._hass.callWS({
        type: "ecl_modbus/mixer_parameters",
        entry_id: entryId,
        circuit,
      });
      if (entryId !== this._entryId || circuit !== this._circuit) return;
      this._params = result.parameters;
      this._paramStatus = null;
      this._setCalibration(result.calibration || null);
    } catch (err) {
      this._paramStatus = { error: (err && err.message) || String(err) };
    }
    this._renderParams();
    this._renderCalc();
  }

  async _start() {
    if (this._unsub) return;
    this._stopReason = null;
    this._samples = [];
    this._analysis = {};
    this._marks = [];
    this._running = true;
    try {
      this._unsub = await this._hass.connection.subscribeMessage(
        (event) => this._onEvent(event),
        { type: "ecl_modbus/mixer_subscribe", entry_id: this._entryId, circuit: this._circuit }
      );
    } catch (err) {
      this._running = false;
      this._message = { ok: false, text: fill(this._t().failed, { error: (err && err.message) || String(err) }) };
    }
    this._render();
  }

  _stop() {
    if (this._unsub) {
      const unsub = this._unsub;
      this._unsub = null;
      unsub().catch(() => {});
    }
    this._running = false;
  }

  _onEvent(event) {
    if (event.type === "init") {
      if (event.calibration) this._setCalibration(event.calibration);
      this._samples = event.samples || [];
      this._analysis = event.analysis || {};
      this._started = event.started;
      if (event.parameters && Object.keys(event.parameters).length) this._params = event.parameters;
      this._running = true;
    } else if (event.type === "sample") {
      this._samples.push(event.sample);
      if (this._samples.length > MAX_SAMPLES) this._samples.splice(0, this._samples.length - MAX_SAMPLES);
      this._analysis = event.analysis;
    } else if (event.type === "parameters") {
      this._params = event.parameters;
      this._renderParams();
      this._renderCalc();
    } else if (event.type === "stopped") {
      this._stopReason = event.reason;
      this._stop();
      this._renderBar();
    } else if (event.type === "calibration") {
      this._setCalibration(event.calibration);
      this._drawChart();
    } else if (event.type === "error") {
      this._message = { ok: false, text: fill(this._t().failed, { error: event.message }) };
    }
    if (event.type === "init" || event.type === "sample" || event.type === "error") this._refresh();
  }

  // Cheap update on each sample: chart, status, figures and advice.
  _refresh() {
    if (!this._root) return;
    this._renderBar();
    this._drawChart();
    this._renderFigures();
    this._renderAdvice();
    this._renderCalc(true);
  }

  _render() {
    if (!this._root) return;
    const t = this._t();
    this._root.replaceChildren();
    this._resize.disconnect();

    const circuits = (this._controller && this._controller.mixers) || [];
    if (circuits.length > 1) {
      const pick = el("div", "tabs");
      for (const c of circuits) {
        const b = el("button", c === this._circuit ? "active" : "", t.circuits[c] || c);
        b.addEventListener("click", () => {
          if (c === this._circuit) return;
          this._select(this._entryId, c);
          this._render();
        });
        pick.appendChild(b);
      }
      this._root.appendChild(pick);
    }

    // Measurement card
    const card = el("div", "card mx-card");
    card.appendChild(el("h2", "", t.measuring));
    const body = el("div", "body");
    this._bar = el("div", "mx-bar");
    body.appendChild(this._bar);
    const windows = el("div", "tabs");
    windows.setAttribute("aria-label", t.window);
    for (const minutes of WINDOWS) {
      const b = el("button", minutes === this._window ? "active" : "", `${minutes} min`);
      b.addEventListener("click", () => {
        this._window = minutes;
        for (const other of windows.children) other.className = other === b ? "active" : "";
        this._drawChart();
      });
      windows.appendChild(b);
    }
    body.appendChild(windows);
    this._chart = el("div", "mx-chart");
    body.appendChild(this._chart);
    const legend = el("div", "mx-legend");
    const key = (style, label) => {
      const span = el("span");
      const swatch = el("span", "mx-key");
      swatch.style.cssText = style;
      span.append(swatch, document.createTextNode(label));
      legend.appendChild(span);
    };
    key("border-top: 2px solid var(--primary-color); height: 0;", t.legendFlow);
    key("border-top: 2px dashed var(--primary-text-color); height: 0;", t.legendTarget);
    key("background: var(--primary-color); opacity: 0.15;", t.legendZone);
    key("background: var(--secondary-text-color); width: 4px;", t.legendValve);
    body.appendChild(legend);
    card.appendChild(body);
    this._root.appendChild(card);
    this._resize.observe(this._chart);

    // Quality and advice
    const quality = el("div", "card mx-card");
    quality.appendChild(el("h2", "", t.quality));
    this._figures = el("div", "body");
    quality.appendChild(this._figures);
    this._root.appendChild(quality);

    const advice = el("div", "card mx-card");
    advice.appendChild(el("h2", "", t.advice));
    this._advice = el("div", "body");
    advice.appendChild(this._advice);
    this._root.appendChild(advice);

    // Automatic calibration
    const cal = el("div", "card mx-card");
    cal.appendChild(el("h2", "", t.calibration));
    this._calBody = el("div", "body");
    cal.appendChild(this._calBody);
    this._root.appendChild(cal);

    // Parameters
    const params = el("div", "card mx-card");
    params.appendChild(el("h2", "", t.parameters));
    this._paramsBody = el("div", "body");
    params.appendChild(this._paramsBody);
    this._root.appendChild(params);

    // Calculators
    const tools = el("div", "card mx-card");
    tools.appendChild(el("h2", "", t.tools));
    this._calcBody = el("div", "body");
    tools.appendChild(this._calcBody);
    this._root.appendChild(tools);

    this._renderBar();
    this._drawChart();
    this._renderFigures();
    this._renderAdvice();
    this._renderParams();
    this._renderCalc();
    this._renderCalibration();
  }

  _duration(seconds) {
    const m = Math.floor(seconds / 60);
    const s = Math.floor(seconds % 60);
    return `${m}:${String(s).padStart(2, "0")} min`;
  }

  _time(epoch) {
    return new Date(epoch * 1000).toLocaleTimeString(this._hass.language || undefined, {
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  _renderBar() {
    if (!this._bar) return;
    const t = this._t();
    this._bar.replaceChildren();
    const status = el("div", "mx-status");
    if (this._running) {
      const duration = this._samples.length > 1
        ? this._samples[this._samples.length - 1].t - this._samples[0].t
        : 0;
      status.textContent = fill(t.running, {
        time: this._started ? this._time(this._started) : "–",
        duration: this._duration(duration),
      });
    } else {
      status.textContent = this._stopReason ? t.stopped[this._stopReason] || t.idle : t.idle;
    }
    this._bar.appendChild(status);
    if (this._running) {
      const restart = el("button", "", t.restart);
      restart.addEventListener("click", () => {
        this._stop();
        this._start();
      });
      const stop = el("button", "", t.stop);
      stop.addEventListener("click", () => {
        this._stop();
        this._renderBar();
      });
      this._bar.append(restart, stop);
    } else {
      const start = el("button", "primary", t.start);
      start.addEventListener("click", () => this._start());
      this._bar.appendChild(start);
    }
    if (this._message) {
      const msg = el("div", this._message.ok ? "mx-ok" : "mx-error", this._message.text);
      msg.style.flexBasis = "100%";
      this._bar.appendChild(msg);
    }
  }

  _drawChart() {
    if (!this._chart || !this._root) return;
    const t = this._t();
    const width = Math.max(this._chart.clientWidth || 320, 240);
    const height = 240;
    const left = 36;
    const right = 8;
    const top = 8;
    const plotBottom = 176;
    const valveTop = 192;
    const valveMid = 210;
    const valveBottom = 228;
    this._chart.replaceChildren();
    const root = svg("svg", { width, height, viewBox: `0 0 ${width} ${height}`, role: "img" });
    root.setAttribute("aria-label", `${t.legendFlow}, ${t.legendTarget}, ${t.legendValve}`);
    this._chart.appendChild(root);

    const now = this._samples.length ? this._samples[this._samples.length - 1].t : Date.now() / 1000;
    const span = this._window * 60;
    const x0 = now - span;
    const data = this._samples.filter((s) => s.t >= x0);
    const nz = this._params.nz || this._analysis.nz || 3;
    const temps = [];
    for (const s of data) {
      if (s.flow !== null) temps.push(s.flow);
      if (s.target !== null) temps.push(s.target - nz / 2, s.target + nz / 2);
    }
    let lo = temps.length ? Math.min(...temps) : 20;
    let hi = temps.length ? Math.max(...temps) : 60;
    if (hi - lo < 4) {
      const mid = (hi + lo) / 2;
      lo = mid - 2;
      hi = mid + 2;
    }
    lo = Math.floor(lo - 0.5);
    hi = Math.ceil(hi + 0.5);
    const x = (time) => left + ((time - x0) / span) * (width - left - right);
    const y = (temp) => top + (1 - (temp - lo) / (hi - lo)) * (plotBottom - top);

    // Grid and y labels
    const step = Math.max(1, Math.ceil((hi - lo) / 4));
    for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) {
      root.appendChild(svg("line", { x1: left, x2: width - right, y1: y(v), y2: y(v), stroke: "var(--divider-color)", "stroke-width": 1 }));
      const label = svg("text", { x: left - 6, y: y(v) + 4, "text-anchor": "end" });
      label.textContent = `${v}°`;
      root.appendChild(label);
    }
    // Time labels
    const tickEvery = span / 4;
    for (let i = 0; i <= 4; i++) {
      const tt = x0 + i * tickEvery;
      const label = svg("text", { x: x(tt), y: height - 1, "text-anchor": i === 0 ? "start" : i === 4 ? "end" : "middle" });
      label.textContent = this._time(tt);
      root.appendChild(label);
    }
    // Valve strip labels and axis
    const open = svg("text", { x: left - 6, y: valveTop + 10, "text-anchor": "end" });
    open.textContent = t.open;
    const close = svg("text", { x: left - 6, y: valveBottom, "text-anchor": "end" });
    close.textContent = t.close;
    root.append(open, close);
    root.appendChild(svg("line", { x1: left, x2: width - right, y1: valveMid, y2: valveMid, stroke: "var(--divider-color)", "stroke-width": 1 }));

    if (data.length) {
      // Neutral zone band around the target
      const upper = [];
      const lower = [];
      for (const s of data) {
        if (s.target === null) continue;
        upper.push(`${x(s.t).toFixed(1)},${y(s.target + nz / 2).toFixed(1)}`);
        lower.unshift(`${x(s.t).toFixed(1)},${y(s.target - nz / 2).toFixed(1)}`);
      }
      if (upper.length > 1) {
        root.appendChild(svg("polygon", { points: [...upper, ...lower].join(" "), fill: "var(--primary-color)", "fill-opacity": 0.15 }));
      }
      const line = (key, attrs) => {
        let d = "";
        let pen = false;
        let lastX = -Infinity;
        for (const s of data) {
          if (s[key] === null) {
            pen = false;
            continue;
          }
          const px = x(s.t);
          if (pen && px - lastX < 0.5) continue; // at most one point per half pixel
          d += `${pen ? "L" : "M"}${px.toFixed(1)},${y(s[key]).toFixed(1)}`;
          pen = true;
          lastX = px;
        }
        if (d) root.appendChild(svg("path", { d, fill: "none", "stroke-linejoin": "round", "stroke-linecap": "round", ...attrs }));
      };
      line("target", { stroke: "var(--primary-text-color)", "stroke-width": 1.5, "stroke-dasharray": "5 4" });
      line("flow", { stroke: "var(--primary-color)", "stroke-width": 2 });
      // Valve pulses: one bar per second the relay was on
      const barWidth = Math.max(1, (width - left - right) / span);
      for (const s of data) {
        if (s.open) root.appendChild(svg("rect", { x: x(s.t), y: valveTop, width: barWidth, height: valveMid - valveTop - 1, fill: "var(--secondary-text-color)" }));
        if (s.close) root.appendChild(svg("rect", { x: x(s.t), y: valveMid + 1, width: barWidth, height: valveBottom - valveMid - 1, fill: "var(--secondary-text-color)" }));
      }
      // Parameter changes made here
      const marks = [...this._marks, ...((this._cal && this._cal.events) || [])].sort((a, b) => a.t - b.t);
      marks.forEach((mark, i) => {
        if (mark.t < x0) return;
        root.appendChild(svg("line", { x1: x(mark.t), x2: x(mark.t), y1: top, y2: valveBottom, stroke: "var(--secondary-text-color)", "stroke-dasharray": "2 3" }));
        // Labels of close marks are staggered so they do not overlap.
        const nearRight = x(mark.t) > width - right - 80;
        const label = svg("text", {
          x: x(mark.t) + (nearRight ? -4 : 4),
          y: top + 10 + (i % 3) * 12,
          "text-anchor": nearRight ? "end" : "start",
        });
        label.textContent = mark.label;
        root.appendChild(label);
      });
    }

    // Hover: crosshair and tooltip at the nearest sample
    const cross = svg("line", { y1: top, y2: valveBottom, stroke: "var(--secondary-text-color)", "stroke-width": 1, visibility: "hidden" });
    const dot = svg("circle", { r: 4, fill: "var(--primary-color)", stroke: "var(--card-background-color)", "stroke-width": 2, visibility: "hidden" });
    root.append(cross, dot);
    const tip = el("div", "mx-tip");
    tip.style.display = "none";
    this._chart.appendChild(tip);
    const hide = () => {
      cross.setAttribute("visibility", "hidden");
      dot.setAttribute("visibility", "hidden");
      tip.style.display = "none";
    };
    root.addEventListener("pointerleave", hide);
    root.addEventListener("pointermove", (ev) => {
      if (!data.length) return;
      const rect = root.getBoundingClientRect();
      const px = ev.clientX - rect.left;
      const time = x0 + ((px - left) / (width - left - right)) * span;
      let best = data[0];
      for (const s of data) if (Math.abs(s.t - time) < Math.abs(best.t - time)) best = s;
      const bx = x(best.t);
      cross.setAttribute("x1", bx);
      cross.setAttribute("x2", bx);
      cross.setAttribute("visibility", "visible");
      if (best.flow !== null) {
        dot.setAttribute("cx", bx);
        dot.setAttribute("cy", y(best.flow));
        dot.setAttribute("visibility", "visible");
      } else {
        dot.setAttribute("visibility", "hidden");
      }
      const dev = best.flow !== null && best.target !== null ? best.flow - best.target : null;
      const valve = best.open ? t.open : best.close ? t.close : "–";
      tip.replaceChildren(
        el("div", "", new Date(best.t * 1000).toLocaleTimeString(this._hass.language || undefined)),
        el("div", "", `${t.legendFlow}: ${this._num(best.flow)} °C`),
        el("div", "", `${t.legendTarget}: ${this._num(best.target)} °C`),
        el("div", "", `${t.deviation}: ${dev === null ? "–" : (dev > 0 ? "+" : "") + this._num(dev)} K`),
        el("div", "", `${t.valve}: ${valve}`)
      );
      tip.style.display = "block";
      const tipWidth = tip.offsetWidth;
      // Right of the crosshair, or left of it near the right edge.
      tip.style.left = `${bx + 12 + tipWidth > width ? Math.max(0, bx - tipWidth - 12) : bx + 12}px`;
      tip.style.top = "8px";
    });
  }

  _renderFigures() {
    if (!this._figures) return;
    const t = this._t();
    const a = this._analysis || {};
    this._figures.replaceChildren();
    const grid = el("div", "mx-figures");
    const figure = (label, value) => {
      const box = el("div", "mx-figure");
      box.append(el("div", "label", label), el("div", "value", value));
      grid.appendChild(box);
    };
    const signed = (v) => (v === undefined || v === null ? "–" : `${v > 0 ? "+" : ""}${this._num(v, 2)} K`);
    figure(t.inZone, a.in_zone === undefined ? "–" : `${a.in_zone} %`);
    figure(t.meanError, signed(a.mean_error));
    figure(t.maxError, a.max_error === undefined ? "–" : `${this._num(a.max_error)} K`);
    figure(
      t.oscillation,
      a.oscillation
        ? fill(t.oscillationValue, { period: this._num(a.oscillation.period, 0), amplitude: this._num(a.oscillation.amplitude) })
        : a.in_zone === undefined
          ? "–"
          : t.noOscillation
    );
    figure(
      t.pulses,
      a.open_pulses === undefined
        ? "–"
        : `${a.open_pulses} ↑ · ${a.close_pulses} ↓${a.pulses_per_hour !== null && a.pulses_per_hour !== undefined ? " · " + fill(t.perHour, { n: a.pulses_per_hour }) : ""}`
    );
    figure(t.reversals, a.reversals === undefined ? "–" : String(a.reversals));
    figure(t.travel, a.travel === undefined || a.travel === null ? "–" : fill(t.travelValue, { n: a.travel }));
    this._figures.appendChild(grid);
    const ms = this._params.min_pulse ? this._params.min_pulse * 20 : null;
    this._figures.appendChild(el("div", "mx-note", fill(t.pulseNote, { ms })));
  }

  _setCalibration(cal) {
    const wasRunning = this._cal && this._cal.status === "running";
    this._cal = cal;
    if (cal && cal.status === "running" && !this._unsub) {
      // A calibration runs: show its readings.
      this._start();
      return;
    }
    if (wasRunning && cal && cal.status !== "running") this._readParameters();
    this._renderCalibration();
  }

  _calError(error) {
    const t = this._t();
    if (!error) return "";
    return t.calErrors[error.code] || error.message || error.code;
  }

  _stepText(step) {
    const t = this._t();
    const m = step.metrics || {};
    const line = fill(t.stepLine, {
      index: step.index,
      direction: t.directions[step.direction] || step.direction,
      before: this._num(m.target_before),
      after: this._num(m.target_after),
    });
    const figures = fill(t.stepFigures, {
      dead: m.dead_time,
      rise: m.rise,
      overshoot: m.overshoot,
      settled: m.settled,
    });
    const box = el("div", "mx-step");
    box.appendChild(el("div", "", `${line}: ${t.stepCodes[step.code] || step.code}`));
    box.appendChild(el("div", "meta", figures));
    const changes = Object.entries(step.changes || {});
    if (changes.length) {
      const what = changes
        .map(([name, value]) => `${name === "xp" ? "Xp" : "Tn"} ${this._num(step[name])} → ${this._num(value)}`)
        .join(", ");
      box.appendChild(el("div", "meta", `${what} (${step.applied ? t.applied : t.suggested})`));
    }
    return box;
  }

  _renderCalibration() {
    if (!this._calBody) return;
    const t = this._t();
    const body = this._calBody;
    body.replaceChildren();
    const cal = this._cal;
    const running = cal && cal.status === "running";

    if (running) {
      if (cal.started) body.appendChild(el("div", "mx-note", fill(t.calStarted, { time: this._time(cal.started) })));
      body.appendChild(el("div", "mx-phase", fill(t.phases[cal.phase] || cal.phase, cal.phase_params || {})));
      if (cal.live && cal.live.t90 !== undefined) {
        body.appendChild(
          el("div", "mx-note", fill(t.stepFigures, {
            dead: cal.live.dead_time,
            rise: cal.live.rise,
            overshoot: cal.live.overshoot,
            settled: cal.live.settled,
          }))
        );
      }
    } else if (cal) {
      let text;
      if (cal.status === "done") text = t.results[cal.result] || cal.result;
      else text = fill(t.statuses[cal.status] || cal.status, { error: this._calError(cal.error) });
      body.appendChild(el("div", "mx-phase", text));
      if (cal.restore_failed && cal.restore_failed.length) {
        body.appendChild(el("div", "mx-error", fill(t.restoreFailed, { names: cal.restore_failed.join(", ") })));
      }
      const o = cal.original || {};
      const c = cal.current || {};
      if (cal.status === "done" && o.xp !== undefined) {
        const changed = o.xp !== c.xp || o.tn !== c.tn;
        body.appendChild(el("div", "mx-note", `Xp ${this._num(o.xp)} → ${this._num(c.xp)} K · Tn ${this._num(o.tn)} → ${this._num(c.tn)} s`));
        const actions = el("div", "mx-bar");
        if (changed && !cal.restored) {
          const restore = el("button", "", fill(t.calRestore, { xp: this._num(o.xp), tn: this._num(o.tn) }));
          restore.addEventListener("click", () => this._confirmRestore(o));
          actions.appendChild(restore);
        }
        const suggestion = Object.entries(cal.suggestion || {});
        for (const [name, value] of suggestion) {
          if (this._params[name] === value) continue;
          const apply = el("button", "", fill(t.apply, {
            name: t.params[name][0],
            from: this._paramText(name, this._params[name]),
            to: this._paramText(name, value),
          }));
          apply.addEventListener("click", () => this._confirm(name, value));
          actions.appendChild(apply);
        }
        if (actions.children.length) body.appendChild(actions);
      }
    }

    if (cal && cal.steps && cal.steps.length) {
      const list = el("div", "mx-steps-list");
      for (const step of cal.steps) list.appendChild(this._stepText(step));
      body.appendChild(list);
    }

    if (running) {
      const abort = el("button", "", t.calAbort);
      abort.addEventListener("click", () => this._confirmAbort());
      const actions = el("div", "mx-bar");
      actions.appendChild(abort);
      body.appendChild(actions);
      return;
    }

    body.appendChild(el("div", "mx-note", t.calIntro));
    const steps = el("div", "tabs");
    steps.setAttribute("aria-label", t.calStep);
    steps.style.alignItems = "center";
    steps.appendChild(el("span", "mx-note", t.calStep));
    for (const size of [3, 4, 6]) {
      const b = el("button", size === this._calStep ? "active" : "", `${size} K`);
      b.addEventListener("click", () => {
        this._calStep = size;
        this._renderCalibration();
      });
      steps.appendChild(b);
    }
    body.appendChild(steps);
    const toggle = el("div", "mx-toggle");
    toggle.setAttribute("role", "switch");
    toggle.setAttribute("aria-checked", String(this._calSuggestOnly));
    toggle.tabIndex = 0;
    const knob = el("span", this._calSuggestOnly ? "toggle on" : "toggle");
    toggle.append(knob, document.createTextNode(t.calSuggestOnly));
    const flip = () => {
      this._calSuggestOnly = !this._calSuggestOnly;
      this._renderCalibration();
    };
    toggle.addEventListener("click", flip);
    toggle.addEventListener("keydown", (ev) => {
      if (ev.key === " " || ev.key === "Enter") {
        ev.preventDefault();
        flip();
      }
    });
    body.appendChild(toggle);
    const start = el("button", "primary", t.calStart);
    start.disabled = this._params.xp === undefined || this._params.xp === null;
    start.addEventListener("click", () => this._confirmStart());
    const actions = el("div", "mx-bar");
    actions.appendChild(start);
    body.appendChild(actions);
  }

  _confirmStart() {
    const t = this._t();
    const { sheet, close } = this._sheet();
    sheet.appendChild(el("h3", "", fill(t.calConfirm, { circuit: t.circuits[this._circuit] || this._circuit })));
    const list = el("ul", "mx-sheet-list");
    for (const point of t.calConfirmPoints) {
      list.appendChild(el("li", "", fill(point, {
        step: this._calStep,
        tuning: this._calSuggestOnly ? t.calNoTuning : t.calTuning,
      })));
    }
    sheet.appendChild(list);
    const error = el("div", "error");
    const actions = el("div", "actions");
    const back = el("button", "", t.cancel);
    back.addEventListener("click", close);
    const go = el("button", "primary", t.calStart);
    go.addEventListener("click", async () => {
      go.disabled = true;
      back.disabled = true;
      try {
        const result = await this._hass.callWS({
          type: "ecl_modbus/mixer_calibrate",
          entry_id: this._entryId,
          circuit: this._circuit,
          step: this._calStep,
          suggest_only: this._calSuggestOnly,
        });
        close();
        this._setCalibration(result.calibration);
      } catch (err) {
        error.textContent = (err && err.message) || String(err);
        go.disabled = false;
        back.disabled = false;
      }
    });
    actions.append(back, go);
    sheet.append(error, actions);
  }

  _confirmAbort() {
    const t = this._t();
    const { sheet, close } = this._sheet();
    sheet.appendChild(el("h3", "", t.calAbortConfirm));
    const error = el("div", "error");
    const actions = el("div", "actions");
    const back = el("button", "", t.cancel);
    back.addEventListener("click", close);
    const stop = el("button", "primary", t.calAbort);
    stop.addEventListener("click", async () => {
      stop.disabled = true;
      try {
        await this._hass.callWS({
          type: "ecl_modbus/mixer_calibrate_abort",
          entry_id: this._entryId,
          circuit: this._circuit,
        });
        close();
      } catch (err) {
        error.textContent = (err && err.message) || String(err);
        stop.disabled = false;
      }
    });
    actions.append(back, stop);
    sheet.append(error, actions);
  }

  _confirmRestore(original) {
    const t = this._t();
    const { sheet, close } = this._sheet();
    sheet.appendChild(el("h3", "", fill(t.calRestoreConfirm, { xp: this._num(original.xp), tn: this._num(original.tn) })));
    sheet.appendChild(el("div", "hint", t.confirmNote));
    const error = el("div", "error");
    const actions = el("div", "actions");
    const back = el("button", "", t.cancel);
    back.addEventListener("click", close);
    const write = el("button", "primary", t.write);
    write.addEventListener("click", async () => {
      write.disabled = true;
      back.disabled = true;
      write.textContent = t.writing;
      try {
        const result = await this._hass.callWS({
          type: "ecl_modbus/mixer_restore",
          entry_id: this._entryId,
          circuit: this._circuit,
        });
        this._params = result.parameters;
        this._cal = { ...this._cal, restored: true };
        this._message = { ok: true, text: t.calRestored };
        close();
        this._renderBar();
        this._renderParams();
        this._renderCalibration();
      } catch (err) {
        error.textContent = (err && err.message) || String(err);
        write.disabled = false;
        back.disabled = false;
        write.textContent = t.write;
      }
    });
    actions.append(back, write);
    sheet.append(error, actions);
  }

  _paramText(name, value) {
    const t = this._t();
    if (value === null || value === undefined) return "–";
    if (name === "min_pulse") return `${value} (${value * 20} ms)`;
    return `${this._num(value)} ${t.params[name][1]}`;
  }

  _renderAdvice() {
    if (!this._advice) return;
    const t = this._t();
    this._advice.replaceChildren();
    const list = (this._analysis && this._analysis.advice) || [];
    if (!list.length) {
      this._advice.appendChild(el("div", "mx-note", this._running ? t.adviceText.no_data : t.idle));
      return;
    }
    for (const item of list) {
      const box = el("div", "mx-advice");
      const params = { ...item.params };
      if (params.mean_error !== undefined) params.mean_error = this._num(Math.abs(params.mean_error));
      if (params.amplitude !== undefined) params.amplitude = this._num(params.amplitude);
      if (params.period !== undefined) params.period = this._num(params.period, 0);
      box.appendChild(el("div", "", fill(t.adviceText[item.code] || item.code, params)));
      const names = Object.keys(item.suggest || {});
      if (names.length) {
        const actions = el("div", "actions");
        for (const name of names) {
          const b = el(
            "button",
            "",
            fill(t.apply, {
              name: t.params[name][0],
              from: this._paramText(name, this._params[name]),
              to: this._paramText(name, item.suggest[name]),
            })
          );
          b.addEventListener("click", () => this._confirm(name, item.suggest[name]));
          actions.appendChild(b);
        }
        box.appendChild(actions);
      }
      this._advice.appendChild(box);
    }
  }

  _renderParams() {
    if (!this._paramsBody) return;
    const t = this._t();
    this._paramsBody.replaceChildren();
    for (const name of PARAM_ORDER) {
      const row = el("div", "mx-param");
      const text = el("div", "text");
      text.append(el("div", "", t.params[name][0]), el("div", "meta", t.params[name][2]));
      const val = el("div", "val", this._paramText(name, this._params[name]));
      const change = el("button", "", t.change);
      change.disabled = this._params[name] === null || this._params[name] === undefined;
      change.addEventListener("click", () => this._edit(name));
      row.append(text, val, change);
      this._paramsBody.appendChild(row);
    }
    const actions = el("div", "mx-bar");
    actions.style.marginTop = "8px";
    const reread = el("button", "", this._paramStatus === "reading" ? t.reading : t.reread);
    reread.disabled = this._paramStatus === "reading";
    reread.addEventListener("click", () => this._readParameters());
    actions.appendChild(reread);
    this._paramsBody.appendChild(actions);
    if (this._paramStatus && this._paramStatus.error) {
      this._paramsBody.appendChild(el("div", "mx-error", fill(t.failed, { error: this._paramStatus.error })));
    }
  }

  // `light`: only refresh values that follow the measurement.
  _renderCalc(light) {
    if (!this._calcBody) return;
    const t = this._t();
    const c = this._calc;
    const osc = this._analysis && this._analysis.oscillation;
    if (light) {
      if (this._fromMeasurement) {
        this._fromMeasurement.disabled = !osc;
      }
      return;
    }
    this._calcBody.replaceChildren();

    // Valve run time
    this._calcBody.appendChild(el("h3", "", t.runtimeCalc));
    const kinds = el("div", "tabs");
    for (const [kind, label] of [["seat", t.seat], ["ball", t.ball]]) {
      const b = el("button", c.kind === kind ? "active" : "", label);
      b.addEventListener("click", () => {
        c.kind = kind;
        this._renderCalc();
      });
      kinds.appendChild(b);
    }
    this._calcBody.appendChild(kinds);
    const form = el("div", "mx-form");
    const input = (label, key) => {
      const wrap = el("label", "", label);
      const field = el("input");
      field.type = "number";
      field.inputMode = "decimal";
      field.min = "0";
      field.step = "any";
      field.value = c[key];
      field.addEventListener("input", () => {
        c[key] = field.value;
        update();
      });
      wrap.appendChild(field);
      form.appendChild(wrap);
    };
    if (c.kind === "seat") {
      input(t.stroke, "stroke");
      input(t.speedMm, "speedMm");
    } else {
      input(t.angle, "angle");
      input(t.speedDeg, "speedDeg");
    }
    this._calcBody.appendChild(form);
    const runtimeResult = el("div", "mx-result");
    const runtimeAction = el("div", "mx-bar");
    this._calcBody.append(runtimeResult, runtimeAction);

    // Ziegler-Nichols
    this._calcBody.appendChild(el("h3", "", t.znCalc));
    const steps = el("ol", "mx-steps");
    for (const s of t.znSteps) steps.appendChild(el("li", "", s));
    this._calcBody.appendChild(steps);
    const zn = el("div", "mx-form");
    const znInput = (label, key) => {
      const wrap = el("label", "", label);
      const field = el("input");
      field.type = "number";
      field.inputMode = "decimal";
      field.min = "0";
      field.step = "any";
      field.value = c[key];
      field.addEventListener("input", () => {
        c[key] = field.value;
        update();
      });
      wrap.appendChild(field);
      zn.appendChild(wrap);
      return field;
    };
    const periodField = znInput(t.criticalPeriod, "period");
    const xpField = znInput(t.criticalXp, "xpCrit");
    if (!c.xpCrit && this._params.xp) xpField.value = c.xpCrit = String(this._params.xp);
    this._calcBody.appendChild(zn);
    const fromMeasurement = el("button", "", t.fromMeasurement);
    fromMeasurement.disabled = !osc;
    fromMeasurement.addEventListener("click", () => {
      const current = this._analysis && this._analysis.oscillation;
      if (!current) return;
      periodField.value = c.period = String(Math.round(current.period));
      if (this._params.xp) xpField.value = c.xpCrit = String(this._params.xp);
      update();
    });
    this._fromMeasurement = fromMeasurement;
    const znResult = el("div", "mx-result");
    const znAction = el("div", "mx-bar");
    znAction.appendChild(fromMeasurement);
    this._calcBody.append(znResult, znAction);

    const clamp = (name, v) => Math.min(LIMITS[name][1], Math.max(LIMITS[name][0], Math.round(v)));
    const update = () => {
      // Valve run time
      const a = Number(c.kind === "seat" ? c.stroke : c.angle);
      const b = Number(c.kind === "seat" ? c.speedMm : c.speedDeg);
      runtimeAction.replaceChildren();
      if (a > 0 && b > 0) {
        const seconds = a * b;
        runtimeResult.textContent = `${t.result}: ${fill(t.seconds, { n: this._num(seconds) })}${
          this._params.runtime ? ` (${fill(t.current, { n: this._params.runtime })})` : ""
        }`;
        const value = clamp("runtime", seconds);
        if (this._params.runtime !== undefined && this._params.runtime !== null && value !== this._params.runtime) {
          const apply = el("button", "", fill(t.apply, {
            name: t.params.runtime[0],
            from: this._paramText("runtime", this._params.runtime),
            to: this._paramText("runtime", value),
          }));
          apply.addEventListener("click", () => this._confirm("runtime", value));
          runtimeAction.appendChild(apply);
        }
      } else {
        runtimeResult.textContent = `${t.result}: –`;
      }
      // Ziegler-Nichols
      const period = Number(c.period);
      const xpCrit = Number(c.xpCrit);
      for (const child of [...znAction.children]) if (child !== fromMeasurement) child.remove();
      if (period > 0 && xpCrit > 0) {
        const tn = clamp("tn", 0.85 * period);
        const xp = clamp("xp", 2.2 * xpCrit);
        znResult.textContent = `Tn = ${tn} s · Xp = ${xp} K`;
        for (const [name, value] of [["tn", tn], ["xp", xp]]) {
          if (this._params[name] === undefined || this._params[name] === null || this._params[name] === value) continue;
          const apply = el("button", "", fill(t.apply, {
            name: t.params[name][0],
            from: this._paramText(name, this._params[name]),
            to: this._paramText(name, value),
          }));
          apply.addEventListener("click", () => this._confirm(name, value));
          znAction.appendChild(apply);
        }
      } else {
        znResult.textContent = `${t.result}: –`;
      }
    };
    update();
  }

  // Number sheet for one parameter, then the confirmation.
  _edit(name) {
    const t = this._t();
    const [lo, hi] = LIMITS[name];
    const { backdrop, sheet, close } = this._sheet();
    sheet.appendChild(el("h3", "", t.params[name][0]));
    const stepper = el("div", "stepper");
    const minus = el("button", "", "−");
    const field = el("input");
    field.type = "number";
    field.inputMode = "numeric";
    field.min = lo;
    field.max = hi;
    field.step = 1;
    field.value = this._params[name];
    const plus = el("button", "", "+");
    const bump = (dir) => {
      field.value = Math.min(hi, Math.max(lo, (Number(field.value) || 0) + dir));
    };
    minus.addEventListener("click", () => bump(-1));
    plus.addEventListener("click", () => bump(1));
    stepper.append(minus, field, plus);
    const hint = el("div", "hint", `${lo} … ${hi} ${t.params[name][1]} · ${t.params[name][2]}`);
    const actions = el("div", "actions");
    const cancel = el("button", "", t.cancel);
    cancel.addEventListener("click", close);
    const next = el("button", "primary", t.change);
    next.addEventListener("click", () => {
      const v = Number(field.value);
      if (!Number.isInteger(v) || v < lo || v > hi) {
        hint.className = "error";
        return;
      }
      backdrop.remove();
      this._confirm(name, v);
    });
    actions.append(cancel, next);
    sheet.append(stepper, hint, actions);
  }

  _sheet() {
    const backdrop = el("div", "backdrop");
    const sheet = el("div", "sheet");
    sheet.setAttribute("role", "dialog");
    sheet.setAttribute("aria-modal", "true");
    backdrop.appendChild(sheet);
    const close = () => backdrop.remove();
    backdrop.addEventListener("click", (ev) => {
      if (ev.target === backdrop) close();
    });
    this._panel.shadowRoot.appendChild(backdrop);
    return { backdrop, sheet, close };
  }

  _confirm(name, value) {
    const t = this._t();
    const { sheet, close } = this._sheet();
    const label = t.params[name][0];
    sheet.appendChild(
      el("h3", "", fill(t.confirm, {
        name: label,
        from: this._paramText(name, this._params[name]),
        to: this._paramText(name, value),
      }))
    );
    sheet.appendChild(el("div", "hint", t.confirmNote));
    const error = el("div", "error");
    const actions = el("div", "actions");
    const back = el("button", "", t.cancel);
    back.addEventListener("click", close);
    const write = el("button", "primary", t.write);
    write.addEventListener("click", async () => {
      write.disabled = true;
      back.disabled = true;
      write.textContent = t.writing;
      try {
        const result = await this._hass.callWS({
          type: "ecl_modbus/mixer_write",
          entry_id: this._entryId,
          circuit: this._circuit,
          parameter: name,
          value,
        });
        this._params = result.parameters;
        const shortName = { xp: "Xp", tn: "Tn", runtime: "M", nz: "Nz", min_pulse: "Min." }[name];
        this._marks.push({ t: Date.now() / 1000, label: `${shortName} ${this._params[name]}` });
        this._message = { ok: true, text: fill(t.written, { name: label, value: this._paramText(name, this._params[name]) }) };
        close();
        this._renderBar();
        this._renderParams();
        this._renderAdvice();
        this._renderCalc();
        this._drawChart();
      } catch (err) {
        error.textContent = (err && err.message) || String(err);
        write.disabled = false;
        back.disabled = false;
        write.textContent = t.write;
      }
    });
    actions.append(back, write);
    sheet.append(error, actions);
  }
}
