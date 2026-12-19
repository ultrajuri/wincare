# Datenmodell (geplant)

## InstalledApplication
- `local_id`: interne stabile ID (UUID)
- `display_name`: String
- `publisher`: String|null
- `installed_version`: String|null
- `installed_scope`: user|machine|unknown
- `install_location`: String|null (sensibel, nur lokal)
- `uninstall_registry_key`: String|null
- `observations`: Liste von Quellenbelegen
- `first_seen_at`, `last_seen_at`: Zeitstempel

## PackageMatch
- `app_id`, `package_id`, `repository`: IDs
- `confidence`: exact|candidate|none
- `reason`: nachvollziehbare Zuordnungsbegründung
- `confirmed_by_user`: bool
- `available_version`: String|null
- `pinned`: bool|null

## ActionRecord
- `action_id`, `app_id`, `action_type`: update|uninstall
- `requested_at`, `started_at`, `finished_at`
- `command_args`: Liste ohne Secrets
- `consent_recorded`: bool
- `exit_code`, `result_state`: success|failure|cancelled|unknown
- `message`: gekürzte Fehlermeldung

## Wichtige Regeln
Keine Zusammenführung allein aufgrund ähnlicher Namen. Identitäten aus mehreren Quellen erhalten Provenienz. Versionen sind nicht immer semantisch vergleichbar. Fehlende Felder sind NULL, nicht geschätzt.

## Persistenz
SQLite mit Schema-Migrationen; Logs und Datenbank im lokalen AppData-Verzeichnis, nicht im Git-Repo. Exportdaten explizit durch Benutzer auslösen.
