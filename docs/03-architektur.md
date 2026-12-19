# Architektur

## Komponenten
1. `ui`: Tkinter/ttk-Oberfläche, reine Präsentation, asynchrone Worker-Kommunikation über Queue.
2. `application`: Scan-/Update-/Deinstallations-Use-Cases, Freigabefluss.
3. `domain`: Paketidentität, Quellen, Zustände, Risikoklassen.
4. `adapters/winget`: Prozessaufrufe, Parsing, Fehlerklassifikation.
5. `adapters/windows`: optional Registry-Uninstall-Einträge (HKCU/HKLM, 32/64 Bit).
6. `storage`: SQLite für Snapshots und Historie.
7. `policy`: Schutzregeln, Validierung, Benutzerbestätigung.

## Abhängigkeitsrichtung
UI -> Application -> Domain; Adapter implementieren Ports des Application-Layers. Domain kennt weder UI-Toolkit noch subprocess.

## Scanablauf
Start -> Verfügbarkeit prüfen -> Quellen lesen -> Ergebnisse normalisieren -> vorsichtig deduplizieren -> Herkunft/Unsicherheit markieren -> Snapshot speichern -> UI aktualisieren.

## Aktionen
Auswahl -> Identität/Quelle verifizieren -> Plan anzeigen -> Nutzer bestätigt -> Prozess starten -> Exitcode erfassen -> erneuter Scan -> Ergebnis protokollieren.

## Threading
Scan in einem Hintergrund-Thread; Ergebnisse über eine Queue an den Tkinter-Hauptthread übergeben. WinGet niemals synchron im GUI-Thread ausführen. Maximal eine mutierende Aktion gleichzeitig. Abbruch nicht als erfolgreiche Rücknahme darstellen.

## Repository-Zielstruktur
`src/wincare/{ui,application,domain,adapters,storage,policy}` wird inkrementell ergänzt. Der Starter besitzt bewusst nur `app.py` und `winget.py`.
