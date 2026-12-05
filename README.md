# YouTube Light für Home Assistant

Leichtgewichtiger YouTube-Client als Add-on/App: Suche, Trends, Abo-Feed, Kanäle, Playlists,
gemochte Videos. Keine Frameworks, kein eigenes JavaScript; Videos laufen im offiziellen
YouTube-Player.

## 1. Google-Zugang anlegen (einmalig, kostenlos)

1. https://console.cloud.google.com öffnen und ein Projekt erstellen.
2. **YouTube Data API v3** aktivieren.
3. OAuth-Zustimmungsbildschirm einrichten (extern) und dein Google-Konto als Testnutzer
   eintragen. Im Teststatus läuft die Anmeldung nach 7 Tagen ab; mit "App veröffentlichen"
   bleibt sie bestehen (Warnung "nicht überprüft" ist für den Eigengebrauch normal).
4. Anmeldedaten > OAuth-Client-ID > Typ **Fernseher und Geräte mit begrenzter Eingabe**.
5. Client-ID und Clientschlüssel kopieren.

## 2. Installieren

1. Home Assistant: Einstellungen > Apps (Add-ons) > Store > ⋮ > Repositories.
2. `https://github.com/Schnax3/Youtube-home-assistant` hinzufügen (Repo muss öffentlich sein).
3. **YouTube Light** installieren, unter Konfiguration `client_id` und `client_secret` eintragen.
4. Starten, "In der Seitenleiste anzeigen" aktivieren, öffnen und anmelden.

## Grenzen

- Startseiten-Empfehlungen, Verlauf und "Später ansehen" gibt die YouTube-API nicht her.
- Die Anmeldung ist nur lesend (kein Liken, Kommentieren, Abonnieren).
- Das API-Kontingent ist begrenzt, vor allem für die Suche (ca. 100 pro Tag).
- Der Player kennt dein HA-Konto nicht; Werbung erscheint wie üblich.
- Das Google-Konto gilt für alle HA-Benutzer, die das Add-on öffnen.
