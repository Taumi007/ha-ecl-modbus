# Changelog

## 0.7.0-beta.3

- Wird die Adresse des Reglers über „Neu konfigurieren“ geändert, behalten
  Gerät und Entitäten ihre IDs, Namen und Einstellungen.
- Heizgradtage werden alle 5 Minuten gespeichert und überstehen so auch einen
  Absturz oder ein Neuladen.
- War Home Assistant über Mitternacht länger als 6 Stunden aus, bleibt die
  Wärme des neuen Tages unbekannt, statt den Verbrauch der Ausfallzeit
  mitzuzählen.
- Wird die Integration während einer Kalibrierung neu geladen, deaktiviert oder
  gelöscht, stellt sie vorher die alten Werte am Regler zurück.
- Die Register-Auswahl lässt sich während einer Kalibrierung nicht speichern.
- Die Kalibrierung prüft schon vor dem ersten Sprung, ob das Vorlauf-Soll
  stabil ist. Sie fängt bis zu zweimal neu an und bricht sonst ab, bevor sie
  etwas schreibt.
- `climate.set_temperature` und `water_heater.set_temperature` übernehmen auch
  die mitgegebene Betriebsart.
- Das Thermostat zeigt wartende Werte als `deferred_temperature` und
  `deferred_preset_mode`.
- Eine Warmwasserladung wird jetzt an der Boilerpumpe erkannt, für
  Begründungstext, Panel und Kalibrierung. „Priorität Warmwasser“ (11052,
  15052) ist laut Danfoss nur eine Einstellung. Ohne eigene Register-Auswahl
  entfallen die beiden Entitäten; im Register-Tab lassen sie sich einschalten.
- Zahlen im Begründungstext stehen im eingestellten Zahlenformat.
- Beim Löschen der Integration werden auch ihre gespeicherten Daten gelöscht.

## 0.7.0-beta.2

- Während einer Kalibrierung warten Änderungen an Komfort- und
  Absenktemperatur, Heizkurve und Betriebsart des Heizkreises bis zum Ende,
  egal ob sie aus dem Panel, einer Automation oder einer anderen Integration
  kommen. Geschrieben wird der jeweils letzte Wert; ein Neustart dazwischen
  geht nicht verloren (höchstens eine Stunde alt).
- Frostschutz und Handbetrieb gelten sofort und brechen die Kalibrierung ab.
- Xp, Tn, Min. Temperatur und die übrigen Parameter von Heizkreis und
  Master-Kreis lassen sich solange nicht ändern, es kommt eine Meldung.
- Eine reine Messung sperrt nichts. Änderungen, die Home Assistant währenddessen
  schreibt, sind im Diagramm markiert.

## 0.7.0-beta.1

- Panel in der Seitenleiste neu gestaltet, in der Optik des Vaillant-Panels:
  Übersicht mit Kacheln, eigene Tabs für Heizung, Warmwasser und Fernwärme.
- Betriebsart, Temperaturen und Heizkurve lassen sich direkt in den Karten
  ändern. Geschrieben wird weiterhin erst nach der Bestätigung.
- Mischer, Sicherung und Register im selben Stil, Funktionen unverändert.
- Nach einem Update lädt der Browser alle Teile des Panels neu.
