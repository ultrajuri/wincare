# Produktvision und Scope

## Problem
Windows-Nutzer sehen in `winget list` auch Programme ohne zugeordnete Quelle. Sie möchten installierte Software inventarisieren, Updates durchführen und nicht mehr benötigte Programme kontrolliert entfernen.

## Zielgruppe
Technisch interessierte Windows-Privatnutzer, insbesondere Entwickler mit Git, Python und VS Code.

## Ziele
- Einheitliche, nachvollziehbare Übersicht mit Herkunft und Unsicherheiten.
- Gezielte Updates nach Freigabe, kein blindes `upgrade --all`.
- Sichere Deinstallation mit Schutzregeln.
- Lokale Verarbeitung und auditierbare Aktionshistorie.

## Nichtziele
- Registry-Cleaner, Treiber-Updater, Malware-Scanner oder Windows-Update-Ersatz.
- Automatische Erkennung von "ungenutzter Software" ohne belastbare Nutzungsdaten.
- Automatische Neuinstallation zur erzwungenen WinGet-Übernahme.
- Vollständige Abhängigkeitsanalyse als zugesicherte Eigenschaft.

## Releases
v0.1: lesendes Inventar; v0.2: Updates; v1.0: geprüfte Aufräum- und Deinstallationsaktionen. Der ausgelieferte Starter enthält nur eine WinGet-Verfügbarkeitsdiagnose.
