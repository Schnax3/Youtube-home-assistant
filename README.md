# YouTube Light für Home Assistant

Leichtgewichtiger YouTube-Client als Add-on/App, **ohne Google-Konto und ohne Cloud-Projekt**.
Jeder HA-Benutzer hat eigene Abos und Playlists.

## Installieren

1. Home Assistant: Einstellungen > Apps (Add-ons) > Store > ⋮ > Repositories.
2. `https://github.com/Schnax3/Youtube-home-assistant` hinzufügen (Repo muss öffentlich sein).
3. **YouTube Light** installieren, starten, "In der Seitenleiste anzeigen" aktivieren.

## Abos übernehmen

Bei https://takeout.google.com nur "YouTube > Abos" exportieren und den Inhalt der CSV-Datei
unter **Kanäle** einfügen.

## Grenzen

- Die Suche liest die YouTube-Webseite aus. Das ist inoffiziell und kann jederzeit ausfallen.
- Keine Empfehlungen, kein Verlauf, nichts wird mit YouTube synchronisiert.
- Je Kanal zeigt der Feed höchstens die letzten 15 Videos.
- Der Benutzer-Schalter trennt nach HA-Login, nicht nach Gerät.
