# WinGet-Integration

## Offizielle CLI-Kommandos
- `winget --version`: Diagnose.
- `winget list`: erkannte installierte Apps (auch anders installierte).
- `winget list --upgrade-available`: Upgrade-Kandidaten.
- `winget upgrade`: verfügbare Updates anzeigen.
- `winget search`: Paketkatalog durchsuchen.
- `winget upgrade --id <ID> --exact`: gezieltes Update (erst v0.2).
- `winget uninstall --id <ID> --exact`: Deinstallation (erst v1.0; bei nicht zugeordneten Apps ggf. andere Identifikation).
- `winget pin list`: Ausnahmen berücksichtigen.

## Parser-Entscheidung
Tabellarische CLI-Ausgabe ist lokalisiert und kann abgeschnitten werden. **Nicht** auf feste Spaltenpositionen oder eine einzige Sprache verlassen. Vor produktiver Inventarisierung strukturierte Schnittstellen (z.B. Microsoft.WinGet.Client/COM) evaluieren und anhand mehrerer WinGet-Versionen testen. CLI-Parser nur als gekapselter, versioniert getesteter Fallback. `winget export` ist kein vollständiger Inventarexport.

## Prozesse
`subprocess` mit Argumentliste, `shell=False`, Timeout, stdout/stderr, Exitcode. WinGet-Paket-ID nicht aus untrusted UI-Text ungeprüft in Befehle übernehmen. Quellvereinbarungen nicht pauschal akzeptieren; Zustimmung im UI transparent machen. Unicode-/Encoding-Varianten und UAC-Abbruch testen.

## Fehlerfälle
WinGet fehlt, Quelle offline, Katalog nicht erreichbar, mehrdeutiges Paket, unbekannte Version, gepinntes Paket, Zugriff verweigert, UAC abgebrochen, Installer fordert Neustart, Installer liefert abweichenden Exitcode.

## Quellen
Siehe `14-quellen.md`. Alle konkreten Kommandos gegen die Ziel-WinGet-Version verifizieren.
