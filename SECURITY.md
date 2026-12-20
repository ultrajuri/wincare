# Sicherheit

## Schwachstellen melden

Bitte keine öffentlichen Issues für Sicherheitsprobleme. Nutze stattdessen
**Security → Report a vulnerability** (private GitHub Security Advisory) in diesem Repository.
Wir bestätigen den Eingang in der Regel innerhalb weniger Tage.

## Unterstützte Versionen

Sicherheitskorrekturen erfolgen für das jeweils neueste Release.

## Releases prüfen

Jedes Release enthält neben `WinCare-<version>-win-x64.zip` eine CycloneDX-SBOM
(`*.cdx.json`), `SHA256SUMS.txt` und eine signierte Build-Provenance-Attestierung:

```powershell
Get-FileHash .\WinCare-0.2.0-win-x64.zip -Algorithm SHA256   # mit SHA256SUMS.txt vergleichen
gh attestation verify .\WinCare-0.2.0-win-x64.zip --repo ultrajuri/wincare
```

Die Pipeline scannt die SBOM bei jedem Build und wöchentlich mit Grype; Builds mit
behebbaren Schwachstellen der Schwere *high* oder *critical* werden nicht veröffentlicht.
Details: [docs/06-sicherheit.md](docs/06-sicherheit.md) und [docs/10-entwicklung.md](docs/10-entwicklung.md).
