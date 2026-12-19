# Architektur

## Komponenten
1. `ui`: HTML/CSS/JavaScript im Standardbrowser, reine Präsentation, asynchrone API-Aufrufe.
2. `application`: Scan-/Update-/Deinstallations-Use-Cases, Freigabefluss.
3. `domain`: Paketidentität, Quellen, Zustände, Risikoklassen.
4. `adapters/winget`: Prozessaufrufe, Parsing, Fehlerklassifikation.
5. `adapters/windows`: optional Registry-Uninstall-Einträge (HKCU/HKLM, 32/64 Bit).
6. `storage`: SQLite für Snapshots und Historie.
7. `policy`: Schutzregeln, Validierung, Benutzerbestätigung.

## Abhängigkeitsrichtung
Browser-UI -> Loopback-API -> Application -> Domain; Adapter implementieren Ports des Application-Layers. Domain kennt weder Browser noch subprocess.

## Scanablauf
Start -> Verfügbarkeit prüfen -> Quellen lesen -> Ergebnisse normalisieren -> vorsichtig deduplizieren -> Herkunft/Unsicherheit markieren -> Snapshot speichern -> UI aktualisieren.

## Aktionen
Auswahl -> Identität/Quelle verifizieren -> Plan anzeigen -> Nutzer bestätigt -> Prozess starten -> Exitcode erfassen -> erneuter Scan -> Ergebnis protokollieren.

## Threading
HTTP-Server bindet ausschließlich an 127.0.0.1 und verlangt ein zufälliges Sitzungstoken. Lese- und Aktions-Tasks laufen in Hintergrund-Threads; WinGet niemals synchron im HTTP-Handler ausführen. Maximal eine Aktion gleichzeitig. Abbruch nicht als erfolgreiche Rücknahme darstellen.

## Repository-Zielstruktur
`src/wincare/{ui,application,domain,adapters,storage,policy}` wird inkrementell ergänzt. Der Starter besitzt bewusst nur `app.py` und `winget.py`.
