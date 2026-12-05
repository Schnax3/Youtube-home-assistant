"""YouTube Light: YouTube-Client ohne Google-Konto, ein eigenes Profil je HA-Benutzer."""
import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DATA = os.environ.get("DATA_DIR", "/data")
YT = "https://www.youtube.com/"
ALLOWED = os.environ.get("ALLOWED_IP", "172.30.32.2")  # nur der Ingress-Proxy
VIDEO_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
CHANNEL_RE = re.compile(r"UC[A-Za-z0-9_-]{22}")
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}

CSS = """body{margin:0;font:15px sans-serif;background:#0f0f0f;color:#eee}
a{color:inherit;text-decoration:none}nav{display:flex;flex-wrap:wrap;gap:12px;padding:10px;align-items:center}
input,button{padding:7px;border-radius:6px;border:1px solid #444;background:#222;color:#eee}
main{padding:10px}.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:14px}
.g img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:8px}small{color:#aaa}
iframe{width:100%;max-width:1100px;aspect-ratio:16/9;border:0}pre{white-space:pre-wrap}
textarea{width:100%;background:#222;color:#eee}
form.i{display:inline-block;margin:4px 4px 4px 0}"""

cache = {}  # URL -> (Zeit, Text)
lock = threading.Lock()


class AppError(Exception):
    pass


def fetch(url):
    hit = cache.get(url)
    if hit and time.time() - hit[0] < 900:
        return hit[1]
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0", "Accept-Language": "de-DE,de", "Cookie": "SOCS=CAI"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            text = r.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError) as e:
        raise AppError(f"YouTube nicht erreichbar: {e}")
    if len(cache) >= 40:
        cache.clear()
    cache[url] = (time.time(), text)
    return text


def profile_path(user):
    return os.path.join(DATA, "profile_" + hashlib.sha256(user.encode()).hexdigest()[:24] + ".json")


def load_profile(user):
    try:
        with open(profile_path(user)) as f:
            return json.load(f)
    except FileNotFoundError:
        return {"channels": {}, "playlists": {"Gemerkt": {}}}


def save_profile(user, profile):
    tmp = profile_path(user) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(profile, f)
    os.replace(tmp, profile_path(user))


def channel_feed(cid):
    """Öffentlicher RSS-Feed eines Kanals (die letzten 15 Videos)."""
    try:
        root = ET.fromstring(fetch(YT + "feeds/videos.xml?channel_id=" + cid))
    except (AppError, ET.ParseError):
        return []
    return [{"id": e.findtext("yt:videoId", "", NS), "title": e.findtext("a:title", "", NS),
             "channel": e.findtext("a:author/a:name", "", NS),
             "date": e.findtext("a:published", "", NS)} for e in root.findall("a:entry", NS)]


def walk(node, key):
    """Alle Werte zu einem Schlüssel in verschachteltem JSON."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key:
                yield v
            else:
                yield from walk(v, key)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v, key)


def search(term):
    """Inoffiziell: liest die Daten aus der öffentlichen Ergebnisseite."""
    html = fetch(YT + "results?" + urllib.parse.urlencode({"search_query": term}))
    m = re.search(r"ytInitialData\s*=\s*(?=\{)", html)
    if not m:
        raise AppError("Suche fehlgeschlagen (YouTube hat evtl. die Seite geändert).")
    data = json.JSONDecoder().raw_decode(html, m.end())[0]
    result = []
    for v in walk(data, "videoRenderer"):
        text = lambda k: "".join(r.get("text", "") for r in v.get(k, {}).get("runs", []))
        ids = CHANNEL_RE.findall(json.dumps(v.get("ownerText", {})))
        result.append({"id": v.get("videoId", ""), "title": text("title"),
                       "channel": text("ownerText"), "cid": ids[0] if ids else ""})
    return result


def resolve_channel(value):
    """Kanal-ID, @Handle oder Kanal-URL -> (ID, Name)."""
    value = value.strip()
    if not CHANNEL_RE.fullmatch(value):
        if value.startswith("@"):
            url = YT + urllib.parse.quote(value)
        else:
            parts = urllib.parse.urlsplit(value)
            if parts.scheme != "https" or parts.hostname not in ("youtube.com", "www.youtube.com", "m.youtube.com"):
                raise AppError("Bitte @Handle, Kanal-ID oder https://youtube.com/...-Adresse eingeben.")
            url = YT + parts.path.lstrip("/")
        m = re.search(r'(?:channel_id=|"externalId":"|/channel/)(UC[A-Za-z0-9_-]{22})', fetch(url))
        if not m:
            raise AppError("Kanal nicht gefunden.")
        value = m.group(1)
    videos = channel_feed(value)
    return value, videos[0]["channel"] if videos else value


def button(action, label, **fields):
    hidden = "".join(f'<input type="hidden" name="{k}" value="{escape(v)}">' for k, v in fields.items())
    return f'<form class="i" method="post" action="{action}">{hidden}<button>{escape(label)}</button></form>'


def grid(videos, extra=lambda v: ""):
    cards = []
    for v in videos:
        if not VIDEO_RE.match(v["id"]):
            continue
        cards.append(f'<div><a href="watch?v={v["id"]}">'
                     f'<img loading="lazy" src="https://i.ytimg.com/vi/{v["id"]}/mqdefault.jpg" alt="">'
                     f'<div>{escape(v["title"])}</div><small>{escape(v.get("channel", ""))}</small></a>'
                     f'{extra(v)}</div>')
    return f'<div class="g">{"".join(cards)}</div>' if cards else "<p>Noch nichts hier.</p>"


def view_feed(q, p):
    if not p["channels"]:
        return '<p>Noch keine Abos. <a href="channels"><u>Kanäle hinzufügen</u></a> oder suchen.</p>'
    with ThreadPoolExecutor(4) as pool:  # wenige Threads, wenig RAM
        videos = [v for feed in pool.map(channel_feed, p["channels"]) for v in feed]
    videos.sort(key=lambda v: v["date"], reverse=True)
    return grid(videos[:48])


def view_search(q, p):
    term = q.get("q", "").strip()
    if not term:
        return "<p>Suchbegriff eingeben.</p>"
    return grid(search(term), lambda v: button("subscribe", "Abonnieren", channel=v["cid"])
                if v["cid"] and v["cid"] not in p["channels"] else "")


def view_channels(q, p):
    html = ('<form method="post" action="subscribe"><input name="channel" placeholder="@Handle oder Kanal-URL"> '
            '<button>Abonnieren</button></form><details><summary>Abos aus Google Takeout importieren</summary>'
            '<p>Inhalt der Abo-CSV hier einfügen:</p><form method="post" action="import">'
            '<textarea name="csv" rows="8"></textarea><button>Importieren</button></form></details>')
    for cid, name in sorted(p["channels"].items(), key=lambda c: c[1].lower()):
        html += (f'<p><a href="channel?id={cid}"><u>{escape(name)}</u></a> '
                 f'{button("unsubscribe", "Entfernen", channel=cid)}</p>')
    return html


def view_channel(q, p):
    cid = q.get("id", "")
    if not CHANNEL_RE.fullmatch(cid):
        return "<p>Ungültiger Kanal.</p>"
    return grid(channel_feed(cid))


def view_playlists(q, p):
    html = ('<form method="post" action="newlist"><input name="name" placeholder="Neue Playlist" maxlength="60"> '
            '<button>Anlegen</button></form>')
    for name, videos in p["playlists"].items():
        html += (f'<h3>{escape(name)} {button("dellist", "Playlist löschen", name=name)}</h3>'
                 + grid([dict(v, id=i) for i, v in videos.items()],
                        lambda v: button("remove", "Entfernen", name=name, v=v["id"])))
    return html


def video_info(vid):
    url = YT + "oembed?" + urllib.parse.urlencode({"url": YT + "watch?v=" + vid, "format": "json"})
    try:
        d = json.loads(fetch(url))
    except (AppError, ValueError):
        return {"title": vid, "channel": ""}
    return {"title": d.get("title", vid), "channel": d.get("author_name", "")}


def view_watch(q, p):
    vid = q.get("v", "")
    if not VIDEO_RE.match(vid):
        return "<p>Ungültiges Video.</p>"
    info = video_info(vid)
    saves = "".join(button("add", "+ " + n, name=n, v=vid) for n in p["playlists"])
    return (f'<iframe src="https://www.youtube-nocookie.com/embed/{vid}?autoplay=1" '
            'allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowfullscreen '
            'referrerpolicy="strict-origin-when-cross-origin"></iframe>'
            f'<h3>{escape(info["title"])}</h3><small>{escape(info["channel"])}</small><div>{saves}</div>'
            f'<p><a href="{YT}watch?v={vid}" target="_blank" rel="noopener">Auf youtube.com öffnen</a></p>')


VIEWS = {"": view_feed, "feed": view_feed, "search": view_search, "channels": view_channels,
         "channel": view_channel, "playlists": view_playlists, "watch": view_watch}


def act(action, f, p):
    """Ändert das Profil und gibt die Zielseite zurück."""
    if action == "subscribe":
        cid, name = resolve_channel(f.get("channel", ""))
        p["channels"][cid] = name
        return "channels"
    if action == "unsubscribe":
        p["channels"].pop(f.get("channel", ""), None)
        return "channels"
    if action == "import":
        for line in f.get("csv", "").splitlines():
            parts = line.split(",", 2)  # Kanal-ID, URL, Titel
            if len(parts) == 3 and CHANNEL_RE.fullmatch(parts[0]):
                p["channels"][parts[0]] = parts[2].strip().strip('"')
        return "channels"
    name, vid = f.get("name", "").strip()[:60], f.get("v", "")
    if action == "newlist" and name:
        p["playlists"].setdefault(name, {})
    elif action == "dellist":
        p["playlists"].pop(name, None)
    elif action == "add" and name in p["playlists"] and VIDEO_RE.match(vid):
        p["playlists"][name][vid] = video_info(vid)
    elif action == "remove" and name in p["playlists"]:
        p["playlists"][name].pop(vid, None)
    return "playlists"


ACTIONS = {"subscribe", "unsubscribe", "import", "newlist", "dellist", "add", "remove"}


def layout(body, user_name, term=""):
    return ('<!doctype html><html lang="de"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>YouTube Light</title><style>{CSS}</style></head><body><nav>'
            '<a href="feed">Abo-Feed</a><a href="channels">Kanäle</a><a href="playlists">Playlists</a>'
            f'<form action="search"><input name="q" placeholder="Suchen" value="{escape(term)}"> '
            f'<button>🔍</button></form><small>{escape(user_name)}</small></nav><main>{body}</main></body></html>')


class Handler(BaseHTTPRequestHandler):
    def user(self):
        """(ID, Name) des HA-Benutzers; sendet 403, wenn der Aufruf nicht über Ingress kommt."""
        uid = self.headers.get("X-Remote-User-Id")
        if (ALLOWED and self.client_address[0] != ALLOWED) or not uid:
            self.send_error(403)
            return None
        raw = self.headers.get("X-Remote-User-Display-Name", "")
        return uid, raw.encode("latin-1").decode("utf-8", "replace")

    def send_page(self, html):
        data = html.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        user = self.user()
        if not user:
            return
        url = urllib.parse.urlsplit(self.path)
        view = VIEWS.get(url.path.strip("/"))
        if not view:
            return self.send_error(404)
        q = dict(urllib.parse.parse_qsl(url.query))
        try:
            body = view(q, load_profile(user[0]))
        except AppError as e:
            body = f"<p>Fehler: {escape(str(e))}</p>"
        self.send_page(layout(body, user[1], q.get("q", "")))

    def do_POST(self):
        user = self.user()
        if not user:
            return
        action = self.path.strip("/")
        length = int(self.headers.get("Content-Length", 0))
        if action not in ACTIONS or length > 500_000:
            return self.send_error(404)
        form = dict(urllib.parse.parse_qsl(self.rfile.read(length).decode()))
        try:
            with lock:
                profile = load_profile(user[0])
                target = act(action, form, profile)
                save_profile(user[0], profile)
        except AppError as e:
            return self.send_page(layout(f"<p>Fehler: {escape(str(e))}</p>", user[1]))
        self.send_response(303)
        self.send_header("Location", target)
        self.end_headers()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8099))
    print(f"YouTube Light läuft auf Port {port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
