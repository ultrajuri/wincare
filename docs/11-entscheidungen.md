# Architekturentscheidungen (ADR)

## ADR-001: Python + PySide6 (abgelöst)
Ursprüngliche Wahl für den Desktop-Prototyp. Die Qt-Runtime machte das portable Paket unnötig groß; siehe ADR-007.

## ADR-002: WinGet als primäre Datenquelle (gewählt)
`winget list` enthält alle Uninstall-Registry-Einträge und MSIX-Pakete; die Registry ergänzt Hersteller und vollständige Namen. Quelle und Installationsmethode sind nicht identisch.

## ADR-003: Lesend als Standard, Aktionen nur einzeln und bestätigt (gewählt)
Scans sind immer lesend. Update und Deinstallation betreffen genau eine App, werden serverseitig gegen Inventar und Schutzregeln geprüft und erst nach Bestätigung ausgeführt.

## ADR-004: SQLite (umgesetzt)
Lokale Snapshots und Aktionshistorie in `%LOCALAPPDATA%\WinCare\wincare.db`, kein Server.

## ADR-005: Strukturierte Schnittstelle vor Tabellenparser (offen)
WinGet-CLI-Tabellen sind lokalisiert und werden gekürzt. Der Parser ist gekapselt und getestet (Header-Erkennung DE/EN, Zeichenbreiten, Tabellenende). Mittelfristig: WinGet-COM-API (`Microsoft.Management.Deployment`), siehe ADR-009.

## ADR-006: Keine Nutzungsheuristik ohne belastbare Daten (gewählt)
„Ungenutzt“ darf nicht aus bloßer Existenz/Installationsdatum abgeleitet werden.

## ADR-007: Lokale Web-UI statt nativer Python-Widgets (gewählt)
HTML/CSS/JavaScript ohne Framework und ohne externe Ressourcen; ein gebündelter Python-HTTP-Server bindet nur an 127.0.0.1 und verlangt ein zufälliges Sitzungstoken.

## ADR-008: Ein Bildschirm statt Dashboard und Navigation (gewählt)
Die frühere Oberfläche hatte sieben Seiten, davon mehrere Platzhalter, und eigene Knöpfe für Diagnose, Update-Prüfung, Pins und Zuordnung. Nutzer wollen beim Start sofort sehen, was installiert ist, was Updates hat und wo Konflikte bestehen. Daher: automatischer Scan beim Start, vier Kennzahlen als Filter, eine Liste, ein Detailpanel, Aktionen pro App (siehe `07-ux.md`). Die manuelle Paketzuordnung (FR-013) und die Pin-Verwaltung entfallen in der UI; WinGet-Pins werden weiterhin respektiert und angezeigt.

## ADR-009: Kein Electron, kein WebView2-Host – eigenes Fenster über Edge-App-Modus (gewählt)
**Frage:** Lohnt der Umstieg auf Electron oder WebView2, wenn die App leichtgewichtig bleiben und keine Defender-/SmartScreen-Warnungen mehr auslösen soll?

| Option | Zusätzliche Größe | Laufzeitvoraussetzung | Aufwand | Wirkung auf SmartScreen/Defender |
|---|---|---|---|---|
| Electron | ca. 90–150 MB (eigenes Chromium + Node.js) | keine | Backend in Node neu oder Python-Sidecar | keine: unsignierte EXE wird genauso gewarnt; mit Sidecar bleibt zudem PyInstaller |
| pywebview (WebView2) | ca. 5–10 MB (pythonnet/CLR) | WebView2-Runtime | gering | keine: weiterhin PyInstaller-EXE |
| .NET-Host mit WebView2 + WinGet-COM-API | wenige MB (framework-abhängig) | .NET Desktop Runtime, WebView2 | hoch (Backend in C# neu) | kein PyInstaller → weniger AV-Heuristik; ohne Signatur bleibt SmartScreen |
| Edge im App-Modus (`msedge --app`) | 0 MB | Edge (auf Windows 10/11 vorhanden) | minimal | keine |

**Erkenntnis:** SmartScreen bewertet Signatur und Reputation einer heruntergeladenen Datei, nicht die UI-Technologie. Defender-Fehlalarme entstehen vor allem durch das PyInstaller-onefile-Muster (Selbstentpacken nach `%TEMP%`, gemeinsamer Bootloader, UPX). Ein Technologiewechsel allein beseitigt die Warnungen also nicht; Electron widerspricht zudem dem Ziel „leichtgewichtig“.

**Entscheidung:** WinCare öffnet sich in einem eigenen, rahmenlosen App-Fenster über Edge im App-Modus mit eigenem Profil (`%LOCALAPPDATA%\WinCare\window`) – dieselbe Chromium-Engine wie WebView2, ohne zusätzliche Abhängigkeit; Fallback ist der Standardbrowser. Der Server beendet sich, wenn das Fenster geschlossen wird bzw. kein Heartbeat mehr kommt. Die Warnungen werden über Paketierung und Distribution adressiert (ADR-010).

**Wiedervorlage:** Wird ADR-005 (WinGet-COM-API) umgesetzt, ist ein .NET-Host mit WebView2 der sinnvolle nächste Schritt: Er ersetzt Tabellenparser und PyInstaller zugleich; die Web-UI bleibt unverändert.

## ADR-010: Distribution ohne SmartScreen-/Defender-Warnungen (gewählt)
**Umgesetzt (Pipeline):** PyInstaller *onedir* statt *onefile*, kein UPX, Bootloader in CI aus dem Quellcode kompiliert, Windows-Versionsressource und Icon, SHA-256-Prüfsummen, SBOM, Build-Provenance-Attestierung, optionaler Signierschritt (Azure Artifact Signing per OIDC) und ein MSIX-Paket für die Store-Einreichung.

**Empfohlene Reihenfolge:**
1. **Microsoft Store (MSIX):** Registrierung für Einzelentwickler kostenlos; Microsoft signiert das Paket → keine SmartScreen-Warnung, automatische Updates. Vor Einreichung die Store-Richtlinien für Werkzeuge prüfen, die andere Software aktualisieren/entfernen (WinCare ruft nur WinGet auf).
2. **Code-Signing für den GitHub-Download:** Azure Artifact Signing (ca. 9,99 USD/Monat; laut Microsoft für Organisationen in USA/Kanada/EU/UK, für Einzelpersonen derzeit nur USA/Kanada), alternativ OV-Zertifikat (ca. 150–300 USD/Jahr) oder SignPath Foundation (kostenlos für Open Source, Antrag nötig). Auch signierte Dateien bauen SmartScreen-Reputation erst über die Zeit auf.
3. **Fehlalarme** von Defender über das Microsoft-Einreichungsportal (WDSI) melden.

**Restrisiko:** Ohne Store-Distribution oder Signatur ist die SmartScreen-Warnung bei heruntergeladenen ZIP-Dateien technisch nicht vermeidbar.

## ADR-011: Versionierung (gewählt)
Einzige Quelle ist `wincare.__version__` (SemVer `X.Y.Z`); `pyproject.toml` liest sie dynamisch. Release-Tags `vX.Y.Z` müssen exakt passen, sonst bricht der Build ab. Andere Builds erhalten `X.Y.Z-dev.<Lauf>+<Commit>`, die Windows-Dateiversion ist `X.Y.Z.<Lauf>`. Die App zeigt die Build-Version in der Fußzeile.