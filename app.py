#!/usr/bin/env python3
"""djlib: tag your rekordbox library fast (mood color, stars, playlists, comments) and sync it back.

  python3.13 app.py          then open http://localhost:8765  (opens automatically)

Reads rekordbox's database directly (works while rekordbox is open). Your edits wait as
"pending" until you press Sync, which only runs with rekordbox closed, backs up master.db
first, writes to rekordbox, and mirrors comment / stars / mood into the MP3 tags.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

try:
    from pyrekordbox.masterdb import MasterDatabase
except ImportError:
    sys.exit("pyrekordbox 0.5+ is missing. Run:  python3.13 -m pip install pyrekordbox mutagen")
from sqlalchemy import text

import grab as G

FROZEN = getattr(sys, "frozen", False)   # the downloadable app (PyInstaller), not a git copy
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def user_data_dir():
    """Where the downloadable app keeps your settings and pending edits (outside the app, so updates keep them)."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "recrate"
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "recrate"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "djlib"


DATA = Path(os.environ.get("DJLIB_DATA", user_data_dir() if FROZEN else HERE / "data"))
DATA.mkdir(parents=True, exist_ok=True)
if FROZEN and (sys.stdout is None or sys.stderr is None):   # the Windows app has no console: log to a file instead
    sys.stdout = sys.stderr = open(DATA / "djlib.log", "a", encoding="utf-8", buffering=1)
BACKUPS = Path(os.environ.get("DJLIB_BACKUPS", Path.home() / "Music" / "rb_backups"))
FAKE_DB = os.environ.get("DJLIB_FAKE_DB")  # testing only: an unencrypted stand-in database
PORT = int(os.environ.get("DJLIB_PORT", "8765"))
KEEP_BACKUPS = 10
try:
    VERSION = (HERE / "VERSION").read_text().strip()
except Exception:
    VERSION = "dev"

# your mood colors, in rekordbox's color order (rekordbox stores the color, the mood is your meaning)
MOODS = [
    {"n": 1, "mood": "Romantic", "color": "Pink", "hex": "#FF5FA2", "desc": "Romantic, sexy, vocal-heavy, commercial house, melodic pop vibes"},
    {"n": 2, "mood": "Aggro", "color": "Red", "hex": "#F0443A", "desc": "Peak energy, bangers, intense techno, aggressive drops"},
    {"n": 3, "mood": "Groovy", "color": "Orange", "hex": "#FF9A2E", "desc": "Groovy, upbeat, funky, warm house, feel-good disco vibes"},
    {"n": 4, "mood": "Poppy", "color": "Yellow", "hex": "#F5D33B", "desc": "Happy, poppy, sing-along, summer vibes"},
    {"n": 5, "mood": "Organic", "color": "Green", "hex": "#3CCB5A", "desc": "Organic, chill, deep house, nature-inspired, earthy"},
    {"n": 6, "mood": "Fresh", "color": "Aqua", "hex": "#2DD4D9", "desc": "Fresh, tropical, modern pop, airy tracks, moody but synth bright"},
    {"n": 7, "mood": "Moody", "color": "Blue", "hex": "#4A7BFF", "desc": "Darker, moody, melancholic, progressive, deep techno"},
    {"n": 8, "mood": "Dark", "color": "Purple", "hex": "#A35BFF", "desc": "Mysterious, hypnotic, trippy, minimal, after hours vibes"},
]
VIBES = ["Trippy", "Banger", "Vocals", "Groovy", "Tribal", "Pretty", "Dark", "Vibey", "Dubby"]
STARS = {"1": "Opener / chill", "3": "Solid groove", "5": "Peak hour"}
SETTINGS = {}   # the live settings (filled in when the app starts), for the helpers below


def moods():
    """rekordbox's 8 colors are fixed; what each one means (name, description) is yours to set."""
    mine = {int(m.get("n", 0)): m for m in SETTINGS.get("moods") or [] if isinstance(m, dict)}
    out = []
    for m in MOODS:
        x = mine.get(m["n"]) or {}
        out.append(dict(m, mood=(x.get("mood") or m["mood"]).strip()[:30], desc=(x.get("desc") if x.get("desc") is not None else m["desc"]).strip()[:200]))
    return out


def vibes():
    return SETTINGS.get("vibes") or VIBES


def stars():
    return dict(STARS, **{k: v for k, v in (SETTINGS.get("stars") or {}).items() if k in STARS and isinstance(v, str)})


# ================================================================ rekordbox access
def open_db():
    return MasterDatabase(path=FAKE_DB, unlock=False) if FAKE_DB else MasterDatabase()


def rb_running():
    if FAKE_DB:
        return os.environ.get("DJLIB_FAKE_RUNNING") == "1"
    try:
        from pyrekordbox.utils import get_rekordbox_pid
        return bool(get_rekordbox_pid())
    except Exception:
        return False


def db_dir(db):
    d = getattr(db, "db_directory", None) or getattr(db, "_db_dir", None)
    return Path(d) if d else Path(FAKE_DB).parent


def color_maps(rows):
    """rekordbox color id -> mood number (by color name), and back."""
    by_name = {m["color"].lower(): m["n"] for m in MOODS}
    to_mood, to_id = {}, {}
    for cid, name in rows:
        n = by_name.get((name or "").strip().lower())
        if n:
            to_mood[str(cid)] = n
            to_id[n] = str(cid)
    return to_mood, to_id


def read_library():
    db = open_db()
    try:
        q = lambda sql: db.session.execute(text(sql)).fetchall()
        to_mood, _ = color_maps(q("SELECT ID, Commnt FROM djmdColor"))
        tracks = {}
        for r in q("""
            SELECT c.ID, c.Title, a.Name, g.Name, k.ScaleName, l.Name, al.Name, c.BPM, c.Length,
                   c.Rating, c.ColorID, c.Commnt, c.FolderPath, c.StockDate, c.AnalysisDataPath,
                   c.FileSize, c.BitRate, c.DJPlayCount
            FROM djmdContent c
            LEFT JOIN djmdArtist a ON a.ID = c.ArtistID
            LEFT JOIN djmdGenre g ON g.ID = c.GenreID
            LEFT JOIN djmdKey k ON k.ID = c.KeyID
            LEFT JOIN djmdLabel l ON l.ID = c.LabelID
            LEFT JOIN djmdAlbum al ON al.ID = c.AlbumID
            WHERE IFNULL(c.rb_local_deleted, 0) = 0"""):
            tid = str(r[0])
            bpm = r[7] or 0
            tracks[tid] = {
                "id": tid, "title": r[1] or "", "artist": r[2] or "", "genre": r[3] or "",
                "key": r[4] or "", "label": r[5] or "", "album": r[6] or "",
                "bpm": round(bpm / 100, 1) if bpm > 1000 else bpm, "length": r[8] or 0,
                "stars": int(r[9] or 0), "color": to_mood.get(str(r[10] or "0"), 0),
                "comment": r[11] or "", "path": r[12] or "", "added": str(r[13] or ""), "pl": [],
                "_anlz": r[14] or "", "size": int(r[15] or 0), "bitrate": int(r[16] or 0), "plays": int(r[17] or 0),
            }
        playlists = []
        for r in q("""SELECT ID, Name, ParentID, Seq, Attribute, SmartList FROM djmdPlaylist
                      WHERE IFNULL(rb_local_deleted, 0) = 0"""):
            playlists.append({"id": str(r[0]), "name": r[1] or "", "parent": str(r[2] or "root"),
                              "seq": r[3] or 0, "folder": r[4] == 1, "smart": bool(r[5]) or r[4] == 4})
        for pid, cid in q("""SELECT PlaylistID, ContentID FROM djmdSongPlaylist
                             WHERE IFNULL(rb_local_deleted, 0) = 0"""):
            t = tracks.get(str(cid))
            if t is not None:
                t["pl"].append(str(pid))
        cue_rows = q("""SELECT ContentID, Kind, InMsec FROM djmdCue WHERE IFNULL(rb_local_deleted, 0) = 0""")
        set_hot_kinds({int(k or 0) for _, k, _ in cue_rows})
        for cid, kind, ms in cue_rows:
            t = tracks.get(str(cid))
            if t is not None:
                k, sec = int(kind or 0), round((ms or 0) / 1000, 3)
                t.setdefault("_cues", []).append({"kind": k, "t": sec, "name": LETTER_OF_KIND.get(k, "")})
                if k in LETTER_OF_KIND:
                    t.setdefault("_hot", {}).setdefault(LETTER_OF_KIND[k], sec)
        global SHARE_DIR
        SHARE_DIR = db_dir(db) / "share"
        return tracks, playlists
    finally:
        db.close()


# Hot cue letters. rekordbox 6 numbers hot cues A, B, C, D... as Kind 1, 2, 3, 5... (it skips 4).
# If your library does use Kind 4, it's plain 1-8 instead.
LETTERS = "ABCDEFGH"
LETTER_OF_KIND, KIND_OF_LETTER = {}, {}


def set_hot_kinds(seen):
    kinds = list(range(1, 9)) if 4 in seen else [1, 2, 3, 5, 6, 7, 8, 9]
    LETTER_OF_KIND.clear(); KIND_OF_LETTER.clear()
    for letter, k in zip(LETTERS, kinds):
        LETTER_OF_KIND[k], KIND_OF_LETTER[letter] = letter, k


set_hot_kinds(set())


def field_val(t, f):
    """A track's value for an editable field, as rekordbox has it."""
    if f == "remove":
        return False
    if f.startswith("pl:"):
        return f[3:] in t["pl"]
    if f.startswith("cue:"):
        return t.get("_hot", {}).get(f[4:])
    return t[f]


CUE_SKIP = {"ID", "ContentID", "ContentUUID", "UUID", "InMsec", "InFrame", "InMpegFrame", "InMpegAbs",
            "CueMicrosec", "InPointSeekInfo", "Kind", "usn", "rb_local_usn", "created_at", "updated_at"}


def cue_format(db):
    """Copy the format of a plain hot cue rekordbox made itself (same approach tools/rbcues.py proved)."""
    from pyrekordbox.masterdb import models as M
    plain = [c for c in db.query(M.DjmdCue).filter(M.DjmdCue.Kind > 0)
             if not getattr(c, "rb_local_deleted", 0) and (c.OutMsec or -1) in (-1, None) and (c.InMsec or 0) > 1000]
    ratio = lambda f, default: sorted((getattr(c, f) or 0) / c.InMsec for c in plain)[len(plain) // 2] if plain else default
    cols = [c.name for c in M.DjmdCue.__table__.columns]
    tpl = {k: getattr(plain[0], k) for k in cols} if plain else {"OutMsec": -1, "OutFrame": 0, "OutMpegFrame": 0,
                                                                 "OutMpegAbs": 0, "Color": -1, "ColorTableIndex": None,
                                                                 "ActiveLoop": 0, "BeatLoopSize": 0}
    return {"M": M, "cols": cols, "tpl": tpl, "frame": ratio("InFrame", 0.15), "micro": ratio("CueMicrosec", 1000.0)}


def write_cue(db, fmt, content, letter, sec):
    """Set hot cue `letter` to `sec` seconds (None removes it)."""
    M, kind = fmt["M"], KIND_OF_LETTER[letter]
    rows = [c for c in db.query(M.DjmdCue).filter(M.DjmdCue.ContentID == str(content.ID), M.DjmdCue.Kind == kind)
            if not getattr(c, "rb_local_deleted", 0)]
    if sec is None:
        for c in rows:
            db.delete(c)
        return
    ms = int(round(sec * 1000))
    timing = dict(InMsec=ms, InFrame=int(round(ms * fmt["frame"])), CueMicrosec=int(round(ms * fmt["micro"])),
                  InMpegFrame=0, InMpegAbs=0, InPointSeekInfo="")
    if rows:
        for k, v in timing.items():
            setattr(rows[0], k, v)
        for extra in rows[1:]:
            db.delete(extra)
        return
    fields = {k: v for k, v in fmt["tpl"].items() if k not in CUE_SKIP}
    fields.update(timing, ID=str(db.generate_unused_id(M.DjmdCue)), ContentID=str(content.ID),
                  ContentUUID=content.UUID, UUID=str(uuid.uuid4()), Kind=kind, Comment="")
    db.add(M.DjmdCue(**{k: v for k, v in fields.items() if k in fmt["cols"]}))


def backup_db():
    db = open_db()
    try:
        src = db_dir(db)
    finally:
        db.close()
    out = BACKUPS / ("djlib-" + time.strftime("%Y%m%d-%H%M%S"))
    out.mkdir(parents=True, exist_ok=True)
    for name in ("master.db", "masterPlaylists6.xml"):
        if (src / name).exists():
            shutil.copy2(src / name, out / name)
    old = sorted(p for p in BACKUPS.glob("djlib-*") if p.is_dir())
    for p in old[:-KEEP_BACKUPS]:
        shutil.rmtree(p, ignore_errors=True)
    return out


def named(db, kind, name):
    """ID of the artist / genre / label called `name`, adding it to rekordbox if it's new. Empty name clears it."""
    name = (name or "").strip()
    if not name:
        return None
    get, add = {"artist": (db.get_artist, db.add_artist), "genre": (db.get_genre, db.add_genre), "label": (db.get_label, db.add_label)}[kind]
    hit = get(Name=name).first()
    if hit is None:  # same name, different capitals: reuse it rather than make a near-duplicate
        hit = next((x for x in get() if (x.Name or "").strip().lower() == name.lower()), None)
    return (hit or add(name=name)).ID


TRACK_TABLES = ("DjmdCue", "DjmdActiveCensor", "DjmdMixerParam", "DjmdSongHotCueBanklist", "DjmdSongMyTag",
                "DjmdSongRelatedTracks", "DjmdSongSampler", "DjmdSongTagList", "DjmdSongHistory")


def remove_track(db, content):
    """Take a track out of the rekordbox collection: its playlist entries, cues and other linked rows, then the track."""
    from pyrekordbox.masterdb import models as M
    for song in list(db.get_playlist_songs(ContentID=content.ID)):
        db.remove_from_playlist(song.PlaylistID, song)
    for name in TRACK_TABLES:
        model = getattr(M, name, None)
        if model is not None:
            for row in list(db.query(model).filter(model.ContentID == str(content.ID))):
                db.delete(row)
    db.delete(content)


def _recycle_windows(path):
    """Windows Recycle Bin (recoverable), through the shell's own delete with undo."""
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                    ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL), ("hNameMappings", ctypes.c_void_p),
                    ("lpszProgressTitle", wintypes.LPCWSTR)]
    buf = ctypes.create_unicode_buffer(os.path.abspath(path) + "\0")   # the list ends with two nulls
    op = SHFILEOPSTRUCTW(None, 3, ctypes.cast(buf, wintypes.LPCWSTR), None, 0x0040 | 0x0010 | 0x0400 | 0x0004, False, None, None)
    r = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return "ok" if r == 0 and not op.fAnyOperationsAborted and not os.path.exists(path) else f"Recycle Bin refused it (code {r})"


def to_trash(path):
    """Move a file to the Trash / Recycle Bin (recoverable). Returns 'ok' or why not."""
    if not path or not os.path.exists(path):
        return "file not found"
    if os.name == "nt":
        try:
            return _recycle_windows(path)
        except Exception as e:
            return f"couldn't move it to the Recycle Bin ({e})"
    if sys.platform == "darwin":
        esc = path.replace("\\", "\\\\").replace('"', '\\"')
        r = subprocess.run(["osascript", "-e", f'tell application "Finder" to delete (POSIX file "{esc}")'], capture_output=True, text=True, timeout=30)
        if r.returncode == 0:
            return "ok"
        err = r.stderr.strip()
    else:
        err = "not a Mac"
    trash = Path.home() / ".Trash" if sys.platform == "darwin" else Path.home() / ".local" / "share" / "Trash" / "files"   # fallback: move it there ourselves
    try:
        trash.mkdir(exist_ok=True)
        dest = trash / os.path.basename(path)
        if dest.exists():
            dest = trash / f"{dest.stem} {time.strftime('%H%M%S')}{dest.suffix}"
        shutil.move(path, dest)
        return "ok"
    except Exception as e:
        return f"couldn't move to Trash ({err or e})"


# ---------------------------------------------------------------- genre lookup: Beatport + Discogs
# Only runs when you click 🔍 on a track. Nothing else leaves your Mac.
_BROWSER_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
_MIX_RE = re.compile(r"\s*[(\[](original|extended|radio|club|main)( mix| edit| version)?[)\]]", re.I)


def _ssl_ctx():
    """python.org's Python on a Mac often has no certificates of its own: use certifi, else macOS's own file."""
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    if os.path.exists("/etc/ssl/cert.pem"):
        return ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    return ssl.create_default_context()


def _http_get(url, headers, timeout=8):
    import urllib.request
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx()) as r:
        return r.read().decode("utf-8", "replace")


def _find_tracks(node):
    """The first list of Beatport track objects anywhere in the page's data (its layout moves around)."""
    stack = [node]
    while stack:
        x = stack.pop(0)
        if isinstance(x, list):
            if x and isinstance(x[0], dict) and "track_name" in x[0]:
                return x
            stack.extend(x)
        elif isinstance(x, dict):
            stack.extend(x.values())
    return []


def parse_beatport(page):
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', page, re.S)
    if not m:
        raise LookupError("Beatport's page has changed, so its results can't be read")
    return parse_beatport_data(json.loads(m.group(1)))


def parse_beatport_data(data):
    out = []
    for t in _find_tracks(data)[:8]:
        gs = [g.get("genre_name") for g in (t.get("genre") if isinstance(t.get("genre"), list) else [t.get("genre") or {}]) if g and g.get("genre_name")]
        sub = t.get("sub_genre") if isinstance(t.get("sub_genre"), dict) else ((t.get("sub_genre") or [{}])[0] if isinstance(t.get("sub_genre"), list) else {})
        out.append({
            "title": t.get("track_name") or "", "mix": t.get("mix_name") or "",
            "artists": ", ".join(a.get("artist_name", "") for a in t.get("artists") or []),
            "remixers": ", ".join(a.get("artist_name", "") for a in t.get("remixers") or []),
            "genre": gs[0] if gs else "", "subgenre": (sub or {}).get("sub_genre_name") or (sub or {}).get("name") or "",
            "label": (t.get("label") or {}).get("label_name", ""), "release": (t.get("release") or {}).get("release_name", ""),
            "bpm": t.get("bpm"), "key": t.get("key_name") or "", "date": (t.get("publish_date") or "")[:10],
            "url": t.get("url") or (f"https://www.beatport.com/track/-/{t.get('track_id')}" if t.get("track_id") else ""),
        })
    return out


def beatport_search(title, artist):
    import urllib.parse
    q = " ".join(x for x in (artist, _MIX_RE.sub("", title).strip()) if x)
    page = _http_get("https://www.beatport.com/search?q=" + urllib.parse.quote(q),
                     {"User-Agent": _BROWSER_UA, "Accept": "text/html", "Accept-Language": "en-US,en;q=0.9"})
    return parse_beatport(page)


def parse_discogs(data):
    out = []
    for r in (data.get("results") or [])[:8]:
        out.append({"title": r.get("title", ""), "year": str(r.get("year") or ""), "label": (r.get("label") or [""])[0],
                    "genres": r.get("genre") or [], "styles": r.get("style") or [], "format": ", ".join(dict.fromkeys(r.get("format") or [])),
                    "country": r.get("country") or "", "url": "https://www.discogs.com" + r["uri"] if r.get("uri") else ""})
    return out


def discogs_search(title, artist, token):
    import urllib.parse
    import urllib.error
    t = _MIX_RE.sub("", title).strip()
    h = {"User-Agent": f"recrate/{VERSION} +https://github.com/apneema/recrate", "Authorization": f"Discogs token={token}"}
    base = "https://api.discogs.com/database/search?"
    try:   # by track name first, then a plain search
        res = parse_discogs(json.loads(_http_get(base + urllib.parse.urlencode({"type": "release", "artist": artist, "track": t, "per_page": 8}), h)))
        if not res:
            res = parse_discogs(json.loads(_http_get(base + urllib.parse.urlencode({"type": "release", "q": f"{artist} {t}", "per_page": 8}), h)))
        return res
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise LookupError("Discogs didn't accept your token. Make a new one and paste it again.")
        raise


def lookup_genre(title, artist, token, beatport=True):
    """Both sites at once; each side reports its own results or its own problem.
    beatport=False: the Mac window looks Beatport up itself (a real browser tab gets past its bot check)."""
    from concurrent.futures import ThreadPoolExecutor

    def run(fn, *a):
        try:
            return {"results": fn(*a)}
        except LookupError as e:
            return {"error": str(e)}
        except Exception as e:   # offline, timed out, blocked…
            return {"error": f"Couldn't reach it ({type(e).__name__}: {str(e)[:120]})"}
    with ThreadPoolExecutor(2) as ex:
        bp = ex.submit(run, beatport_search, title, artist) if beatport else None
        dc = ex.submit(run, discogs_search, title, artist, token) if token else None
        return {"beatport": bp.result() if bp else {}, "discogs": dc.result() if dc else {"needs_token": True}}


def grab_post(S, path, b):
    g = S.grab
    if path == "/api/grab/now":   # the hotkey, or "Grab what's playing"
        try:
            return g.grab_now()
        except Exception as e:
            G.notify("DJ Grab", str(e)[:120])
            return {"ok": False, "status": "error", "text": str(e)[:200]}
    if path == "/api/grab/add":   # from the Spotify check
        n = sum(g.add(x.get("artist", ""), x.get("title", ""), x.get("secs", 0)) for x in b.get("items", []))
        return {"added": n}
    if path == "/api/grab/requeue":   # search again: a new line in wanted.txt
        items = {i["key"]: i for i in g.status()["items"]}
        n = sum(g.add(items[k]["artist"], items[k]["title"], 0, force=True) for k in b.get("keys", []) if k in items)
        return {"requeued": n}
    if path == "/api/grab/remove":
        return {"removed": g.remove(b.get("keys", []))}
    if path == "/api/grab/settings":
        with S.lock:
            S.settings["grab"] = G.clean_settings(b.get("grab") or {}, S.grab_cfg())
            S._save("settings.json", S.settings)
        g.write_config()
        g._lib = None
        hotkey_changed(S.grab_cfg()["hotkey"])
        return {"cfg": S.grab_cfg()}
    if path == "/api/grab/plugin":   # install / update the Nicotine+ plugin
        g.write_config()
        return {"plugin": G.install_plugin(g.dir, DATA / "backups")}
    if path == "/api/grab/pickfolder":   # Browse…: the computer's own folder picker (waits for the person)
        return {"path": G.pick_folder(str(b.get("start") or ""), str(b.get("prompt") or "Choose a folder")[:120])}
    if path == "/api/grab/paths":   # do these folders exist? (for the settings fields)
        return {p: os.path.isdir(os.path.expanduser(p)) for p in b.get("paths", [])[:30]}
    if path == "/api/spotify/check":
        tracks = G.load_spotify(b.get("text", ""), b.get("name", ""))
        if not tracks:
            return {"error": "No songs found in that file. Use an Exportify CSV or Spotify's YourLibrary.json."}
        r = g.check(tracks)
        r["counts"] = {k: sum(1 for x in r["rows"] if x["status"] == k) for k in ("have", "maybe", "missing")}
        return r
    return {"error": "unknown"}


HOTKEY = {"combo": None, "thread": None}


def hotkey_changed(combo):
    """Windows: the server itself listens for the hotkey. On a Mac the app window does it (it asks for the combo)."""
    HOTKEY["combo"] = combo
    if os.name == "nt" and HOTKEY.get("thread_id"):
        import ctypes
        ctypes.windll.user32.PostThreadMessageW(HOTKEY["thread_id"], 0x8001, 0, 0)   # re-register


def start_windows_hotkey(S):
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    VK = {**{c: ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"}, **{f"F{i}": 0x6F + i for i in range(1, 13)}}

    def parse(combo):
        mods, key = 0x4000, None   # MOD_NOREPEAT
        for part in (combo or "").replace(" ", "").split("+"):
            p = part.lower()
            if p in ("ctrl", "control", "cmd"):
                mods |= 0x2
            elif p in ("opt", "alt", "option"):
                mods |= 0x1
            elif p == "shift":
                mods |= 0x4
            elif p in ("win", "super"):
                mods |= 0x8
            else:
                key = VK.get(part.upper())
        return mods, key

    def loop():
        HOTKEY["thread_id"] = kernel32.GetCurrentThreadId()
        msg = wintypes.MSG()
        registered = False

        def register():
            nonlocal registered
            if registered:
                user32.UnregisterHotKey(None, 1)
            mods, key = parse(HOTKEY["combo"])
            registered = bool(key) and bool(user32.RegisterHotKey(None, 1, mods, key))
        register()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312:      # WM_HOTKEY
                threading.Thread(target=lambda: grab_post(S, "/api/grab/now", {}), daemon=True).start()
            elif msg.message == 0x8001:    # the combo changed in Settings
                register()
    HOTKEY["combo"] = S.grab_cfg()["hotkey"]
    threading.Thread(target=loop, daemon=True).start()


RELEASES = "https://github.com/apneema/recrate/releases"
UPDATE = {"checked": 0, "latest": None}


def update_info():
    """Is there a newer version? Asks GitHub at most every 6 hours."""
    if time.time() - UPDATE["checked"] > 6 * 3600:
        UPDATE["checked"] = time.time()
        try:
            r = json.loads(_http_get("https://api.github.com/repos/apneema/recrate/releases/latest",
                                     {"User-Agent": f"recrate/{VERSION}", "Accept": "application/vnd.github+json"}, timeout=5))
            UPDATE["latest"] = (r.get("tag_name") or "").lstrip("v") or None
        except Exception:
            UPDATE["latest"] = None   # private repo, offline… nothing to say

    def newer(a, b):
        try:
            return tuple(int(x) for x in a.split(".")) > tuple(int(x) for x in b.split("."))
        except ValueError:
            return False
    latest = UPDATE["latest"]
    return {"current": VERSION, "latest": latest, "newer": bool(latest and newer(latest, VERSION)), "url": RELEASES, "packaged": bool(FROZEN)}


def seed_cache(data):
    """First run: reuse the original have.py's tag cache, so the first check doesn't re-read every file."""
    mine, old = Path(data) / "grab_libcache.json", G.LEGACY / ".libcache.json"
    if not mine.exists() and old.exists():
        try:
            shutil.copy2(old, mine)
        except OSError:
            pass


def open_window(url):
    """Without the Mac window: open the app in its own app-style window (Edge or Chrome), else a browser tab."""
    if os.name == "nt":
        for exe in (r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe", r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
                    r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%LocalAppData%\Google\Chrome\Application\chrome.exe"):
            exe = os.path.expandvars(exe)
            if os.path.exists(exe):
                subprocess.Popen([exe, f"--app={url}", "--window-size=1400,900"])
                return
    webbrowser.open(url)


def deleted_ids(pl_ops, new_playlists, new_parent, base=()):
    """Every playlist id a pending delete takes away, children of deleted folders included."""
    parent = {p["id"]: p["parent"] for p in base}
    parent.update({k: (new_parent or {}).get(k, "root") for k in new_playlists})
    dead = set()
    for op in pl_ops:
        if op["op"] == "folder":
            parent[op["id"]] = op.get("parent") or "root"
        elif op["op"] == "move":
            parent[op["id"]] = op.get("parent") or "root"
        elif op["op"] == "delete":
            dead.add(op["id"])
    grew = True
    while grew:
        grew = False
        for k, v in parent.items():
            if v in dead and k not in dead:
                dead.add(k); grew = True
    return dead


def write_to_rekordbox(changes, new_playlists, pl_ops=(), new_parent=None):
    """changes: [{id, field, value}]; pl_ops: playlist renames / moves / deletes / new folders, in order.
    Everything lands in one commit, or nothing does."""
    db = open_db()
    try:
        _, mood_to_id = color_maps(db.session.execute(text("SELECT ID, Commnt FROM djmdColor")).fetchall())
        created = {}
        fmt = cue_format(db) if any(c["field"].startswith("cue:") for c in changes) else None
        new_parent = new_parent or {}
        dead = deleted_ids(pl_ops, new_playlists, new_parent)
        used = {c["field"][3:] for c in changes if c["field"].startswith("pl:")}
        real = lambda pid: created.get(pid, pid) if pid and pid != "root" else None
        for op in pl_ops:   # new folders first, so playlists can go in them
            if op["op"] == "folder" and op["id"] not in dead:
                created[op["id"]] = str(db.create_playlist_folder(op["name"], parent=real(op.get("parent"))).ID)
        for tmp, name in new_playlists.items():
            if tmp in used and tmp not in dead:
                created[tmp] = str(db.create_playlist(name, parent=real(new_parent.get(tmp))).ID)
        for op in pl_ops:
            pid = op["id"]
            if pid.startswith("new-") and pid not in created:
                continue   # a new playlist that was never used, or was deleted again
            if op["op"] == "rename":
                db.rename_playlist(real(pid), op["name"])
            elif op["op"] == "move":
                to = real(op.get("parent"))
                if to is None:   # top level: pyrekordbox's move only knows folders, so set it directly
                    pl = db.get_playlist(ID=real(pid)); pl.ParentID = "root"; pl.Seq = db.get_playlist(ParentID="root").count() + 1; pl.updated_at = datetime.datetime.now()
                else:
                    db.move_playlist(real(pid), parent=to)
                if getattr(db, "playlist_xml", None) is not None:   # pyrekordbox's move skips rekordbox's playlist file
                    try:
                        db.playlist_xml.update(real(pid), parent_id=to or "root")
                    except ValueError:
                        pass
        changes = [c for c in changes if not (c["field"].startswith("pl:") and c["field"][3:] in dead)]
        removing = {ch["id"] for ch in changes if ch["field"] == "remove" and ch["value"]}
        for op in pl_ops:   # deletes last; the tracks stay in the collection
            if op["op"] == "delete" and not op["id"].startswith("new-"):
                try:
                    db.delete_playlist(op["id"])
                except (ValueError, KeyError):
                    pass   # already gone (its folder was deleted)
        for ch in changes:
            if ch["id"] in removing:
                continue   # handled below, after the other tracks' changes
            c = db.get_content(ID=ch["id"])
            f, v = ch["field"], ch["value"]
            if f == "color":
                c.ColorID = mood_to_id.get(int(v), "0") if v else "0"
            elif f == "stars":
                c.Rating = int(v)
            elif f == "comment":
                c.Commnt = v
            elif f == "title":
                c.Title = v
            elif f == "artist":
                c.ArtistID = named(db, "artist", v)
            elif f == "genre":
                c.GenreID = named(db, "genre", v)
            elif f == "label":
                c.LabelID = named(db, "label", v)
            elif f.startswith("cue:"):
                write_cue(db, fmt, c, f[4:], v)
            elif f == "path":
                db.update_content_path(c, v, save=True, check_path=True, commit=False)   # also fixes the path in its analysis files
            elif f.startswith("pl:"):
                pid = created.get(f[3:], f[3:])
                song = db.get_playlist_songs(PlaylistID=pid, ContentID=c.ID).first()
                if v and song is None:
                    # replacing a duplicate that's being deleted? take its exact place in the playlist
                    spot = None
                    for rid in removing:
                        rs = db.get_playlist_songs(PlaylistID=pid, ContentID=rid).first()
                        rc = db.get_content(ID=rid) if rs is not None else None
                        if rc is not None and rc.ArtistID == c.ArtistID and abs((rc.Length or 0) - (c.Length or 0)) <= 2:
                            spot = rs.TrackNo
                            break
                    db.add_to_playlist(pid, c, track_no=spot) if spot else db.add_to_playlist(pid, c)
                elif not v and song is not None:
                    db.remove_from_playlist(pid, song)
        for tid in removing:
            c = db.get_content(ID=tid)
            if c is not None:
                remove_track(db, c)
        db.commit()
        return created
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def write_file_tags(path, mood, stars, comment, fields, info=None):
    """Mirror into the MP3 itself: comment (COMM), stars (POPM), mood (TXXX:MOOD), title / artist / genre / label (TPUB)."""
    if not path.lower().endswith(".mp3"):
        return "skipped (not an MP3)"
    if not os.path.exists(path):
        return "file not found (is the T7 plugged in?)"
    from mutagen.id3 import ID3, ID3NoHeaderError, COMM, POPM, TXXX, TIT2, TPE1, TCON, TPUB
    try:
        t = ID3(path)
    except ID3NoHeaderError:
        t = ID3()
    if "comment" in fields:
        for k in list(t.keys()):
            if k.startswith("COMM") and t[k].desc in ("", "ID3v1 Comment"):
                del t[k]
        if comment:
            t.add(COMM(encoding=3, lang="eng", desc="", text=comment))
    if "stars" in fields:
        t.delall("POPM:Windows Media Player 9 Series")
        if stars:
            t.add(POPM(email="Windows Media Player 9 Series", rating=[0, 1, 64, 128, 196, 255][stars], count=0))
    if "color" in fields:
        t.delall("TXXX:MOOD")
        m = next((x for x in moods() if x["n"] == mood), None)
        if m:
            t.add(TXXX(encoding=3, desc="MOOD", text=f'{m["mood"]} ({m["color"]})'))
    for f, frame in (("title", TIT2), ("artist", TPE1), ("genre", TCON), ("label", TPUB)):
        if f in fields:
            t.delall(frame.__name__)
            if (info or {}).get(f):
                t.add(frame(encoding=3, text=info[f]))
    ver = t.version[1] if getattr(t, "version", None) else 3
    t.save(path, v2_version=3 if ver == 3 else 4)
    return "ok"


# ================================================================ waveform + beat grid + phrases (rekordbox's own analysis)
SHARE_DIR = None
WAVE_CACHE = {}
# rekordbox phrase names depend on the track's overall "mood" (high / mid / low energy)
PHRASES = {
    1: {1: "Intro", 2: "Up", 3: "Down", 5: "Chorus", 6: "Outro"},
    2: {1: "Intro", 2: "Verse 1", 3: "Verse 2", 4: "Verse 3", 5: "Verse 4", 6: "Verse 5", 7: "Verse 6",
        8: "Bridge", 9: "Chorus", 10: "Outro"},
    3: {1: "Intro", 2: "Verse 1", 3: "Verse 1", 4: "Verse 1", 5: "Verse 2", 6: "Verse 2", 7: "Verse 2",
        8: "Bridge", 9: "Chorus", 10: "Outro"},
}


def read_wave(rel, cols=1000):
    """Color waveform (PWV5, 150 columns/s) squeezed to `cols`, downbeats, and phrases."""
    import numpy as np
    from pyrekordbox.anlz import AnlzFile
    if not rel or SHARE_DIR is None:
        return {"error": "no analysis"}
    d = (SHARE_DIR / rel.replace("\\", "/").strip("/")).parent
    dat, ext = d / "ANLZ0000.DAT", d / "ANLZ0000.EXT"
    out = {"cols": [], "down": [], "phr": [], "dur": 0, "color": False}
    times = beats = None
    if dat.exists():
        D = AnlzFile.parse_file(dat)
        if "PQTZ" in D.keys():
            b, bpm, t = D.get("PQTZ")
            beats, times = list(np.asarray(b)), np.asarray(t, float)
            out["down"] = [round(float(x), 3) for x, k in zip(times, beats) if k == 1]
            out["bpm"] = round(float(np.asarray(bpm)[0]), 2) if len(bpm) else 0
    X = AnlzFile.parse_file(ext) if ext.exists() else None
    if X is not None and "PWV5" in X.keys():
        h, c = X.get("PWV5")
        h, c = np.asarray(h, float), np.asarray(c, float)
        n = len(h)
        out["dur"], out["color"] = round(n / 150, 2), True
        edges = np.linspace(0, n, cols + 1).astype(int)
        for a, b in zip(edges[:-1], edges[1:]):
            b = max(b, a + 1)
            seg_h, seg_c = h[a:b], c[a:b]
            hh = float(np.percentile(seg_h, 75)) if len(seg_h) else 0.0  # max flattens techno into a wall
            w = seg_h + 1e-6
            rgb = (seg_c * w[:, None]).sum(0) / w.sum() if len(seg_c) else np.zeros(3)
            rgb = np.clip(rgb / np.array([14.0, 7.0, 7.0]), 0, 1)  # rekordbox RGB mode: red = lows, green = mids, blue = highs
            out["cols"].append([hh] + [int(255 * v ** 0.6) for v in rgb])
        top = max((col[0] for col in out["cols"]), default=0) or 1
        for col in out["cols"]:
            col[0] = int(min(1.0, col[0] / top * 0.95) * 255)
    elif dat.exists() and "PWAV" in AnlzFile.parse_file(dat).keys():
        hts, _ = AnlzFile.parse_file(dat).get("PWAV")
        hts = np.asarray(hts, float)
        out["cols"] = [[int(min(v, 31) / 31 * 255), 200, 205, 215] for v in hts]
        out["dur"] = float(times[-1]) if times is not None else 0
    if X is not None and "PSSI" in X.keys() and times is not None:
        try:
            p = X.get("PSSI")
            names = PHRASES.get(int(p.mood), {})
            for e in p.entries:
                i = int(e.beat) - 1
                if 0 <= i < len(times):
                    out["phr"].append({"t": round(float(times[i]), 3), "k": int(e.kind), "name": names.get(int(e.kind), "Phrase")})
            out["phr_mood"] = {1: "high", 2: "mid", 3: "low"}.get(int(p.mood), "")
        except Exception:
            pass
    return out


def bar_energy(w, down):
    cols, dur = w.get("cols") or [], w.get("dur") or 0
    if not cols or not dur:
        return []
    n, e = len(cols), []
    for b in range(len(down)):
        a = int(down[b] / dur * n)
        z = int((down[b + 1] if b + 1 < len(down) else dur) / dur * n)
        seg = [c[0] for c in cols[a:max(z, a + 1)]]
        e.append(sum(seg) / len(seg) if seg else 0)
    return e


def drop_candidates(w, down):
    """Every place that could be a drop, scored: how hard it hits x how long and deep the breakdown before it was."""
    e = bar_energy(w, down)
    if not e:
        return []
    hi = sorted(e)[int(len(e) * 0.9)] or 1
    phr = w.get("phr") or []
    near = lambda t: min(range(len(down)), key=lambda i: abs(down[i] - t))
    cand = {near(p["t"]): "phrase" for i, p in enumerate(phr)
            if p["name"] == "Chorus" and i > 0 and phr[i - 1]["name"] not in ("Chorus", "Intro")}
    for b in range(4, len(e) - 4):
        after, before = sum(e[b:b + 4]) / 4, sum(e[b - 4:b]) / 4
        if after >= 0.75 * hi and before < 0.8 * after and b not in cand:
            if not any(abs(b - c) < 8 for c in cand):
                cand[b] = "energy"
    out = []
    for b, src in cand.items():
        if b < 1 or b >= len(e):
            continue
        loud = sum(e[b:b + 16]) / max(1, len(e[b:b + 16])) / hi
        dip = 0          # bars of breakdown right before (small blips allowed)
        for k in range(b - 1, max(-1, b - 65), -1):
            if e[k] < 0.75 * loud * hi:
                dip = b - k
            elif b - k - dip > 2:
                break
        pre = e[max(0, b - 16):b]
        depth = max(0.0, 1 - (sum(pre) / len(pre)) / (loud * hi)) if pre and loud else 0
        if loud < 0.6 or dip < 2:
            continue
        if max(e[:max(0, b - dip)], default=0) < 0.75 * hi:   # nothing loud before the breakdown: that's the intro kicking in
            continue
        out.append({"bar": b, "t": down[b], "src": src, "dip": dip,
                    "score": round(loud * (1 + depth) * (1 + min(dip, 32) / 32), 3)})
    return sorted(out, key=lambda c: c["bar"])


def suggest_smart(w, b_rule="best", phrase_bars=32):
    """D = the big drop (strongest candidate), C = 32 bars before. B = a drop before C (strongest, or the first real one), A = 32 before B."""
    down = w.get("down") or []
    if len(down) < 2 * phrase_bars:
        return {"error": "track too short or no beat grid"}
    cands = drop_candidates(w, down)
    if not cands:
        return {"error": "no clear drop found", "drops": []}
    d = max(cands, key=lambda c: c["score"])
    before = [c for c in cands if c["bar"] <= d["bar"] - phrase_bars and c["dip"] >= 4]
    if not before:   # a late big drop: earlier drops with a shorter breakdown, or a bit closer to D, still count for B
        before = [c for c in cands if c["bar"] <= d["bar"] - phrase_bars] or [c for c in cands if c["bar"] <= d["bar"] - 16]
    flags = []
    if before:
        b = max(before, key=lambda c: c["score"]) if b_rule == "best" else before[0]
    else:   # the big drop comes early: it's B, and D is the best one after it
        after = [c for c in cands if c["bar"] >= d["bar"] + phrase_bars]
        b, d = d, (max(after, key=lambda c: c["score"]) if after else None)
    cues = [{"name": "A", "t": down[max(0, b["bar"] - phrase_bars)], "bar": max(0, b["bar"] - phrase_bars) + 1, "what": f"{phrase_bars} bars before drop B"},
            {"name": "B", "t": b["t"], "bar": b["bar"] + 1, "what": "drop" + (" (after a " + str(b["dip"]) + "-bar breakdown)" if b["dip"] else "")}]
    if b["bar"] < phrase_bars:
        flags.append(f"drop B is only {b['bar']} bars in: A set to bar 1")
    if d:
        c = d["bar"] - phrase_bars
        if c - b["bar"] >= 8:   # C needs its own spot: at least 8 bars after B
            cues.append({"name": "C", "t": down[c], "bar": c + 1, "what": f"{phrase_bars} bars before the big drop"})
        else:   # drop B already sits (about) 32 bars before D: one cue there, not two on top of each other
            flags.append(f"drop B is {phrase_bars} bars before the big drop, so C is left out")
        cues.append({"name": "D", "t": d["t"], "bar": d["bar"] + 1, "what": "the big drop"})
    else:
        flags.append("only one big drop found: C and D left empty")
    return {"cues": cues, "method": "smart-" + b_rule, "flags": flags,
            "drops": [{"bar": x["bar"] + 1, "t": x["t"], "score": x["score"]} for x in cands]}


def suggest_cues(w, phrase_bars=32, rule=None):
    rule = rule or CUE_RULE.get("rule", "smart-best")
    if rule == "off":   # no suggestions; the ▲ drop markers stay
        down = w.get("down") or []
        return {"cues": [], "flags": [], "method": "off",
                "drops": [{"bar": x["bar"] + 1, "t": x["t"], "score": x["score"]} for x in drop_candidates(w, down)] if len(down) > 8 else []}
    if rule.startswith("smart"):
        r = suggest_smart(w, "first" if rule.endswith("first") else "best", phrase_bars)
        if r.get("cues") or rule == "smart-only":
            return r
    r = suggest_classic(w, phrase_bars)
    if "drops" not in r:
        down = w.get("down") or []
        r["drops"] = [{"bar": x["bar"] + 1, "t": x["t"], "score": x["score"]} for x in drop_candidates(w, down)] if len(down) > 8 else []
    return r


CUE_RULE = {"rule": "smart-best"}


def cue_check(tracks, limit=400):
    """Compare suggestions with the B and D hot cues you set yourself. Read-only."""
    import random
    mine = [t for t in tracks.values() if t.get("_anlz") and ("B" in t.get("_hot", {}) or "D" in t.get("_hot", {}))]
    random.Random(1).shuffle(mine)
    rules = ["classic", "smart-first", "smart-best"]
    res = {r: {"B": [0, 0], "D": [0, 0], "early": 0, "late": 0} for r in rules}
    worst, checked = [], 0
    for t in mine[:limit]:
        w = wave_for(t)
        down = w.get("down") or []
        if w.get("error") or len(down) < 64:
            continue
        checked += 1
        barlen = (down[-1] - down[0]) / max(1, len(down) - 1)
        for r in rules:
            sg = {c["name"]: c["t"] for c in (suggest_cues(w, rule=r if r != "classic" else "classic").get("cues") or [])}
            for L in ("B", "D"):
                you = t["_hot"].get(L)
                if you is None:
                    continue
                res[r][L][1] += 1
                got = sg.get(L)
                if got is not None and abs(got - you) <= barlen * 1.1:
                    res[r][L][0] += 1
                elif got is not None:
                    res[r]["early" if got < you else "late"] += 1
                    if r == "smart-best" and len(worst) < 12:
                        worst.append({"title": t["title"], "artist": t["artist"], "cue": L, "yours": round(you, 1), "suggested": round(got, 1)})
    pct = lambda a: round(100 * a[0] / a[1]) if a[1] else None
    summary = {r: {"B": pct(v["B"]), "D": pct(v["D"]), "Bn": v["B"][1], "Dn": v["D"][1], "early": v["early"], "late": v["late"]} for r, v in res.items()}
    best = max(rules, key=lambda r: (summary[r]["B"] or 0) + (summary[r]["D"] or 0))
    return {"checked": checked, "with_cues": len(mine), "rules": summary, "best": best, "examples": worst}


def suggest_classic(w, phrase_bars=32):
    """Hot cues A-D: B = drop 1, A = 32 bars before; D = drop 2, C = 32 bars before.
    Drops come from rekordbox's phrase analysis (a chorus that follows a build or breakdown);
    when that isn't there, from the biggest energy jumps in the waveform, on the beat grid."""
    down = w.get("down") or []
    if len(down) < 2 * phrase_bars:
        return {"error": "track too short or no beat grid"}
    bar = lambda t: min(range(len(down)), key=lambda i: abs(down[i] - t))
    flags, method = [], "phrase"
    phr = w.get("phr") or []
    drops = [bar(p["t"]) for i, p in enumerate(phr)
             if p["name"] == "Chorus" and i > 0 and phr[i - 1]["name"] not in ("Chorus", "Intro")]

    def energy_drops():
        cols, dur = w.get("cols") or [], w.get("dur") or 0
        if not cols or not dur:
            return []
        n = len(cols)
        e = []
        for b in range(len(down)):
            a = int(down[b] / dur * n)
            z = int((down[b + 1] if b + 1 < len(down) else dur) / dur * n)
            seg = [c[0] for c in cols[a:max(z, a + 1)]]
            e.append(sum(seg) / len(seg) if seg else 0)
        hi = sorted(e)[int(len(e) * 0.9)] or 1
        score = {}
        for b in range(8, len(e) - 8):
            after, before = sum(e[b:b + 8]) / 8, sum(e[b - 8:b]) / 8
            # a drop needs a dip before it AND full energy earlier in the track (so not the intro kick-in)
            reached = max(e[:max(1, b - 8)]) >= 0.8 * hi
            if after >= 0.8 * hi and before < 0.85 * after and reached:
                score[b] = (after - before) * (1.15 if b % 8 == 0 else 1)
        picked = []
        for b in sorted(score, key=lambda k: -score[k]):
            if score[b] >= 0.4 * max(score.values()) and all(abs(b - p) >= phrase_bars for p in picked):
                picked.append(b)
        return sorted(picked)

    if not drops:
        drops, method = energy_drops(), "energy"
    if not drops:
        return {"error": "no clear drop found", "method": method}
    d1 = drops[0]
    later = [d for d in drops if d - d1 >= phrase_bars]
    if not later and method == "phrase":
        later = [d for d in energy_drops() if d - d1 >= phrase_bars]
        if later:
            flags.append("drop 2 from energy, not phrases: check by ear")
    cues = []
    a = d1 - phrase_bars
    if a < 0:
        flags.append(f"drop 1 is only {d1} bars in: A set to bar 1")
        a = 0
    cues += [{"name": "A", "t": down[a], "bar": a + 1, "what": f"{phrase_bars} bars before drop 1"},
             {"name": "B", "t": down[d1], "bar": d1 + 1, "what": "drop 1"}]
    if later:
        d2 = later[0]
        cues += [{"name": "C", "t": down[d2 - phrase_bars], "bar": d2 - phrase_bars + 1, "what": f"{phrase_bars} bars before drop 2"},
                 {"name": "D", "t": down[d2], "bar": d2 + 1, "what": "drop 2"}]
    else:
        flags.append(f"no second drop {phrase_bars}+ bars after drop 1: C and D left empty")
    if method == "energy":
        flags.append("no rekordbox phrase data: drops guessed from energy, check by ear")
    return {"cues": cues, "method": method, "flags": flags}


def wave_for(track):
    key = track.get("_anlz", "")
    if key not in WAVE_CACHE:
        if len(WAVE_CACHE) > 300:
            WAVE_CACHE.pop(next(iter(WAVE_CACHE)))
        try:
            WAVE_CACHE[key] = read_wave(key)
        except Exception as e:
            WAVE_CACHE[key] = {"error": f"{e.__class__.__name__}: {e}"}
    return WAVE_CACHE[key]


# ================================================================ app state
class State:
    def __init__(self):
        self.lock = threading.Lock()
        DATA.mkdir(parents=True, exist_ok=True)
        self.pending = self._load("pending.json", {"tracks": {}, "new_playlists": {}})
        self.pending.setdefault("pl_ops", []); self.pending.setdefault("new_parent", {})
        had = (DATA / "settings.json").exists()
        self.settings = self._load("settings.json", {"quick": []})
        if "setupDone" not in self.settings:
            self.settings["setupDone"] = had
        self.settings.setdefault("quick", [])
        self.grab = G.Grab(self.grab_cfg, DATA, self.collection)
        seed_cache(DATA)
        SETTINGS.clear(); SETTINGS.update(self.settings)
        self.settings = SETTINGS   # one dict: the helpers above always see what's saved
        self.tracks, self.playlists, self.loaded_at = {}, [], 0
        self.reload()

    def grab_cfg(self):
        """Grab settings: yours over the defaults (which pick up an existing ~/Music/Scripts/dj_grab)."""
        return G.clean_settings(self.settings.get("grab") or {}, G.defaults(DATA))

    def collection(self):
        """rekordbox's collection, for "do I already have it?": (id, artist, title, path)."""
        return [(tid, t.get("artist", ""), t.get("title", ""), t.get("path", "")) for tid, t in list(self.tracks.items())]

    def _load(self, name, default):
        try:
            return json.load(open(DATA / name, encoding="utf-8"))
        except Exception:
            return default

    def _save(self, name, obj):
        tmp = DATA / (name + ".tmp")
        json.dump(obj, open(tmp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        tmp.replace(DATA / name)

    def reload(self):
        self.tracks, self.playlists = read_library()
        self.loaded_at = time.time()

    def base(self, tid, field):
        t = self.tracks.get(tid)
        if t is None:
            return None
        return field_val(t, field)

    def view(self, tid):
        """A track as the app shows it: rekordbox values with your pending edits on top."""
        t = {k: v for k, v in self.tracks[tid].items() if not k.startswith("_")}
        dead = self.dead_pl()
        t["pl"] = [x for x in t["pl"] if x not in dead]
        t["hot"] = dict(self.tracks[tid].get("_hot", {}))
        t["remove"] = False
        p = self.pending["tracks"].get(tid, {})
        for f, e in p.items():
            if f.startswith("pl:"):
                pid = f[3:]
                if pid in dead:
                    continue
                if e["value"] and pid not in t["pl"]:
                    t["pl"].append(pid)
                if not e["value"] and pid in t["pl"]:
                    t["pl"].remove(pid)
            elif f.startswith("cue:"):
                t["hot"][f[4:]] = e["value"]
            else:
                t[f] = e["value"]
        t["pending"] = sorted(p.keys())
        return t

    def all_playlists(self):
        """rekordbox's playlists with your pending renames, moves, deletes and new ones applied."""
        np_ = self.pending.get("new_parent", {})
        pls = [dict(p) for p in self.playlists] + [{"id": k, "name": v, "parent": np_.get(k, "root"), "seq": 10**6, "folder": False, "smart": False, "new": True}
                                                     for k, v in self.pending["new_playlists"].items()]
        by = {p["id"]: p for p in pls}
        for i, op in enumerate(self.pending.get("pl_ops", [])):
            if op["op"] == "folder":
                p = {"id": op["id"], "name": op["name"], "parent": op.get("parent") or "root", "seq": 10**6 + i, "folder": True, "smart": False, "new": True}
                pls.append(p); by[p["id"]] = p
            elif op["id"] in by:
                p = by[op["id"]]
                if op["op"] == "rename":
                    p["name"], p["renamed"] = op["name"], True
                elif op["op"] == "move":
                    p["parent"], p["seq"], p["moved"] = op.get("parent") or "root", 10**6 + i, True
        dead = deleted_ids(self.pending.get("pl_ops", []), self.pending["new_playlists"], np_, self.playlists)
        return [p for p in pls if p["id"] not in dead]

    def dead_pl(self):
        """Playlists a pending delete takes away (cached until the playlist changes do)."""
        key = json.dumps([self.pending.get("pl_ops", []), self.pending.get("new_parent", {})])
        if getattr(self, "_dead_key", None) != key:
            self._dead_key = key
            self._dead = deleted_ids(self.pending.get("pl_ops", []), self.pending["new_playlists"], self.pending.get("new_parent", {}), self.playlists)
        return self._dead

    def pl_op(self, op):
        ok = {"rename", "move", "delete", "folder"}
        if op.get("op") not in ok:
            raise ValueError("unknown playlist change")
        o = {"op": op["op"], "id": str(op.get("id") or "")}
        if o["op"] in ("rename", "folder"):
            o["name"] = str(op.get("name") or "").strip()[:120] or "New folder"
        if o["op"] in ("move", "folder"):
            o["parent"] = str(op.get("parent") or "root")
        if o["op"] == "folder":
            o["id"] = "new-f" + str(int(time.time() * 1000))
        self.pending["pl_ops"].append(o)
        self._save("pending.json", self.pending)
        return o["id"]

    def pl_undo(self):
        if self.pending.get("pl_ops"):
            self.pending["pl_ops"].pop()
            self._save("pending.json", self.pending)

    def pending_count(self):
        return sum(len(v) for v in self.pending["tracks"].values()) + len(self.pending.get("pl_ops", []))

    def edit(self, edits):
        changed = set()
        for e in edits:
            tid, f, v = str(e["id"]), e["field"], e["value"]
            cue = re.fullmatch(r"cue:[A-H]", f)
            if tid not in self.tracks or not (f in ("color", "stars", "comment", "title", "artist", "genre", "label", "remove", "path") or f.startswith("pl:") or cue):
                continue
            if f == "color":
                v = int(v or 0)
            elif f == "stars":
                v = max(0, min(5, int(v or 0)))
            elif f == "comment":
                v = str(v or "")
            elif cue:
                v = None if v is None else max(0.0, round(float(v), 3))
            elif f == "remove":
                v = bool(v)
            elif f == "path":
                v = str(v or "")
                if not os.path.isfile(v):
                    continue
            elif f in ("title", "artist", "genre", "label"):
                v = " ".join(str(v or "").split())[:300]
                if f == "title" and not v:
                    continue
            else:
                v = bool(v)
            b = self.base(tid, f)
            p = self.pending["tracks"].setdefault(tid, {})
            if v == b:
                p.pop(f, None)
            else:
                p[f] = {"value": v, "base": b}
            if not p:
                self.pending["tracks"].pop(tid, None)
            changed.add(tid)
        self._save("pending.json", self.pending)
        return [self.view(t) for t in changed]

    def new_playlist(self, name, parent=None):
        tmp = "new-" + str(int(time.time() * 1000))
        self.pending["new_playlists"][tmp] = name.strip()[:120] or "New playlist"
        if parent and parent != "root":
            self.pending.setdefault("new_parent", {})[tmp] = str(parent)
        self._save("pending.json", self.pending)
        return tmp

    def preview(self):
        """Compare pending edits with what's in rekordbox right now (it may have changed since)."""
        fresh, _ = read_library()
        pl_names = {p["id"]: p["name"] for p in self.all_playlists()}
        changes, conflicts, already = [], [], 0
        for tid, fields in self.pending["tracks"].items():
            ft = fresh.get(tid)
            if ft is None:
                continue
            for f, e in fields.items():
                now = field_val(ft, f)
                row = {"key": f"{tid}|{f}", "id": tid, "field": f, "title": ft["title"], "artist": ft["artist"],
                       "from": e["base"], "to": e["value"], "rekordbox": now,
                       "playlist": pl_names.get(f[3:], "") if f.startswith("pl:") else ""}
                if now == e["value"]:
                    already += 1
                elif now != e["base"]:
                    conflicts.append(row)
                else:
                    changes.append(row)
        base = {p["id"]: p["name"] for p in self.playlists}
        base.update(self.pending["new_playlists"])
        names, pl_rows = dict(base), []
        for op in self.pending.get("pl_ops", []):
            nm = names.get(op["id"], "?")
            if op["op"] == "rename":
                pl_rows.append(f"Rename playlist “{nm}” → “{op['name']}”"); names[op["id"]] = op["name"]
            elif op["op"] == "move":
                pl_rows.append(f"Move “{nm}” into {('“' + names.get(op['parent'], '?') + '”') if op.get('parent') not in (None, '', 'root') else 'the top level'}")
            elif op["op"] == "delete":
                pl_rows.append(f"Delete “{nm}” (its tracks stay in your collection)")
            elif op["op"] == "folder":
                pl_rows.append(f"New folder “{op['name']}”"); names[op["id"]] = op["name"]
        return {"changes": changes, "conflicts": conflicts, "already": already, "pl_ops": pl_rows,
                "rekordbox_running": rb_running(), "pending": self.pending_count()}

    def sync(self, choices):
        if rb_running():
            return {"ok": False, "error": "rekordbox is open. Quit it, then sync."}
        pv = self.preview()
        todo = pv["changes"] + [c for c in pv["conflicts"] if choices.get(c["key"], "app") == "app"]
        report = {"ok": True, "written": len(todo), "kept_rekordbox": len(pv["conflicts"]) - (len(todo) - len(pv["changes"])),
                  "files": {"ok": 0, "problems": []}}
        ops = self.pending.get("pl_ops", [])
        report["playlists"] = len(ops)
        if todo or ops:
            report["backup"] = str(backup_db())
            write_to_rekordbox([{"id": c["id"], "field": c["field"], "value": c["to"]} for c in todo],
                               self.pending["new_playlists"], ops, self.pending.get("new_parent", {}))
            gone = {c["id"] for c in todo if c["field"] == "remove" and c["to"]}
            report["relinked"] = [self.view(c["id"])["title"] for c in todo if c["field"] == "path"]
            report["removed"], report["trash"] = len(gone), {"ok": 0, "problems": []}
            for tid in gone:
                v = self.view(tid)
                res = to_trash(v["path"])
                if res == "ok":
                    report["trash"]["ok"] += 1
                else:
                    report["trash"]["problems"].append({"title": v["title"], "result": res})
            by_track = {}
            for c in todo:
                if c["id"] not in gone and not c["field"].startswith(("pl:", "cue:", "remove", "path")):
                    by_track.setdefault(c["id"], set()).add(c["field"])
            for tid, fields in by_track.items():
                v = self.view(tid)
                try:
                    res = write_file_tags(v["path"], v["color"], v["stars"], v["comment"], fields, v)
                except Exception as e:
                    res = f"error: {e.__class__.__name__}: {e}"
                if res == "ok":
                    report["files"]["ok"] += 1
                else:
                    report["files"]["problems"].append({"title": v["title"], "result": res})
        self.pending = {"tracks": {}, "new_playlists": {}, "pl_ops": [], "new_parent": {}}
        self._save("pending.json", self.pending)
        self.reload()
        return report

    def discard(self):
        self.pending = {"tracks": {}, "new_playlists": {}, "pl_ops": [], "new_parent": {}}
        self._save("pending.json", self.pending)


def file_status(tracks):
    """Which files are gone: ones on a drive that isn't plugged in are 'offline', not missing."""
    missing, offline = [], {}
    for tid, t in tracks.items():
        p = t.get("path") or ""
        if not p or os.path.exists(p):
            continue
        drive = drive_of(p)
        if drive and not os.path.isdir(drive[1]):
            offline[drive[0]] = offline.get(drive[0], 0) + 1
        else:
            missing.append(tid)
    return {"missing": missing, "offline": offline}


def drive_of(p):
    """(name, mount) of the removable drive a path is on, or None: /Volumes/NAME on a Mac, E:\\ on Windows."""
    m = re.match(r"/Volumes/([^/]+)/", p)
    if m:
        return m.group(1), "/Volumes/" + m.group(1)
    m = re.match(r"([A-Za-z]):[\\/]", p)
    if m and m.group(1).upper() != (os.environ.get("SystemDrive", "C:")[:1] or "C").upper():
        return m.group(1).upper() + ":", m.group(1).upper() + ":\\"
    return None


def search_roots():
    """Your Music folder plus every plugged-in drive."""
    roots = [str(Path.home() / "Music")]
    if os.name == "nt":
        sysd = (os.environ.get("SystemDrive", "C:")[:1] or "C").upper()
        roots += [f"{c}:\\" for c in "DEFGHIJKLMNOPQRSTUVWXYZ" if c != sysd and os.path.isdir(f"{c}:\\")]
    else:
        roots += [str(p) for p in Path("/Volumes").glob("*") if p.is_dir() and not p.is_symlink() and p.name not in ("Macintosh HD", "Recovery")]
    return roots


AUDIO_EXT = {".mp3", ".wav", ".aiff", ".aif", ".flac", ".m4a", ".aac", ".alac", ".ogg", ".wma"}


def find_missing(tracks, missing_ids, roots=None, limit_s=90):
    """Look for missing tracks' files by name (and size) under ~/Music and every plugged-in drive."""
    start = time.time()
    roots = roots or search_roots()
    skip = {"Library", ".Trashes", ".Spotlight-V100", ".fseventsd", "node_modules", ".git", "rb_backups", "PIONEER", "Contents"}
    by_name, scanned, cut = {}, 0, False
    for root in roots:
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in skip]
            for fn in files:
                if os.path.splitext(fn)[1].lower() in AUDIO_EXT:
                    by_name.setdefault(fn.lower(), []).append(os.path.join(dirpath, fn))
                    scanned += 1
            if time.time() - start > limit_s:
                cut = True
                break
        if cut:
            break
    out, unmatched = [], []
    for tid in missing_ids:
        t = tracks.get(tid)
        if not t:
            continue
        cands = [p for p in by_name.get(os.path.basename(t["path"]).lower(), []) if p != t["path"]]
        if not cands:
            unmatched.append({"id": tid, "title": t["title"], "artist": t["artist"], "old": t["path"]})
            continue
        sized = [p for p in cands if t.get("size") and os.path.getsize(p) == t["size"]]
        best = sized or cands
        out.append({"id": tid, "title": t["title"], "artist": t["artist"], "old": t["path"], "new": best[0],
                    "kind": "sure" if len(sized) == 1 else "likely", "options": best[:5]})
    return {"matches": out, "unmatched": unmatched, "scanned": scanned, "roots": roots,
            "seconds": round(time.time() - start, 1), "cut_short": cut}


def file_problem(path):
    """Why a track's file can't be read, in plain words (None if it can)."""
    try:
        with open(path, "rb") as fh:
            fh.read(1)
        return None
    except PermissionError:
        return ("macOS is blocking re:crate from the drive. Open System Settings → Privacy & Security → "
                "Files and Folders → re:crate and turn on Removable Volumes (or add re:crate under Full Disk Access).")
    except FileNotFoundError:
        parts = Path(path).parts
        if len(parts) > 2 and parts[1] == "Volumes" and not Path("/", "Volumes", parts[2]).exists():
            return f"The drive {parts[2]} isn't connected."
        return f"File not found: {path}"
    except OSError as e:
        return f"Can't read the file: {e.strerror or e}"


# ================================================================ web server
class Handler(BaseHTTPRequestHandler):
    state: State = None

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        u = urlparse(self.path)
        S = self.state
        try:
            if u.path in ("/", "/index.html"):
                body = (HERE / "static" / "index.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif u.path == "/api/library":
                with S.lock:
                    if parse_qs(u.query).get("reload"):
                        S.reload()
                    self._json({"tracks": [S.view(t) for t in S.tracks], "playlists": S.all_playlists(), "files": file_status(S.tracks),
                                "moods": moods(), "vibes": vibes(), "stars": stars(), "settings": S.settings,
                                "grabHotkey": S.grab_cfg()["hotkey"],
                                "platform": sys.platform,
                                "pending": S.pending_count(), "rekordbox_running": rb_running()})
            elif u.path == "/api/status":
                self._json({"pending": S.pending_count(), "rekordbox_running": rb_running(), "version": VERSION})
            elif u.path == "/api/sync/preview":
                with S.lock:
                    self._json(S.preview())
            elif u.path == "/api/update":
                return self._json(update_info())
            elif u.path == "/api/grab":   # slow-ish (checks your folders), so outside the lock
                st = S.grab.status()
                return self._json(dict(st, cfg=S.grab_cfg(), plugin=G.plugin_status(), last=S.grab.last, platform=sys.platform))
            elif u.path.startswith("/api/lookup/"):   # 🔍: Beatport + Discogs for one track (outside the lock: it waits on the internet)
                with S.lock:
                    v = S.view(unquote(u.path[12:])) if unquote(u.path[12:]) in S.tracks else None
                    token = S.settings.get("discogsToken", "")
                if not v:
                    self._json({"error": "unknown track"})
                else:
                    bp = parse_qs(u.query).get("beatport", ["1"])[0] != "0"
                    self._json(dict(lookup_genre(v["title"], v["artist"], token, bp), query=f'{v["artist"]} {_MIX_RE.sub("", v["title"]).strip()}'))
            elif u.path.startswith("/api/wave/"):
                t = S.tracks.get(unquote(u.path[10:]))
                if not t:
                    self._json({"error": "unknown track"})
                else:
                    w = dict(wave_for(t))
                    w["cues"] = sorted(t.get("_cues", []), key=lambda c: c["t"])
                    w["has_hot"] = any(c["kind"] > 0 for c in w["cues"])
                    if not w.get("error"):   # always: missing letters are filled around the cues you already have
                        w["suggest"] = suggest_cues(w)
                    self._json(w)
            elif u.path.startswith("/api/filecheck/"):
                t = S.tracks.get(unquote(u.path[15:]))
                self._json({"problem": file_problem(t["path"]) if t else "unknown track", "path": t["path"] if t else ""})
            elif u.path.startswith("/audio/"):
                self._audio(unquote(u.path[7:]))
            else:
                self._json({"error": "not found"}, 404)
        except Exception as e:
            self._json({"error": f"{e.__class__.__name__}: {e}"}, 500)

    def do_POST(self):
        u = urlparse(self.path)
        S = self.state
        try:
            b = self._body()
            if u.path == "/api/cuecheck":   # slow (reads analysis files), so outside the lock
                return self._json(cue_check(S.tracks, int(b.get("limit", 400))))
            if u.path.startswith("/api/grab/") or u.path == "/api/spotify/check":
                return self._json(grab_post(S, u.path, b))
            if u.path == "/api/findmissing":   # slow (walks your folders), so outside the lock
                ids = [str(x) for x in b.get("ids", [])] or file_status(S.tracks)["missing"]
                return self._json(find_missing(S.tracks, ids, b.get("roots") or None))
            with S.lock:
                if u.path == "/api/edit":
                    self._json({"tracks": S.edit(b.get("edits", [])), "pending": S.pending_count()})
                elif u.path == "/api/spotify/playlist":   # Spotify check → a rekordbox playlist of the songs you have
                    ids = [str(x) for x in b.get("ids", []) if str(x) in S.tracks]
                    tmp = S.new_playlist(b.get("name", "") or "Spotify", b.get("parent"))
                    tracks = S.edit([{"id": i, "field": "pl:" + tmp, "value": True} for i in dict.fromkeys(ids)])
                    self._json({"id": tmp, "playlists": S.all_playlists(), "tracks": tracks, "pending": S.pending_count()})
                elif u.path == "/api/playlist/new":
                    tmp = S.new_playlist(b.get("name", ""), b.get("parent"))
                    self._json({"id": tmp, "playlists": S.all_playlists()})
                elif u.path == "/api/beatport/parse":   # the Mac window's Beatport page data → results
                    try:
                        self._json({"results": parse_beatport_data(json.loads(b.get("data") or "{}"))})
                    except (ValueError, LookupError):
                        self._json({"error": "Beatport's page has changed, so its results can't be read"})
                elif u.path == "/api/playlist/op":   # rename / move / delete / new folder, pending until Sync
                    pid = S.pl_op(b)
                    self._json({"id": pid, "playlists": S.all_playlists(), "pending": S.pending_count()})
                elif u.path == "/api/playlist/undo":
                    S.pl_undo()
                    self._json({"playlists": S.all_playlists(), "pending": S.pending_count()})
                elif u.path == "/api/settings":
                    if "quick" in b:
                        S.settings["quick"] = [str(x) for x in b["quick"]][:5]
                    if "recent" in b:
                        S.settings["recent"] = [str(x) for x in b["recent"]][:3]
                    if "player" in b:
                        pl = b["player"]
                        S.settings["player"] = {"shuffle": bool(pl.get("shuffle")), "auto": bool(pl.get("auto", True)), "tag": bool(pl.get("tag")),
                                                "start": pl.get("start") if pl.get("start") in ("start", "A", "B") else "B",
                                                "vol": max(0.0, min(1.0, float(pl.get("vol", 1))))}
                    if isinstance(b.get("moods"), list):
                        S.settings["moods"] = [{"n": int(m["n"]), "mood": str(m.get("mood") or "")[:30], "desc": str(m.get("desc") or "")[:200]}
                                               for m in b["moods"] if isinstance(m, dict) and str(m.get("n", "")).isdigit() and 1 <= int(m["n"]) <= 8]
                    if isinstance(b.get("vibes"), list):
                        S.settings["vibes"] = [" ".join(str(v).split())[:40] for v in b["vibes"] if str(v).strip()][:40]
                    if isinstance(b.get("stars"), dict):
                        S.settings["stars"] = {k: str(v)[:40] for k, v in b["stars"].items() if k in STARS}
                    if "setupDone" in b:
                        S.settings["setupDone"] = bool(b["setupDone"])
                    if b.get("cueRule") in ("classic", "smart-first", "smart-best", "off"):
                        S.settings["cueRule"] = CUE_RULE["rule"] = b["cueRule"]
                    if "relinkTested" in b:
                        S.settings["relinkTested"] = bool(b["relinkTested"])
                    if "recentDays" in b:
                        S.settings["recentDays"] = max(1, min(365, int(b["recentDays"] or 30)))
                    if "keys" in b and isinstance(b["keys"], dict):
                        S.settings["keys"] = {str(k): [str(x) for x in v][:4] for k, v in b["keys"].items() if isinstance(v, list)}
                    if "custom" in b and isinstance(b["custom"], list):
                        S.settings["custom"] = [{k: ([str(x) for x in v][:4] if k == "keys" else v if isinstance(v, (int, float)) else str(v))
                                                 for k, v in c.items()} for c in b["custom"] if isinstance(c, dict)][:100]
                    if "words" in b and isinstance(b["words"], dict):
                        w = b["words"]
                        S.settings["words"] = {"hidden": [str(x)[:60] for x in w.get("hidden", []) if str(x).strip()][:200],
                                               "hideGenres": bool(w.get("hideGenres", True)),
                                               "rows": {k: bool((w.get("rows") or {}).get(k, True)) for k in ("top", "genre", "recent")}}
                    if "recentWords" in b and isinstance(b["recentWords"], list):
                        S.settings["recentWords"] = [str(x)[:60] for x in b["recentWords"]][:12]
                    if "dupeCall" in b and isinstance(b["dupeCall"], dict) and len(json.dumps(b["dupeCall"])) < 50000:
                        S.settings["dupeCall"] = {k: v for k, v in b["dupeCall"].items() if v in ("same", "different")}   # your call on "different version"
                    if "filters" in b and isinstance(b["filters"], dict) and len(json.dumps(b["filters"])) < 20000:
                        S.settings["filters"] = b["filters"]   # column filters: stay on across views and restarts
                    if "discogsToken" in b:
                        S.settings["discogsToken"] = re.sub(r"[^A-Za-z0-9]", "", str(b["discogsToken"] or ""))[:80]
                    if "collapsed" in b:
                        S.settings["collapsed"] = [str(x) for x in b["collapsed"]][:200]
                    S._save("settings.json", S.settings)
                    self._json({"settings": S.settings})
                elif u.path == "/api/sync/apply":
                    self._json(S.sync(b.get("choices", {})))
                elif u.path == "/api/revert":
                    ids = [str(x) for x in b.get("ids", [])]
                    for tid in ids:
                        S.pending["tracks"].pop(tid, None)
                    S._save("pending.json", S.pending)
                    self._json({"tracks": [S.view(tid) for tid in ids if tid in S.tracks], "pending": S.pending_count()})
                elif u.path.startswith("/api/reveal/"):
                    tr = S.tracks.get(unquote(u.path[12:]))
                    problem = file_problem(tr["path"]) if tr else "unknown track"
                    if not problem:   # Finder / Explorer with the file selected
                        if sys.platform == "darwin":
                            subprocess.Popen(["open", "-R", tr["path"]])
                        elif os.name == "nt":
                            subprocess.Popen(["explorer", "/select,", os.path.normpath(tr["path"])])
                        else:
                            subprocess.Popen(["xdg-open", os.path.dirname(tr["path"])])
                    self._json({"ok": not problem, "problem": problem})
                elif u.path == "/api/discard":
                    S.discard()
                    self._json({"pending": 0})
                elif u.path == "/api/quit":
                    self._json({"ok": True, "pending_saved": S.pending_count()})
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
                else:
                    self._json({"error": "not found"}, 404)
        except Exception as e:
            self._json({"error": f"{e.__class__.__name__}: {e}"}, 500)

    def _audio(self, tid):
        t = self.state.tracks.get(tid)
        if t is not None and tid in self.state.pending["tracks"] and "path" in self.state.pending["tracks"][tid]:
            t = dict(t, path=self.state.pending["tracks"][tid]["path"]["value"])
        if not t:
            return self._json({"error": "unknown track"}, 404)
        problem = file_problem(t["path"])
        if problem:
            return self._json({"error": problem}, 403 if "blocked" in problem else 404)
        size = os.path.getsize(t["path"])
        start, end = 0, size - 1
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if m:
            if m.group(1):
                start = int(m.group(1))
                if m.group(2):
                    end = min(int(m.group(2)), size - 1)
            elif m.group(2):
                start = max(0, size - int(m.group(2)))
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        ext = os.path.splitext(t["path"])[1].lower()
        self.send_header("Content-Type", {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".wav": "audio/wav",
                                          ".aiff": "audio/aiff", ".aif": "audio/aiff", ".flac": "audio/flac"}.get(ext, "application/octet-stream"))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with open(t["path"], "rb") as fh:
            fh.seek(start)
            left = end - start + 1
            try:
                while left > 0:
                    chunk = fh.read(min(65536, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass


def main():
    if "--version" in sys.argv:   # also proves a packaged build starts (CI smoke test)
        print(VERSION, "pyrekordbox ok", "grab ok" if G else "")
        return
    url = f"http://localhost:{PORT}"
    import socket
    with socket.socket() as so:   # already running? then just show it (double-clicking the app again)
        so.settimeout(0.5)
        if so.connect_ex(("127.0.0.1", PORT)) == 0:
            print("re:crate is already running.")
            if "--no-browser" not in sys.argv:
                open_window(url)
            return
    print(f"re:crate {VERSION}. Reading your rekordbox library...")
    Handler.state = State()
    CUE_RULE["rule"] = Handler.state.settings.get("cueRule", "smart-best")
    print(f"{len(Handler.state.tracks):,} tracks, {len(Handler.state.playlists)} playlists, "
          f"{Handler.state.pending_count()} pending edits.")
    try:
        Handler.state.grab.write_config()   # so the Nicotine+ plugin has current rules
    except OSError:
        pass
    start_windows_hotkey(Handler.state)
    url = f"http://localhost:{PORT}"
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:   # already running: just show it
        print("re:crate is already running.")
        if "--no-browser" not in sys.argv:
            open_window(url)
        return
    print(f"Open {url}   (Ctrl+C to stop)")
    if "--no-browser" not in sys.argv:
        threading.Timer(0.8, lambda: open_window(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped. Pending edits are saved and will be there next time.")


if __name__ == "__main__":
    main()
