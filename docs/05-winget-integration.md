# WinGet-Integration

## Verwendete Kommandos
| Zweck | Kommando |
|---|---|
| Inventar | `winget list --accept-source-agreements --disable-interactivity` |
| Updates | `winget upgrade --accept-source-agreements --disable-interactivity` |
| Pins | `winget pin list --disable-interactivity` |
| Update einer App | `winget upgrade --id <ID> --exact [--source winget\|msstore] --silent --accept-package-agreements --accept-source-agreements --disable-interactivity` |
| Deinstallation | `winget uninstall --id <ID> --exact [--source …] [--version <V>] --accept-source-agreements --disable-interactivity` |

`winget uninstall` kennt **kein** `--accept-package-agreements` (offizielle Doku); das Argument wird daher nur für Updates übergeben. `--version` wird gesetzt, wenn dieselbe Paket-ID mehrfach installiert ist (Konflikt „mehrere Versionen“), damit die gewählte Version entfernt wird.

## Paketkennungen
- Katalog-IDs: `^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$` – für Update und Deinstallation.
- Lokale IDs aus `winget list` (`ARP\Machine\X64\{GUID}`, `MSIX\…`): nur für Deinstallation; sie sind exakte lokale Identitäten, keine Schätzung.
- Von der Tabellenausgabe gekürzte IDs (enden auf „…“) sind nie ausführbar → Verweis auf Windows-Einstellungen.

## Parser
Tabellenausgabe ist lokalisiert und kann gekürzt sein. Der Parser erkennt die Kopfzeile über bekannte Spaltennamen (DE/EN, teils FR/ES), schneidet Zeilen nach Konsolen-Zellbreite (CJK-Zeichen zählen doppelt), fällt bei überlangen Namen auf Mehrfach-Leerzeichen zurück und stoppt an der ersten Leerzeile nach Daten (ignoriert Fußzeilen und die zweite `upgrade`-Tabelle „erfordern explizites Targeting“). Exitcode `0x8A150014` („keine Pakete gefunden“) bei `upgrade` gilt als „keine Updates“. Langfristig strukturierte Schnittstelle (ADR-005).

## Prozesse
`subprocess.Popen` mit Argumentliste, `shell=False`, ohne Konsolenfenster, Zeitlimit (Scan 120 s, Aktion 30 min), Abbruch über Event. UAC-Abfragen stammen vom jeweiligen Installer.

## Fehlerfälle
WinGet fehlt, Quelle offline, Katalog nicht erreichbar, gekürzte ID, unbekannte Version, gepinntes Paket, Zugriff verweigert, UAC abgebrochen, Installer fordert Neustart, abweichender Installer-Exitcode. Fehler zeigen Exitcode und letzte Ausgabezeile und landen in der Historie.

## Quellen
Siehe `14-quellen.md`.