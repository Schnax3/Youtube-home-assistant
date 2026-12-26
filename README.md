# 📺 YouTube Light für Home Assistant

Leichtgewichtiger YouTube-Client als Add-on/App. Auch **ohne Google-Konto** nutzbar,
jeder HA-Benutzer hat sein eigenes Profil.

## 🚀 Installation

**1. Repository hinzufügen**

[![Repository zu Home Assistant hinzufügen](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FSchnax3%2FYoutube-home-assistant)

**2. Add-on öffnen und installieren**

[![Add-on in Home Assistant öffnen](https://my.home-assistant.io/badges/supervisor_addon.svg)](https://my.home-assistant.io/redirect/supervisor_addon/?addon=d442c69d_youtube_light&repository_url=https%3A%2F%2Fgithub.com%2FSchnax3%2FYoutube-home-assistant)

**3.** Starten und **In der Seitenleiste anzeigen** aktivieren.

<details><summary>Von Hand hinzufügen</summary>

Einstellungen → Apps (Add-ons) → Store → ⋮ → Repositories, dann `https://github.com/Schnax3/Youtube-home-assistant` eintragen.

</details>

> Benötigt Home Assistant OS oder Supervised (aarch64 oder amd64). Das Repository muss öffentlich sein.

## ✨ Funktionen

| Funktion | Ohne Schlüssel | API-Schlüssel | Google-Anmeldung |
|---|:-:|:-:|:-:|
| Suchen und abspielen | ✅ | ✅ | ✅ |
| Vorschläge beim Video (inoffiziell) | ✅ | ✅ | ✅ |
| Abo-Feed | lokal | lokal | echte Abos |
| Playlists | lokal | lokal | lokal + Google |
| Liken, bei YouTube abonnieren | ❌ | ❌ | ✅ |
| Kommentare lesen | ❌ | ✅ | nur mit API-Schlüssel |

## 🎮 Bedienung (Touch und Tastatur)

| Aktion | Touch / Maus | Tastatur |
|---|---|---|
| Pause / Weiter | einmal tippen | Leertaste |
| **2× Tempo, solange gehalten** | auf dem Video gedrückt halten | Leertaste gedrückt halten |
| ±10 s springen | doppelt links / rechts tippen | Pfeiltasten (±5 s) |
| Vollbild | doppelt in die Mitte tippen oder Knopf | `F` |
| Dauer-Tempo 1×, 1,5×, 2× | Knöpfe unter dem Video | |

- Untertitel sind aus, YouTubes automatische Untertitel werden nicht geladen.
- **Direkt:** schaltet die Touch-Steuerung ab, falls der Player direkt bedient werden muss (z. B. Werbung überspringen).
- Die Audiospur lässt sich im eingebetteten Player nicht wählen. Läuft eine synchronisierte Fremdsprache, hilft nur „Auf youtube.com öffnen“.
- Vorschläge liest die App inoffiziell aus der Videoseite. Videos des eigenen Kanals blendet sie aus. Klappt das Auslesen nicht, zeigt sie Treffer zum Videotitel.

## ⚙️ Einstellung: Player

In der Add-on-Konfiguration wählst du unter **Player**:

- `touch` (Standard): eigener Touch-Player mit Halten für 2×, abgeschalteten Untertiteln und eigener Leiste.
- `youtube`: der normale YouTube-Player mit YouTubes eigener Steuerung (Untertitel, Qualität, Werbung überspringen).

Nach dem Speichern das Add-on neu starten. Vorschläge unter dem Video gibt es in beiden Varianten.

## 🔑 Google-Schlüssel (freiwillig)

1. [Google Cloud Console](https://console.cloud.google.com): Projekt wählen.
2. [YouTube Data API v3 aktivieren](https://console.cloud.google.com/apis/library/youtube.googleapis.com).
3. Unter [Anmeldedaten](https://console.cloud.google.com/apis/credentials) erstellen:
   - **API-Schlüssel** → Feld `api_key`
   - **OAuth-Client-ID**, Typ *Fernseher und Geräte mit begrenzter Eingabe* → `client_id`, `client_secret`
4. Im [Zustimmungsbildschirm](https://console.cloud.google.com/apis/credentials/consent) jedes Konto als
   Testnutzer eintragen. Im Teststatus läuft die Anmeldung nach 7 Tagen ab.
5. Werte in der Add-on-Konfiguration speichern, Add-on neu starten, im Add-on oben auf **Google** tippen.

Schlüssel nie in das Repository schreiben.

## 📥 Abos übernehmen (ohne Anmeldung)

Bei [Google Takeout](https://takeout.google.com) nur *YouTube → Abos* exportieren und den Inhalt
der CSV-Datei im Add-on unter **Kanäle** einfügen.

## ⚠️ Grenzen

- Shorts werden ausgeblendet: im Feed und bei der Suche ohne Schlüssel sicher, bei Listen über die Google-API als Videos bis 60 Sekunden.
- Ohne Schlüssel liest die Suche die YouTube-Webseite aus. Das ist inoffiziell und kann ausfallen.
- Keine YouTube-Empfehlungen und kein Verlauf.
- Der Feed nutzt höchstens 100 Kanäle und je Kanal die letzten 15 Videos.
- Das API-Kontingent ist begrenzt, vor allem für die Suche.
- Profile werden nach HA-Benutzer getrennt, nicht nach Gerät.
