"""YouTube Light: serverseitig gerenderter YouTube-Client für Home Assistant (Ingress)."""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from html import escape, unescape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DATA = os.environ.get("DATA_DIR", "/data")
API = "https://www.googleapis.com/youtube/v3/"
OAUTH = "https://oauth2.googleapis.com/"
SCOPE = "https://www.googleapis.com/auth/youtube.readonly"
ALLOWED = os.environ.get("ALLOWED_IP", "172.30.32.2")  # nur der Ingress-Proxy
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

CSS = """body{margin:0;font:15px sans-serif;background:#0f0f0f;color:#eee}
a{color:inherit;text-decoration:none}nav{display:flex;flex-wrap:wrap;gap:12px;padding:10px;align-items:center}
input,button{padding:7px;border-radius:6px;border:1px solid #444;background:#222;color:#eee}
main{padding:10px}.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:14px}
.g img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:8px}small{color:#aaa}
iframe{width:100%;max-width:1100px;aspect-ratio:16/9;border:0}pre{white-space:pre-wrap}
.code{font-size:32px;letter-spacing:3px}"""

cache = {}    # URL -> (Zeit, Antwort), spart API-Kontingent
pending = {}  # laufende Geräte-Anmeldung


class ApiError(Exception):
    pass


def options():
    try:
        with open(os.path.join(DATA, "options.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def request(url, data=None, headers=None):
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(url, body, headers or {})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read())["error"]
        except (ValueError, KeyError):
            raise ApiError(f"HTTP {e.code}")
        raise ApiError(err.get("message", "") if isinstance(err, dict) else err)
    except urllib.error.URLError as e:
        raise ApiError(f"Keine Verbindung: {e.reason}")


def token_path():
    return os.path.join(DATA, "token.json")


def load_token():
    try:
        with open(token_path()) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def save_token(tok):
    tok["expires_at"] = time.time() + tok.get("expires_in", 3600) - 60
    fd = os.open(token_path(), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(tok, f)


def logout():
    cache.clear()
    pending.clear()
    if os.path.exists(token_path()):
        os.remove(token_path())


def access_token():
    tok = load_token()
    if not tok:
        return None
    if time.time() >= tok["expires_at"]:
        o = options()
        new = request(OAUTH + "token", {
            "client_id": o.get("client_id", ""), "client_secret": o.get("client_secret", ""),
            "refresh_token": tok["refresh_token"], "grant_type": "refresh_token"})
        tok.update(new)
        save_token(tok)
    return tok["access_token"]


def api(path, **params):
    url = API + path + "?" + urllib.parse.urlencode(params)
    hit = cache.get(url)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    result = request(url, headers={"Authorization": "Bearer " + access_token()})
    if len(cache) >= 50:
        cache.clear()
    cache[url] = (time.time(), result)
    return result


def card(href, snippet):
    thumb = snippet.get("thumbnails", {}).get("medium", {}).get("url", "")
    # search liefert HTML-kodierte Titel, daher erst dekodieren
    title = escape(unescape(snippet.get("title", "")))
    channel = escape(snippet.get("videoOwnerChannelTitle") or snippet.get("channelTitle", ""))
    img = f'<img loading="lazy" src="{escape(thumb)}" alt="">' if thumb else ""
    return f'<a href="{escape(href)}">{img}<div>{title}</div><small>{channel}</small></a>'


def grid(cards, more=""):
    html = f'<div class="g">{"".join(cards)}</div>' if cards else "<p>Nichts gefunden.</p>"
    return html + more


def more_link(page, result, **params):
    nxt = result.get("nextPageToken")
    if not nxt:
        return ""
    q = urllib.parse.urlencode(dict(params, page=nxt))
    return f'<p><a href="{page}?{escape(q)}">Mehr laden &raquo;</a></p>'


def page_token(q):
    return {"pageToken": q["page"]} if q.get("page") else {}


def view_trending(q):
    r = api("videos", part="snippet", chart="mostPopular", maxResults=24,
            regionCode=options().get("region", "DE"), **page_token(q))
    return grid([card("watch?v=" + i["id"], i["snippet"]) for i in r.get("items", [])],
                more_link("trending", r))


def view_search(q):
    term = q.get("q", "").strip()
    if not term:
        return "<p>Suchbegriff eingeben.</p>"
    r = api("search", part="snippet", type="video", q=term, maxResults=24, **page_token(q))
    return grid([card("watch?v=" + i["id"]["videoId"], i["snippet"]) for i in r.get("items", [])],
                more_link("search", r, q=term))


def playlist_videos(pid, **extra):
    return api("playlistItems", part="snippet", playlistId=pid, **extra)


def video_cards(items):
    return [card("watch?v=" + i["snippet"]["resourceId"]["videoId"], i["snippet"]) for i in items]


def view_feed(q):
    """Neueste Videos der Abos (die API bietet keine Startseiten-Empfehlungen)."""
    subs = api("subscriptions", part="snippet", mine="true", maxResults=25, order="unread")
    items = []
    for s in subs.get("items", []):
        # Upload-Playlist eines Kanals: UC... -> UU...
        uploads = "UU" + s["snippet"]["resourceId"]["channelId"][2:]
        try:
            items += playlist_videos(uploads, maxResults=3).get("items", [])
        except ApiError:
            continue  # Kanal ohne Uploads
    items.sort(key=lambda i: i["snippet"].get("publishedAt", ""), reverse=True)
    return grid(video_cards(items[:48]))


def view_subs(q):
    r = api("subscriptions", part="snippet", mine="true", maxResults=48,
            order="alphabetical", **page_token(q))
    cards = [card("playlist?id=UU" + i["snippet"]["resourceId"]["channelId"][2:],
                  dict(i["snippet"], channelTitle="")) for i in r.get("items", [])]
    return grid(cards, more_link("subs", r))


def view_playlists(q):
    r = api("playlists", part="snippet", mine="true", maxResults=48, **page_token(q))
    cards = [card("playlist?id=LL", {"title": "👍 Gemochte Videos"})]
    cards += [card("playlist?id=" + i["id"], i["snippet"]) for i in r.get("items", [])]
    return grid(cards, more_link("playlists", r))


def view_playlist(q):
    pid = q.get("id", "")
    if not ID_RE.match(pid):
        return "<p>Ungültige Playlist.</p>"
    r = playlist_videos(pid, maxResults=24, **page_token(q))
    return grid(video_cards(r.get("items", [])), more_link("playlist", r, id=pid))


def view_watch(q):
    vid = q.get("v", "")
    if not ID_RE.match(vid):
        return "<p>Ungültiges Video.</p>"
    items = api("videos", part="snippet", id=vid).get("items", [])
    s = items[0]["snippet"] if items else {}
    return (f'<iframe src="https://www.youtube-nocookie.com/embed/{vid}?autoplay=1" '
            'allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowfullscreen '
            'referrerpolicy="strict-origin-when-cross-origin"></iframe>'
            f'<h3>{escape(s.get("title", ""))}</h3><small>{escape(s.get("channelTitle", ""))}</small>'
            f'<pre>{escape(s.get("description", ""))}</pre>'
            f'<p><a href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener">'
            'Auf youtube.com öffnen</a></p>')


def view_login():
    """Google-Anmeldung per Gerätecode. Gibt (HTML, Refresh-Sekunden) zurück."""
    o = options()
    if not o.get("client_id") or not o.get("client_secret"):
        return "<p>Bitte client_id und client_secret in der Add-on-Konfiguration eintragen.</p>", 0
    if not pending or time.time() > pending["expires_at"]:
        pending.clear()
        r = request("https://oauth2.googleapis.com/device/code",
                    {"client_id": o["client_id"], "scope": SCOPE})
        pending.update(r, expires_at=time.time() + r["expires_in"],
                       interval=r.get("interval", 5), next_poll=time.time() + r.get("interval", 5))
    elif time.time() >= pending["next_poll"]:
        pending["next_poll"] = time.time() + pending["interval"]
        try:
            tok = request(OAUTH + "token", {
                "client_id": o["client_id"], "client_secret": o["client_secret"],
                "device_code": pending["device_code"],
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
            save_token(tok)
            pending.clear()
            return '<p>Angemeldet ✅ <a href="feed">Zu meinen Abos</a></p>', 0
        except ApiError as e:
            # Google meldet "Precondition Required", solange noch nicht bestätigt wurde
            msg = str(e).lower()
            if "slow" in msg or "forbidden" in msg:
                pending["interval"] += 5
            elif "pending" not in msg and "precondition" not in msg:
                pending.clear()
                raise
    url = escape(pending["verification_url"])
    return (f'<p>1. Öffne <a href="{url}" target="_blank" rel="noopener"><u>{url}</u></a></p>'
            f'<p>2. Gib diesen Code ein:</p><p class="code">{escape(pending["user_code"])}</p>'
            '<p>Die Seite aktualisiert sich selbst.</p>'), pending["interval"] + 1


VIEWS = {"": view_feed, "feed": view_feed, "trending": view_trending, "search": view_search,
         "subs": view_subs, "playlists": view_playlists, "playlist": view_playlist,
         "watch": view_watch}


def layout(body, term="", refresh=0):
    meta = f'<meta http-equiv="refresh" content="{refresh}">' if refresh else ""
    account = ('<form method="post" action="logout"><button>Abmelden</button></form>'
               if load_token() else '<a href="login">Anmelden</a>')
    return (f'<!doctype html><html lang="de"><head><meta charset="utf-8">{meta}'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>YouTube Light</title><style>{CSS}</style></head><body><nav>'
            '<a href="feed">Abo-Feed</a><a href="trending">Trends</a><a href="subs">Kanäle</a>'
            '<a href="playlists">Playlists</a><form action="search">'
            f'<input name="q" placeholder="Suchen" value="{escape(term)}"> <button>🔍</button></form>'
            f'{account}</nav><main>{body}</main></body></html>')


class Handler(BaseHTTPRequestHandler):
    def allowed(self):
        if ALLOWED and self.client_address[0] != ALLOWED:
            self.send_error(403)
            return False
        return True

    def send_page(self, html):
        data = html.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.allowed():
            return
        url = urllib.parse.urlsplit(self.path)
        name = url.path.strip("/")
        q = dict(urllib.parse.parse_qsl(url.query))
        if name != "login" and name not in VIEWS:
            return self.send_error(404)
        refresh = 0
        try:
            if name == "login" or not load_token():
                body, refresh = view_login()
                if name != "login":
                    body, refresh = '<p><a href="login">Mit Google anmelden</a></p>', 0
            else:
                body = VIEWS[name](q)
        except ApiError as e:
            body = (f"<p>Fehler: {escape(str(e))}</p>"
                    '<p><a href="login">Neu anmelden</a> (ggf. vorher abmelden)</p>')
        self.send_page(layout(body, q.get("q", ""), refresh))

    def do_POST(self):
        if not self.allowed():
            return
        if self.path.strip("/") != "logout":
            return self.send_error(404)
        logout()
        self.send_response(303)
        self.send_header("Location", "login")
        self.end_headers()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8099))
    print(f"YouTube Light läuft auf Port {port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
