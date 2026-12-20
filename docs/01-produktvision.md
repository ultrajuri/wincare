# Produktvision und Scope

## Problem
Windows-Nutzer sehen in `winget list` auch Programme ohne zugeordnete Quelle, doppelte Installationen und verstreute Updates. Sie möchten auf einen Blick wissen, was installiert ist, was aktualisiert werden kann und wo etwas doppelt installiert ist – und das gezielt beheben.

## Zielgruppe
Technisch interessierte Windows-Privatnutzer, insbesondere Entwickler mit Git, Python und VS Code.

## Kernablauf
App starten → automatischer, lesender Scan → eine Ansicht mit „Installiert / Updates / Konflikte / Ohne WinGet-Verwaltung“ → eine bestimmte App aktualisieren oder deinstallieren, jeweils nach Bestätigung.

## Ziele
- Einheitliche, nachvollziehbare Übersicht mit Herkunft und Unsicherheiten.
- Gezielte Updates einzelner Apps, kein blindes `upgrade --all`.
- Erkennen und Auflösen von Mehrfachinstallationen mit klarer Empfehlung.
- Sichere Deinstallation mit Schutzregeln.
- Lokale Verarbeitung, auditierbare Aktionshistorie, leichtgewichtige Distribution ohne Warnmeldungen.

## Nichtziele
- Registry-Cleaner, Treiber-Updater, Malware-Scanner oder Windows-Update-Ersatz.
- Automatische Erkennung von "ungenutzter Software" ohne belastbare Nutzungsdaten.
- Automatische Konfliktlösung oder Neuinstallation zur erzwungenen WinGet-Übernahme.
- Vollständige Abhängigkeitsanalyse als zugesicherte Eigenschaft.

## Releases
v0.1: lesendes Inventar; v0.2: eine Ansicht mit Updates, Konflikten und Einzelaktionen (Update/Deinstallation); v1.0: Store-Distribution, strukturierte WinGet-Schnittstelle, Windows-E2E-Tests.