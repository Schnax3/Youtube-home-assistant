"""YouTube Light: YouTube-Client Google-Konto freiwillig, ein eigenes Profil je HA-Benutzer."""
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
from html import escape, unescape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DATA = os.environ.get("DATA_DIR", "/data")
YT = "https://www.youtube.com/"
ALLOWED = os.environ.get("ALLOWED_IP", "172.30.32.2")  # nur der Ingress-Proxy
VIDEO_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
CHANNEL_RE = re.compile(r"UC[A-Za-z0-9_-]{22}")
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}

CSS = """:root{--bg:#0f0f10;--bg2:#1b1b1d;--bg3:#2a2a2d;--tx:#f1f1f1;--mu:#9a9aa0;--ac:#f03;--r:12px}
*{box-sizing:border-box}
body{margin:0;font:16px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--tx);-webkit-tap-highlight-color:transparent}
a{color:inherit;text-decoration:none}h1{font-size:20px;margin:14px 0 4px}h3{margin:20px 0 8px}
header{position:sticky;top:0;z-index:5;background:rgba(15,15,16,.97);border-bottom:1px solid var(--bg3)}
.top{display:flex;gap:10px;align-items:center;padding:8px 12px}
.brand{font-weight:700;font-size:18px;white-space:nowrap}.brand i{font-style:normal;color:var(--ac)}
.top form{display:flex;flex:1;min-width:0;max-width:640px;margin:0 auto}
.top input{flex:1;min-width:0;border-radius:22px 0 0 22px;border-right:0}
.top button{border-radius:0 22px 22px 0}
.who{color:var(--mu);font-size:13px;white-space:nowrap}
.tabs{display:flex;gap:8px;padding:0 12px 8px;overflow-x:auto}
.tabs a{padding:9px 16px;border-radius:20px;background:var(--bg2);white-space:nowrap}
.tabs a.on{background:var(--tx);color:var(--bg)}
input,button,textarea{font:inherit;color:var(--tx);min-height:44px;padding:8px 14px;border-radius:22px;border:1px solid var(--bg3);background:var(--bg2);touch-action:manipulation;-webkit-appearance:none}
textarea{border-radius:var(--r);width:100%}
button{cursor:pointer}button:active{background:var(--bg3)}
form[action="subscribe"] button,form[action="newlist"] button,form[action="import"] button{background:var(--ac);border-color:var(--ac);color:#fff}
main{padding:12px;max-width:1400px;margin:0 auto}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:16px 12px}
.c{min-width:0}.c>a{display:block}
.c img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:var(--r);background:var(--bg2);display:block}
.t{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin:8px 0 2px;font-weight:600;font-size:15px;line-height:1.3}
small{color:var(--mu)}
.row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.row form.i{margin:0}.row h3{margin:12px 0}
.li{display:flex;gap:10px;align-items:center;justify-content:space-between;padding:8px 8px 8px 16px;margin:8px 0;background:var(--bg2);border-radius:var(--r)}
.li a{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding:8px 0}.li form{margin:0}
form.i{display:inline-block;margin:6px 6px 0 0}
.empty{color:var(--mu);padding:24px 0;text-align:center}.ext{color:var(--mu)}
.cm{padding:10px 0;border-bottom:1px solid var(--bg3)}
details{margin:14px 0}summary{cursor:pointer;color:var(--mu);padding:8px 0}pre{white-space:pre-wrap}
#box{max-width:1100px;margin:0 auto}
#wrap{width:min(100%,calc((100vh - 190px) * 1.7778));margin:0 auto}
.pl{position:relative;padding-top:56.25%;background:#000;border-radius:var(--r);overflow:hidden}
.pl>div{position:absolute;top:0;left:0;width:100%;height:100%}.pl iframe{width:100%;height:100%;border:0}
#ov{touch-action:none;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}
#hud{pointer-events:none;display:none;align-items:center;justify-content:center;font-size:28px;font-weight:bold;text-shadow:0 0 6px #000}
#bar{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:10px 0}
#bar button{min-width:48px}#bar button.on{background:var(--ac);border-color:var(--ac);color:#fff}
#seek{flex:1 1 140px;min-width:100px;min-height:44px;accent-color:var(--ac)}#tm{color:var(--mu);font-size:14px}
#box:fullscreen{background:#000;display:flex;flex-direction:column;justify-content:center;max-width:none}
#box:fullscreen #wrap{width:min(100vw,calc((100vh - 64px) * 1.7778))}
#box:fullscreen #bar{padding:8px}
#box:-webkit-full-screen{background:#000;display:flex;flex-direction:column;justify-content:center;max-width:none}
#box:-webkit-full-screen #wrap{width:min(100vw,calc((100vh - 64px) * 1.7778))}
#box:-webkit-full-screen #bar{padding:8px}
@media (max-width:520px){.who,.brand span{display:none}main{padding:8px}}"""

PLAYER_HTML = (
    '<div id="box"><div id="wrap"><div class="pl"><div id="yt"></div><div id="ov"></div>'
    '<div id="hud"></div></div></div><div id="bar">'
    '<button id="pp">&#9654;</button><button id="b10">&minus;10</button><button id="f10">+10</button>'
    '<input type="range" id="seek" min="0" max="1000" value="0"><span id="tm">0:00</span>'
    '<button data-sp="1" class="on">1&times;</button><button data-sp="1.5">1,5&times;</button>'
    '<button data-sp="2">2&times;</button><button id="nx">N&auml;chstes</button>'
    '<button id="fs">Vollbild</button><button id="direct">Direkt</button></div></div>')

PLAYER_JS = r"""(function(){
var VID="__VID__",player=null,speed=1,hold=false,timer=null,pend=null,drag=false,caps=false;
function $(i){return document.getElementById(i)}
function fmt(t){t=Math.max(0,Math.floor(t||0));var h=Math.floor(t/3600),m=Math.floor(t%3600/60),s=t%60;return(h?h+":"+(m<10?"0":""):"")+m+":"+(s<10?"0":"")+s}
var f=document.createElement("iframe");
f.setAttribute("referrerpolicy","strict-origin-when-cross-origin");
f.setAttribute("allow","autoplay; fullscreen; encrypted-media; picture-in-picture");
f.src="https://www.youtube-nocookie.com/embed/"+VID+"?enablejsapi=1&autoplay=1&controls=0&disablekb=1&fs=0&rel=0&playsinline=1&iv_load_policy=3&cc_load_policy=0&origin="+encodeURIComponent(location.origin);
$("yt").appendChild(f);
var sc=document.createElement("script");sc.src="https://www.youtube.com/iframe_api";document.head.appendChild(sc);
window.onYouTubeIframeAPIReady=function(){player=new YT.Player(f,{events:{onReady:ready,onStateChange:state}})};
function ready(){capsOff();player.setPlaybackRate(speed);setInterval(tick,500)}
function capsOff(){try{player.unloadModule("captions");player.unloadModule("cc")}catch(e){}}
function state(e){$("pp").innerHTML=e.data===1?"&#10074;&#10074;":"&#9654;";if(e.data===1&&!caps){caps=true;capsOff()}}
function setSpeed(r){speed=r;if(player&&!hold)player.setPlaybackRate(r);var b=document.querySelectorAll("[data-sp]");for(var i=0;i<b.length;i++)b[i].className=(+b[i].getAttribute("data-sp")===r)?"on":""}
function toggle(){if(!player)return;player.getPlayerState()===1?player.pauseVideo():player.playVideo()}
function flash(t){var h=$("hud");h.textContent=t;h.style.display="flex";clearTimeout(h._t);h._t=setTimeout(function(){if(!hold)h.style.display="none"},700)}
function seekBy(d){if(!player)return;var t=player.getCurrentTime()+d,l=player.getDuration();player.seekTo(Math.max(0,l?Math.min(t,l-1):t),true);flash((d>0?"+":"−")+Math.abs(d)+" s")}
function startHold(){hold=true;if(player)player.setPlaybackRate(2);var h=$("hud");h.textContent="2× ▶▶";h.style.display="flex"}
function endHold(){if(!hold)return;hold=false;if(player)player.setPlaybackRate(speed);$("hud").style.display="none"}
function fs(){var b=$("box"),d=document;if(d.fullscreenElement||d.webkitFullscreenElement){(d.exitFullscreen||d.webkitExitFullscreen).call(d)}else{(b.requestFullscreen||b.webkitRequestFullscreen||function(){}).call(b)}}
function next(){var a=document.querySelector("#rel a");if(a)location.href=a.href}
var ov=$("ov");
function tap(e){var r=ov.getBoundingClientRect(),x=(e.clientX-r.left)/r.width;
 if(pend){clearTimeout(pend);pend=null;if(x<0.35)seekBy(-10);else if(x>0.65)seekBy(10);else fs();return}
 pend=setTimeout(function(){pend=null;toggle()},260)}
ov.addEventListener("contextmenu",function(e){e.preventDefault()});
ov.addEventListener("pointerdown",function(e){try{ov.setPointerCapture(e.pointerId)}catch(x){}clearTimeout(timer);timer=setTimeout(function(){timer=null;startHold()},350)});
ov.addEventListener("pointerup",function(e){if(timer){clearTimeout(timer);timer=null;tap(e)}else endHold()});
ov.addEventListener("pointercancel",function(){clearTimeout(timer);timer=null;endHold()});
var kt=null,kd=false;
document.addEventListener("keydown",function(e){var t=e.target.tagName;if(t==="INPUT"||t==="TEXTAREA")return;
 if(e.code==="Space"){e.preventDefault();if(e.repeat||kd)return;kd=true;kt=setTimeout(function(){kt=null;startHold()},350)}
 else if(e.key==="ArrowRight")seekBy(5);else if(e.key==="ArrowLeft")seekBy(-5);else if(e.key==="f"||e.key==="F")fs()});
document.addEventListener("keyup",function(e){if(e.code!=="Space")return;var t=e.target.tagName;if(t==="INPUT"||t==="TEXTAREA")return;e.preventDefault();kd=false;if(kt){clearTimeout(kt);kt=null;toggle()}else endHold()});
$("pp").onclick=toggle;$("b10").onclick=function(){seekBy(-10)};$("f10").onclick=function(){seekBy(10)};
$("fs").onclick=fs;$("nx").onclick=next;
$("direct").onclick=function(){var on=ov.style.display!=="none";ov.style.display=on?"none":"block";this.className=on?"on":""};
var sp=document.querySelectorAll("[data-sp]");for(var i=0;i<sp.length;i++)sp[i].onclick=function(){setSpeed(+this.getAttribute("data-sp"))};
var sk=$("seek");
sk.addEventListener("input",function(){drag=true;var l=player&&player.getDuration();if(l)$("tm").textContent=fmt(sk.value/1000*l)+" / "+fmt(l)});
sk.addEventListener("change",function(){drag=false;var l=player&&player.getDuration();if(l)player.seekTo(sk.value/1000*l,true);sk.blur()});
function tick(){if(!player||!player.getCurrentTime||drag)return;var c=player.getCurrentTime(),l=player.getDuration();if(l)sk.value=c/l*1000;$("tm").textContent=fmt(c)+(l?" / "+fmt(l):"")}
fetch("related?v="+VID).then(function(r){return r.text()}).then(function(h){var e=$("rel");e.className="";e.innerHTML=h}).catch(function(){$("rel").textContent="Vorschläge nicht ladbar."});
})();"""


NATIVE_HTML = (
    '<div id="box"><div id="wrap"><div class="pl"><div id="yt"><iframe '
    'src="https://www.youtube-nocookie.com/embed/__VID__?autoplay=1&amp;rel=0&amp;playsinline=1" '
    'allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowfullscreen '
    'referrerpolicy="strict-origin-when-cross-origin"></iframe></div></div></div></div>')

NATIVE_JS = r"""(function(){var e=document.getElementById("rel");
fetch("related?v=__VID__").then(function(r){return r.text()}).then(function(h){e.className="";e.innerHTML=h})
.catch(function(){e.textContent="Vorschl\u00e4ge nicht ladbar."})})();"""

cache = {}  # URL -> (Zeit, Text)
lock = threading.Lock()


class AppError(Exception):
    pass


def fetch(url, keep=False):
    """keep=True cacht die Antwort (nur für kleine Antworten, spart RAM sonst)."""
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
    if keep:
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


def is_short_entry(e):
    link = e.find("a:link", NS)
    return link is not None and "/shorts/" in link.get("href", "")


def channel_feed(cid):
    """Öffentlicher RSS-Feed eines Kanals (die letzten 15 Videos)."""
    try:
        root = ET.fromstring(fetch(YT + "feeds/videos.xml?channel_id=" + cid, keep=True))
    except (AppError, ET.ParseError):
        return []
    return [{"id": e.findtext("yt:videoId", "", NS), "title": e.findtext("a:title", "", NS),
             "channel": e.findtext("a:author/a:name", "", NS),
             "date": e.findtext("a:published", "", NS)} for e in root.findall("a:entry", NS) if not is_short_entry(e)]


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
        if "/shorts/" in json.dumps(v.get("navigationEndpoint", {})):
            continue
        text = lambda k: "".join(r.get("text", "") for r in v.get(k, {}).get("runs", []))
        ids = CHANNEL_RE.findall(json.dumps(v.get("ownerText", {})))
        result.append({"id": v.get("videoId", ""), "title": text("title"),
                       "channel": text("ownerText"), "cid": ids[0] if ids else ""})
    return result


rel_cache = {}


def lockup_channel(meta):
    try:
        return meta["metadata"]["contentMetadataViewModel"]["metadataRows"][0]["metadataParts"][0]["text"]["content"]
    except (KeyError, IndexError, TypeError):
        return ""


def parse_related(data):
    """Videos aus der Seitenleiste der Videoseite (altes und neues Format)."""
    out = []
    for v in walk(data, "compactVideoRenderer"):
        if "/shorts/" in json.dumps(v):
            continue
        t = v.get("title", {})
        by = v.get("longBylineText") or v.get("shortBylineText") or {}
        out.append({"id": v.get("videoId", ""),
                    "title": t.get("simpleText") or "".join(r.get("text", "") for r in t.get("runs", [])),
                    "channel": "".join(r.get("text", "") for r in by.get("runs", []))})
    for v in walk(data, "lockupViewModel"):
        if v.get("contentType") != "LOCKUP_CONTENT_TYPE_VIDEO" or "/shorts/" in json.dumps(v):
            continue
        meta = v.get("metadata", {}).get("lockupMetadataViewModel", {})
        out.append({"id": v.get("contentId", ""), "title": meta.get("title", {}).get("content", ""),
                    "channel": lockup_channel(meta)})
    return out


def related(vid):
    """Vorschläge aus der Videoseite, sonst Treffer zum Titel; nie vom eigenen Kanal, nie Shorts."""
    if vid in rel_cache:
        return rel_cache[vid]
    info = video_info(vid)
    videos = []
    try:
        html = fetch(YT + "watch?v=" + vid)
        m = re.search(r"ytInitialData\s*=\s*(?=\{)", html)
        if m:
            videos = parse_related(json.JSONDecoder().raw_decode(html, m.end())[0])
        del html
    except (AppError, ValueError):
        pass
    if len(videos) < 8:
        try:
            videos += search(info["title"])
        except AppError:
            pass
    seen, out = {vid}, []
    for v in videos:
        if v["id"] in seen or (info["channel"] and v.get("channel") == info["channel"]):
            continue
        seen.add(v["id"])
        out.append(v)
    out = out[:20]
    if out:
        if len(rel_cache) >= 30:
            rel_cache.clear()
        rel_cache[vid] = out
    return out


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


# ---------- Google (freiwillig: client_id/client_secret und/oder api_key) ----------
API = "https://www.googleapis.com/youtube/v3/"
OAUTH = "https://oauth2.googleapis.com/"
SCOPE = "https://www.googleapis.com/auth/youtube"
pending = {}  # Benutzer-ID -> laufende Geräte-Anmeldung


def options():
    try:
        with open(os.path.join(DATA, "options.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def oauth_ready():
    o = options()
    return bool(o.get("client_id") and o.get("client_secret"))


def http_json(url, form=None, body=None, headers=None, method=None):
    headers = dict(headers or {})
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data, headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read())["error"]
        except (ValueError, KeyError):
            raise AppError(f"Google: HTTP {e.code}")
        raise AppError("Google: " + str(err.get("message", "") if isinstance(err, dict) else err))
    except (urllib.error.URLError, TimeoutError) as e:
        raise AppError(f"Google nicht erreichbar: {e}")


def token_path(user):
    return profile_path(user).replace("profile_", "token_")


def logged_in(user):
    return oauth_ready() and os.path.exists(token_path(user))


def save_token(user, tok):
    tok["expires_at"] = time.time() + tok.get("expires_in", 3600) - 60
    fd = os.open(token_path(user), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(tok, f)


def access_token(user):
    with open(token_path(user)) as f:
        tok = json.load(f)
    if time.time() >= tok["expires_at"]:
        o = options()
        tok.update(http_json(OAUTH + "token", form={
            "client_id": o["client_id"], "client_secret": o["client_secret"],
            "refresh_token": tok["refresh_token"], "grant_type": "refresh_token"}))
        save_token(user, tok)
    return tok["access_token"]


def api(path, user=None, method=None, body=None, **params):
    """Mit Benutzer: dessen Google-Konto. Ohne: API-Schlüssel. GETs werden gecacht."""
    headers = {}
    if user:
        headers["Authorization"] = "Bearer " + access_token(user)
    else:
        headers["X-Goog-Api-Key"] = options()["api_key"]
    url = API + path + "?" + urllib.parse.urlencode(params)
    if method:
        cache.clear()
        return http_json(url, body=body, headers=headers, method=method)
    key = (user, url)
    hit = cache.get(key)
    if hit and time.time() - hit[0] < 900:
        return hit[1]
    result = http_json(url, headers=headers)
    if len(cache) >= 40:
        cache.clear()
    cache[key] = (time.time(), result)
    return result


def my_items(user, path, **params):
    """Alle Seiten einer eigenen Liste (höchstens 200 Einträge)."""
    items, page = [], {}
    for _ in range(4):
        r = api(path, user, part="snippet", mine="true", maxResults=50, **params, **page)
        items += r.get("items", [])
        if not r.get("nextPageToken"):
            break
        page = {"pageToken": r["nextPageToken"]}
    return items


def my_channels(user):
    return {i["snippet"]["resourceId"]["channelId"]: i["snippet"]["title"]
            for i in my_items(user, "subscriptions", order="alphabetical")}


DUR_RE = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")


def drop_shorts(user, videos):
    """API-Listen kennen keine Shorts-Markierung: Videos bis 60 Sekunden gelten als Short."""
    ids = [v["id"] for v in videos if VIDEO_RE.match(v["id"])][:50]
    if not ids:
        return videos
    try:
        r = api("videos", user, part="contentDetails", id=",".join(ids))
    except AppError:
        return videos
    short = set()
    for i in r.get("items", []):
        m = DUR_RE.match(i.get("contentDetails", {}).get("duration", ""))
        if m:
            h, mi, sec = (int(x or 0) for x in m.groups())
            if 0 < h * 3600 + mi * 60 + sec <= 60:
                short.add(i.get("id"))
    return [v for v in videos if v["id"] not in short]


def api_search(user, term):
    r = api("search", user, part="snippet", type="video", q=term, maxResults=24)
    return [{"id": i["id"]["videoId"], "title": unescape(i["snippet"]["title"]),
             "channel": i["snippet"]["channelTitle"], "cid": i["snippet"]["channelId"]}
            for i in r.get("items", [])]


def view_login(user):
    """Anmeldung per Gerätecode. Gibt (HTML, Refresh-Sekunden) zurück."""
    if not oauth_ready():
        return "<p>Bitte client_id und client_secret in der Add-on-Konfiguration eintragen.</p>", 0
    if logged_in(user):
        return "<p>Mit Google angemeldet ✅</p>" + button("logout", "Von Google abmelden"), 0
    o = options()
    p = pending.get(user)
    if not p or time.time() > p["expires_at"]:
        r = http_json(OAUTH + "device/code", form={"client_id": o["client_id"], "scope": SCOPE})
        p = pending[user] = dict(r, expires_at=time.time() + r["expires_in"],
                                 interval=r.get("interval", 5), next_poll=time.time() + r.get("interval", 5))
    elif time.time() >= p["next_poll"]:
        p["next_poll"] = time.time() + p["interval"]
        try:
            save_token(user, http_json(OAUTH + "token", form={
                "client_id": o["client_id"], "client_secret": o["client_secret"],
                "device_code": p["device_code"],
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code"}))
            del pending[user]
            cache.clear()
            return view_login(user)
        except AppError as e:
            msg = str(e).lower()
            if "slow" in msg or "forbidden" in msg:
                p["interval"] += 5
            elif "pending" not in msg and "precondition" not in msg:
                del pending[user]
                raise
    url = escape(p["verification_url"])
    return (f'<p>1. Öffne <a href="{url}" target="_blank" rel="noopener"><u>{url}</u></a></p>'
            f'<p>2. Gib diesen Code ein:</p><p style="font-size:32px">{escape(p["user_code"])}</p>'
            "<p>Die Seite aktualisiert sich selbst.</p>"), p["interval"] + 1


def comments(vid):
    if not options().get("api_key"):
        return ""
    try:
        r = api("commentThreads", part="snippet", videoId=vid, maxResults=20,
                order="relevance", textFormat="plainText")
    except AppError:
        return ""  # z. B. Kommentare deaktiviert
    out = "<h3>Kommentare</h3>"
    for i in r.get("items", []):
        c = i["snippet"]["topLevelComment"]["snippet"]
        out += (f'<div class="cm"><small>{escape(c.get("authorDisplayName", ""))}</small><br>'
                f'{escape(c.get("textDisplay", ""))}</div>')
    return out


def button(action, label, **fields):
    hidden = "".join(f'<input type="hidden" name="{k}" value="{escape(v)}">' for k, v in fields.items())
    return f'<form class="i" method="post" action="{action}">{hidden}<button>{escape(label)}</button></form>'


def grid(videos, extra=lambda v: ""):
    cards = []
    for v in videos:
        if not VIDEO_RE.match(v["id"]):
            continue
        cards.append(f'<div class="c"><a href="watch?v={v["id"]}">'
                     f'<img loading="lazy" src="https://i.ytimg.com/vi/{v["id"]}/mqdefault.jpg" alt="">'
                     f'<div class="t">{escape(v["title"])}</div><small>{escape(v.get("channel", ""))}</small></a>'
                     f'{extra(v)}</div>')
    return f'<div class="g">{"".join(cards)}</div>' if cards else '<p class="empty">Noch nichts hier.</p>'


def view_feed(q, p):
    channels = my_channels(p["user"]) if logged_in(p["user"]) else p["channels"]
    if not channels:
        return '<p class="empty">Noch keine Abos. <a href="channels"><u>Kanäle hinzufügen</u></a> oder suchen.</p>'
    with ThreadPoolExecutor(4) as pool:  # wenige Threads, wenig RAM
        videos = [v for feed in pool.map(channel_feed, list(channels)[:100]) for v in feed]
    videos.sort(key=lambda v: v["date"], reverse=True)
    return grid(videos[:48])


def view_search(q, p):
    term = q.get("q", "").strip()
    if not term:
        return '<p class="empty">Suchbegriff eingeben.</p>'
    user = p["user"]
    if logged_in(user):
        results, subs = drop_shorts(user, api_search(user, term)), my_channels(user)
    else:
        results = drop_shorts(None, api_search(None, term)) if options().get("api_key") else search(term)
        subs = p["channels"]
    return grid(results, lambda v: button("subscribe", "Abonnieren", channel=v["cid"])
                if v["cid"] and v["cid"] not in subs else "")


def view_channels(q, p):
    google = logged_in(p["user"])
    channels = my_channels(p["user"]) if google else p["channels"]
    html = ('<form class="row" method="post" action="subscribe"><input name="channel" placeholder="@Handle oder Kanal-URL" '
            'style="flex:1;min-width:200px"><button>Abonnieren</button></form><details><summary>Abos aus Google Takeout importieren</summary>'
            '<p>Inhalt der Abo-CSV hier einfügen:</p><form method="post" action="import">'
            '<textarea name="csv" rows="8"></textarea><button>Importieren</button></form></details>')
    if google:  # Import betrifft nur lokale Abos
        html = html[:html.index("<details>")]
    for cid, name in sorted(channels.items(), key=lambda c: c[1].lower()):
        html += (f'<div class="li"><a href="channel?id={cid}">{escape(name)}</a>'
                 f'{button("unsubscribe", "Entfernen", channel=cid)}</div>')
    return html


def view_channel(q, p):
    cid = q.get("id", "")
    if not CHANNEL_RE.fullmatch(cid):
        return "<p>Ungültiger Kanal.</p>"
    return grid(channel_feed(cid))


def view_playlists(q, p):
    html = ('<form class="row" method="post" action="newlist"><input name="name" placeholder="Neue Playlist" '
            'maxlength="60" style="flex:1;min-width:200px"><button>Anlegen</button></form>')
    if logged_in(p["user"]):
        html += '<h3>Google-Konto</h3><div class="li"><a href="playlist?id=LL">Gemochte Videos</a></div>'
        for i in my_items(p["user"], "playlists"):
            html += f'<div class="li"><a href="playlist?id={escape(i["id"])}">{escape(i["snippet"]["title"])}</a></div>'
        html += "<h3>Lokal</h3>"
    for name, videos in p["playlists"].items():
        html += (f'<div class="row"><h3>{escape(name)}</h3>{button("dellist", "Playlist löschen", name=name)}</div>'
                 + grid([dict(v, id=i) for i, v in videos.items()],
                        lambda v: button("remove", "Entfernen", name=name, v=v["id"])))
    return html


def view_playlist(q, p):
    pid = q.get("id", "")
    if not logged_in(p["user"]) or not re.fullmatch(r"[A-Za-z0-9_-]{2,64}", pid):
        return "<p>Playlist nicht verfügbar.</p>"
    page = {"pageToken": q["page"]} if q.get("page") else {}
    r = api("playlistItems", p["user"], part="snippet", playlistId=pid, maxResults=48, **page)
    vids = [{"id": i["snippet"]["resourceId"].get("videoId", ""), "title": i["snippet"]["title"],
             "channel": i["snippet"].get("videoOwnerChannelTitle", "")} for i in r.get("items", [])]
    html = grid(drop_shorts(p["user"], vids))
    if r.get("nextPageToken"):
        more = urllib.parse.urlencode({"id": pid, "page": r["nextPageToken"]})
        html += f'<p><a href="playlist?{escape(more)}">Mehr laden &raquo;</a></p>'
    return html


def video_info(vid):
    url = YT + "oembed?" + urllib.parse.urlencode({"url": YT + "watch?v=" + vid, "format": "json"})
    try:
        d = json.loads(fetch(url, keep=True))
    except (AppError, ValueError):
        return {"title": vid, "channel": ""}
    return {"title": d.get("title", vid), "channel": d.get("author_name", "")}


def view_watch(q, p):
    vid = q.get("v", "")
    if not VIDEO_RE.match(vid):
        return "<p>Ungültiges Video.</p>"
    info = video_info(vid)
    saves = "".join(button("add", "+ " + n, name=n, v=vid) for n in p["playlists"])
    if logged_in(p["user"]):
        saves += (button("rate", "👍 Like", v=vid, rating="like")
                  + button("rate", "Like entfernen", v=vid, rating="none"))
        saves += "".join(button("gadd", "+ Google: " + i["snippet"]["title"], id=i["id"], v=vid)
                         for i in my_items(p["user"], "playlists"))
    native = options().get("player") == "youtube"  # Einstellung "player" der Add-on-Konfiguration
    return ((NATIVE_HTML.replace("__VID__", vid) if native else PLAYER_HTML)
            + f'<h1>{escape(info["title"])}</h1><small>{escape(info["channel"])}</small><div class="row">{saves}</div>'
            f'<p><a class="ext" href="{YT}watch?v={vid}" target="_blank" rel="noopener">Auf youtube.com öffnen &#8599;</a></p>'
            '<h3>Vorschläge</h3><div id="rel" class="empty">Lade &hellip;</div>' + comments(vid)
            + "<script>" + (NATIVE_JS if native else PLAYER_JS).replace("__VID__", vid) + "</script>")


VIEWS = {"": view_feed, "feed": view_feed, "search": view_search, "channels": view_channels,
         "channel": view_channel, "playlist": view_playlist, "playlists": view_playlists, "watch": view_watch}


def act(action, f, p):
    """Ändert das Profil bzw. das Google-Konto und gibt die Zielseite zurück."""
    user = p["user"]
    if action == "logout":
        if os.path.exists(token_path(user)):
            os.remove(token_path(user))
        cache.clear()
        return "login"
    if logged_in(user):
        vid = f.get("v", "")
        if action == "subscribe":
            value = f.get("channel", "").strip()
            cid = value if CHANNEL_RE.fullmatch(value) else resolve_channel(value)[0]
            api("subscriptions", user, "POST", part="snippet",
                body={"snippet": {"resourceId": {"kind": "youtube#channel", "channelId": cid}}})
            return "channels"
        if action == "unsubscribe":
            r = api("subscriptions", user, part="id", mine="true", forChannelId=f.get("channel", ""))
            for i in r.get("items", []):
                api("subscriptions", user, "DELETE", id=i["id"])
            return "channels"
        if action == "rate" and VIDEO_RE.match(vid) and f.get("rating") in ("like", "none"):
            api("videos/rate", user, "POST", id=vid, rating=f["rating"])
            return "watch?v=" + vid
        if action == "gadd" and VIDEO_RE.match(vid):
            api("playlistItems", user, "POST", part="snippet", body={"snippet": {
                "playlistId": f.get("id", ""),
                "resourceId": {"kind": "youtube#video", "videoId": vid}}})
            return "watch?v=" + vid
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


ACTIONS = {"subscribe", "unsubscribe", "import", "newlist", "dellist", "add", "remove", "rate", "gadd", "logout"}


TABS = (("feed", "Abos"), ("channels", "Kanäle"), ("playlists", "Playlists"))


def layout(body, user_name, term="", refresh=0, active=""):
    meta = f'<meta http-equiv="refresh" content="{refresh}">' if refresh else ""
    tabs = list(TABS) + ([("login", "Google")] if oauth_ready() else [])
    tabs = "".join(f'<a href="{n}"{" class=on" if n == active else ""}>{t}</a>' for n, t in tabs)
    return ('<!doctype html><html lang="de"><head><meta charset="utf-8">' + meta +
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>YouTube Light</title><style>{CSS}</style></head><body><header><div class="top">'
            '<a class="brand" href="feed"><i>&#9654;</i> <span>YouTube Light</span></a>'
            f'<form action="search"><input name="q" type="search" placeholder="Suchen" value="{escape(term)}">'
            f'<button>Suchen</button></form><span class="who">{escape(user_name)}</span></div>'
            f'<div class="tabs">{tabs}</div></header><main>{body}</main></body></html>')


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
        name = url.path.strip("/")
        view = VIEWS.get(name)
        if not view and name not in ("login", "related"):
            return self.send_error(404)
        q = dict(urllib.parse.parse_qsl(url.query))
        if name == "related":
            vid = q.get("v", "")
            vids = related(vid) if VIDEO_RE.match(vid) else []
            return self.send_page(grid(vids) if vids else '<p class="empty">Keine Vorschläge gefunden.</p>')
        refresh = 0
        try:
            if name == "login":
                body, refresh = view_login(user[0])
            else:
                body = view(q, dict(load_profile(user[0]), user=user[0]))
        except AppError as e:
            body = f"<p>Fehler: {escape(str(e))}</p>"
            if logged_in(user[0]):
                body += button("logout", "Von Google abmelden")
        active = {"": "feed", "channel": "channels", "playlist": "playlists"}.get(name, name)
        self.send_page(layout(body, user[1], q.get("q", ""), refresh, active))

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
                profile["user"] = user[0]
                target = act(action, form, profile)
                del profile["user"]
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
