# YouTube Light für Home Assistant

Leichtgewichtiger YouTube-Client als Add-on/App, **auch ohne Google-Konto** nutzbar.
Jeder HA-Benutzer hat eigene Abos und Playlists.

## Installieren

1. Home Assistant: Einstellungen > Apps (Add-ons) > Store > ⋮ > Repositories.
2. `https://github.com/Schnax3/Youtube-home-assistant` hinzufügen (Repo muss öffentlich sein).
3. **YouTube Light** installieren, starten, "In der Seitenleiste anzeigen" aktivieren.

## Google-Schlüssel (freiwillig)

Alle Felder stehen in der Add-on-Konfiguration; nach Änderungen das Add-on neu starten.

- `api_key`: offizielle Suche und Kommentare lesen.
- `client_id` + `client_secret` (OAuth-Typ "Fernseher und Geräte mit begrenzter Eingabe"):
  oben auf **Google** tippen, jeder HA-Benutzer meldet sich selbst an. Dann echte Abos,
  Playlists, Likes und Abonnieren.

Im Cloud-Projekt muss die YouTube Data API v3 aktiv sein; im Teststatus jedes Konto als
Testnutzer eintragen (Anmeldung läuft dann nach 7 Tagen ab). Das API-Kontingent ist begrenzt.

## Abos übernehmen

Bei https://takeout.google.com nur "YouTube > Abos" exportieren und den Inhalt der CSV-Datei
unter **Kanäle** einfügen.

## Grenzen

- Ohne Schlüssel: die Suche liest die YouTube-Webseite aus. Das ist inoffiziell und kann jederzeit ausfallen.
- Keine Empfehlungen, kein Verlauf, keine Synchronisation ohne Google-Anmeldung.
- Der Feed nutzt höchstens 100 Kanäle. Je Kanal zeigt der Feed höchstens die letzten 15 Videos.
- Der Benutzer-Schalter trennt nach HA-Login, nicht nach Gerät.
