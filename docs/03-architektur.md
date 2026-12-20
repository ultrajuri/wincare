# Architektur

## Komponenten (`src/wincare`)
1. `web/` – UI: HTML/CSS/JavaScript, reine Präsentation, pollt die lokale API.
2. `web_server.py` – Loopback-HTTP-Server (127.0.0.1, Zufallsport, Sitzungstoken, Host-/Origin-Prüfung, CSP), Start des App-Fensters, Idle-Abschaltung, `--self-test`.
3. `manager.py` – Use-Cases: Scan, Aktionsplanung und -ausführung, Historie, Export; genau eine Aufgabe gleichzeitig.
4. `inventory.py` – Scan-Orchestrierung: `winget list` + Registry zusammenführen, Updates und Pins anwenden.
5. `conflicts.py` – Erkennung möglicher Mehrfachinstallationen inkl. Empfehlung.
6. `policy.py` – Schutzliste und Regeln, welche Aktion für einen Eintrag zulässig ist.
7. `domain.py` – Inventarmodell, Herkunft, stabile Zeilen-ID, CSV.
8. `winget.py` – WinGet-Prozessadapter, Tabellenparser, Argumentaufbau mit Validierung.
9. `adapters/windows_registry.py` – Uninstall-Einträge (HKCU/HKLM, 32/64 Bit).
10. `storage.py` – SQLite für Snapshots und Aktionshistorie.

## Abhängigkeitsrichtung
Browser-UI → Loopback-API → Manager → Inventory/Policy/Conflicts → Domain; Adapter (WinGet, Registry, SQLite) werden nur von Manager/Inventory genutzt. Domain kennt weder HTTP noch subprocess.

## Scanablauf
`winget list` → Registry lesen → Registry-Einträge per Name+Version (Fallback: eindeutiger Name, gekürzte Namen per Präfix) an WinGet-Zeilen anreichern, nur unbekannte ergänzen → `winget upgrade` und `winget pin list` → Updates/Pins markieren → Konflikte berechnen → Snapshot speichern → UI aktualisieren. Schlägt die Update-Prüfung fehl, gilt der Scan als Teilscan (Fallback: Spalte „Verfügbar“ aus `winget list`).

## Aktionen
UI sendet `{action, uid}` → Manager sucht die Zeile im aktuellen Inventar, prüft Schutzregeln, Pins und Paket-ID, baut die Argumentliste (vor Ausführung, Fehler sofort als HTTP 409) → Bestätigung bereits im UI erfolgt → Prozess im Hintergrund-Thread → Exitcode und letzte Ausgabezeile → Historie → automatischer Neuscan.

## Fenster und Lebenszyklus
Start öffnet Edge im App-Modus mit eigenem Profil (ADR-009), sonst den Standardbrowser. Die UI sendet alle 15 s einen Heartbeat. Der Server beendet sich, wenn das Fenster geschlossen wird oder 120 s kein Heartbeat kommt – nie während einer laufenden Aktion.

## Threading
WinGet läuft nie synchron im HTTP-Handler. Maximal eine Aufgabe (Scan oder Aktion) gleichzeitig. Abbruch beendet den WinGet-Prozess, ist aber keine Rücknahme bereits gestarteter Installer.

## Build und Auslieferung
`packaging/` enthält Versionsstempel, Icon-Generator, PyInstaller-Spec (onedir), SBOM-Nachbearbeitung und MSIX-Layout; Details in `10-entwicklung.md`.