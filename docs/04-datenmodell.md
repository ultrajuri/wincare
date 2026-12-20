# Datenmodell

## InstalledApplication (umgesetzt, `domain.py`)
- `display_name`, `publisher`, `installed_version`, `installed_scope`
- `source`: winget | registry | unknown (Erkennungsweg)
- `package_id`: Katalog-ID (z. B. `Git.Git`), lokale ID (`ARP\…`, `MSIX\…`) oder null
- `available_version`, `update_available`, `pinned`
- `uncertainty`: nachvollziehbarer Erkennungsstatus
- `observations`: Quellenbelege (WinGet-Quelle wie `winget`/`msstore`, Registry)
- Abgeleitet: `origin` (winget | msstore | unmanaged), `app_uid` (stabiler Hash aus Name, Version, Paket-ID, Hersteller) als Adresse für Aktionen

## Conflict (umgesetzt, `conflicts.py`)
- `key` (normalisierter Name), `kind`: sources | versions | duplicate
- `title`, `explanation`, `recommendation`
- `members` (UIDs, beste zuerst), `keep` (empfohlene UID)

## ActionRecord (umgesetzt, Tabelle `action_history`)
- `requested_at`, `package_id`, `package_name`, `action`: upgrade | uninstall
- `command`: vollständige WinGet-Argumentliste
- `exit_code`, `state`: success | failure | cancelled
- `message`: gekürzte Ausgabe (max. 1000 Zeichen)

## Snapshot (Tabelle `inventory_snapshots`)
Zeitstempel und JSON des Inventars; der jüngste Snapshot wird beim Start sofort angezeigt.

## Zurückgestellt
`PackageMatch` (manuelle Katalogzuordnung, FR-013) ist entfallen. Ältere Datenbanken behalten die Tabelle `package_mappings`; sie wird nicht mehr gelesen.

## Wichtige Regeln
Keine Zusammenführung allein aufgrund ähnlicher Namen – Konflikte werden nur als „möglich“ gemeldet. Versionen sind nicht immer semantisch vergleichbar. Fehlende Felder sind NULL, nicht geschätzt.

## Persistenz
SQLite in `%LOCALAPPDATA%\WinCare`, nicht im Git-Repo. Export nur auf ausdrückliche Anforderung.