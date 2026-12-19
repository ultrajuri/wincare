# Sicherheit und Schutzkonzept

## Bedrohungen
Falsche Paketzuordnung, ungewollte Deinstallation, beschädigte Entwicklungsumgebungen, Rechteausweitung, manipulierbare Prozessargumente, irreführende Erfolgsanzeige, sensible Logdaten.

## Maßnahmen
- Default read-only; mutierende Funktionen erst nach separater Implementierung und Tests freischalten.
- Exakte Paketkennung und Quelle vor Aktion erneut validieren.
- Vorschau mit Name, ID, Version, Quelle, Wirkung; explizite Bestätigung je Deinstallationsaktion.
- Keine automatische Deinstallation, keine Registry-Reinigung, keine unkontrollierte `--force`-Option.
- Kritische Komponenten (Windows, Treiber, VC++ Redistributables, .NET, Python-Umgebungen) zunächst blockieren/gesondert warnen.
- Schutzliste ist konservative Heuristik, keine vollständige Abhängigkeitsprüfung.
- UAC nur falls erforderlich; nie selbstständig Rechte umgehen.
- Installer können Nebenwirkungen haben; "Rollback" nicht versprechen.
- Protokolle lokal, redigiert, mit konfigurierbarer Aufbewahrung.

## Sicherheitsabnahme
Unbekannte Einträge dürfen nicht automatisch gelöscht werden. Abbruch und Fehler dürfen niemals als Erfolg dargestellt werden. Jede mutierende Aktion muss einen bestätigten Plan besitzen.
