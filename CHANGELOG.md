# Changelog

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
