"""Grab: Spotify → wanted list → Nicotine+ plugin, plus "do I already have it?" and the Spotify playlist check.

Grew out of ~/Music/Scripts/dj_grab (grab.sh, have.py, check.py) and spotify_gap.py, with the same fuzzy matching.
The wanted list and logs are plain text files in the grab folder, shared with the DJ Grab Nicotine+ plugin:
  wanted.txt    time<TAB>artist<TAB>title<TAB>seconds   one line per grab (a requeue is a new line)
  .searched     lines the plugin has searched
  grab_log.txt  what the plugin downloaded / picked / couldn't find
  config.json   folders and auto-download rules, written by re:crate, read by the plugin
Read-only on your music: never moves, renames or edits audio files.
"""
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

try:
    from rapidfuzz import fuzz

    def ratio(a, b): return fuzz.ratio(a, b)
    def tset(a, b): return fuzz.token_set_ratio(a, b)
    def tsort(a, b): return fuzz.token_sort_ratio(a, b)
except ImportError:   # works without rapidfuzz, just slower
    from difflib import SequenceMatcher

    def ratio(a, b): return SequenceMatcher(None, a, b).ratio() * 100

    def tset(a, b):
        A, B = set(a.split()), set(b.split())
        if not A or not B:
            return 0
        common = " ".join(sorted(A & B))
        return max(ratio(common, " ".join(sorted(A))), ratio(common, " ".join(sorted(B))), ratio(" ".join(sorted(A)), " ".join(sorted(B))))

    def tsort(a, b): return ratio(" ".join(sorted(a.split())), " ".join(sorted(b.split())))

AUDIO = {".mp3", ".flac", ".wav", ".aiff", ".aif", ".m4a", ".ogg", ".opus", ".alac"}
MATCH, MAYBE = 88, 72
VERSION_WORDS = {"remix", "rmx", "edit", "dub", "rework", "vip", "bootleg", "flip", "version", "instrumental", "live", "acoustic", "reprise"}
JUNK = re.compile(r"\b(original mix|extended mix|original|remaster(ed)?( \d{4})?|\d{4} remaster(ed)?|radio edit|album version|explicit|clean)\b")
SPECIAL = str.maketrans({"ø": "o", "Ø": "o", "æ": "ae", "Æ": "ae", "ß": "ss", "đ": "d", "ł": "l", "Ł": "l"})
STOP = {"the", "and", "a", "of", "in", "on", "to", "mix", "feat", "remix", "edit", "original"}


# ---------------------------------------------------------------- matching (same rules as spotify_gap.py)
def norm(s):
    s = str(s or "").translate(SPECIAL)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ")
    s = re.sub(r"\b(feat|ft|featuring)\b\.?.*?(?=[\)\]\-]|$)", " ", s)   # drop feat. bits
    s = JUNK.sub(" ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def split_artists(s):
    return [a.strip() for a in re.split(r"[;,]|\s&\s|\bx\b|\bvs\.?\b", str(s or "")) if a.strip()]


def read_tags(path):
    artist = title = ""
    try:
        from mutagen import File as MutagenFile
        t = MutagenFile(path, easy=True)
        if t:
            artist = (t.get("artist") or [""])[0]
            title = (t.get("title") or [""])[0]
    except Exception:
        pass
    if not title:
        name = re.sub(r"^\d{1,3}[\s.\-_]+", "", Path(path).stem)   # strip track numbers
        if " - " in name:
            a, title = name.split(" - ", 1)
            artist = artist or a
        else:
            title = name
    return artist, title


def entry(artist, title, path="", tid=None):
    return {"artist": artist, "title": title, "path": path, "id": tid,
            "_a": norm(artist), "_t": norm(title), "_k": norm(f"{artist} {title}")}


class Index:
    """The library with a word index, so a big Spotify list doesn't compare every song with every file."""

    def __init__(self, lib):
        self.lib, self.by_word = lib, {}
        for i, L in enumerate(lib):
            for w in set(L["_k"].split()):
                if len(w) >= 3 and w not in STOP:
                    self.by_word.setdefault(w, []).append(i)

    def candidates(self, t):
        words = [w for w in set(norm(f"{t['artist']} {t['title']}").split()) if len(w) >= 3 and w not in STOP]
        if not words:
            return self.lib
        hits = set()
        for w in words:
            hits.update(self.by_word.get(w, ()))
        return [self.lib[i] for i in hits]

    def best(self, t):
        return best_match(t, self.candidates(t))


def best_match(t, lib):
    artists = [norm(a) for a in split_artists(t["artist"])] or [""]
    title = norm(t["title"])
    key = norm(f"{t['artist']} {t['title']}")
    best, best_s = None, 0
    for L in lib:
        if tset(key, L["_k"]) < 55:          # cheap prefilter
            continue
        art_ok = any(a and (a in L["_a"] or a in L["_k"]) for a in artists)
        ts = max(ratio(title, L["_t"]), tsort(title, L["_t"])) if title and L["_t"] else tsort(key, L["_k"])
        if title and L["_t"]:
            A, B = set(title.split()), set(L["_t"].split())
            extra = A ^ B
            if extra & VERSION_WORDS:                  # original vs remix/edit = different track
                ts = min(ts, MATCH - 1) if A & B else ts
            elif art_ok and (A <= B or B <= A):        # "facilita" vs "facilita dirty"
                ts = max(ts, 92)
            if re.findall(r"\d+", title) != re.findall(r"\d+", L["_t"]):
                ts -= 15                               # pt 1 vs pt 2
        if art_ok:
            s = ts
        elif not L["_a"]:                              # untagged file: compare whole strings
            s = max(tsort(key, L["_k"]), ts) - 5
        else:                                          # different artist: only an identical title counts as "maybe"
            s = 80 if title == L["_t"] else min(ts, MAYBE - 1)
        if s > best_s:
            best, best_s = L, s
            if s == 100:
                break
    return best, round(best_s)


# ---------------------------------------------------------------- where things are
def nicotine_dir():
    """Nicotine+'s own data folder (downloads, incomplete, plugins live in it by default)."""
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "nicotine"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "nicotine"


LEGACY = Path.home() / "Music" / "Scripts" / "dj_grab"   # the original scripts' folder: kept, so the history carries on


def defaults(data_dir):
    """Settings a new install starts with. Adrien's existing setup is picked up when it's there."""
    legacy = (LEGACY / "wanted.txt").exists()
    d = {
        "dir": str(LEGACY if legacy else Path(data_dir) / "grab"),
        "downloads": str(Path.home() / "Music" / "downloads") if legacy else str(nicotine_dir() / "downloads"),
        "folders": [],                  # more folders that count as "already have it" (besides rekordbox's collection)
        "incomplete": str(nicotine_dir() / "incomplete"),
        "hotkey": "Ctrl+Opt+S",
        "useCollection": True,          # rekordbox's collection counts as "have"
        # read by the Nicotine+ plugin
        "search_gap": 8, "auto_download": False, "wait_seconds": 30, "formats": "flac,aiff,mp3,wav",
        "min_mp3_bitrate": 320, "min_size_mb": 3, "free_slot_only": False, "close_tab_when_done": True, "switch_to_new_tab": True,
    }
    if legacy:   # the folders the original check.py looked in
        d["folders"] = ["/Volumes/apn_shield/Music/nicotine_cleaned"]
    return d


PLUGIN_KEYS = ("search_gap", "auto_download", "wait_seconds", "formats", "min_mp3_bitrate", "min_size_mb",
               "free_slot_only", "close_tab_when_done", "switch_to_new_tab")


def clean_settings(b, base):
    """Only known keys, of the right type."""
    out = dict(base)
    for k, v in (b or {}).items():
        if k not in base:
            continue
        d = base[k]
        if isinstance(d, bool):
            out[k] = bool(v)
        elif isinstance(d, int):
            try:
                out[k] = max(0, min(100000, int(v)))
            except (TypeError, ValueError):
                pass
        elif isinstance(d, list):
            out[k] = [os.path.expanduser(str(x).strip()) for x in (v or []) if str(x).strip()][:20]
        else:
            out[k] = os.path.expanduser(str(v).strip())[:500] if k in ("dir", "downloads", "incomplete") else str(v).strip()[:200]
    return out


# ---------------------------------------------------------------- what's playing on Spotify
def now_playing():
    """(artist, title, seconds) from the Spotify desktop app, or None if nothing's playing."""
    if sys.platform == "darwin":
        script = '''if application "Spotify" is not running then return ""
tell application "Spotify"
    if player state is stopped then return ""
    set t to current track
    return (artist of t) & tab & (name of t) & tab & ((duration of t) div 1000)
end tell'''
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=10)
        parts = r.stdout.strip().split("\t")
        if r.returncode != 0:
            raise RuntimeError(r.stderr.strip() or "couldn't ask Spotify")
        if len(parts) >= 2 and parts[1]:
            return parts[0], parts[1], int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
        return None
    if os.name == "nt":
        title = _spotify_window_title()
        # playing: "Artist - Song"; paused or idle: "Spotify", "Spotify Premium", "Spotify Free"
        if title and " - " in title and not title.startswith("Spotify"):
            a, t = title.split(" - ", 1)
            return a.strip(), t.strip(), 0
        return None
    raise RuntimeError("Reading Spotify works on Mac and Windows")


def _spotify_window_title():
    import ctypes
    from ctypes import wintypes
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        n = user32.GetWindowTextLengthW(hwnd)
        if not n or not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = kernel32.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            buf, size = ctypes.create_unicode_buffer(520), wintypes.DWORD(520)
            ok = kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
            kernel32.CloseHandle(h)
            if ok and buf.value.lower().endswith("spotify.exe"):
                t = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, t, n + 1)
                found.append(t.value)
        return True
    user32.EnumWindows(each, 0)
    return next((t for t in found if " - " in t), found[0] if found else "")


def pick_folder(start="", prompt="Choose a folder"):
    """Show the computer's own folder picker (this server runs on the user's machine). Returns a path, or None if cancelled."""
    start = os.path.expanduser(start or "")
    if not os.path.isdir(start):
        start = str(Path.home())
    try:
        if sys.platform == "darwin":
            q = lambda t: '"' + t.replace("\\", "\\\\").replace('"', '\\"') + '"'
            script = (f"activate\nset f to choose folder with prompt {q(prompt)} default location (POSIX file {q(start)})\n"
                      "return POSIX path of f")
            r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=600)
            p = r.stdout.strip()
        elif os.name == "nt":
            ps = ("Add-Type -AssemblyName System.Windows.Forms; $d = New-Object System.Windows.Forms.FolderBrowserDialog; "
                  f"$d.Description = '{prompt.replace(chr(39), chr(39) * 2)}'; $d.SelectedPath = '{start.replace(chr(39), chr(39) * 2)}'; "
                  "$d.ShowNewFolderButton = $true; $o = New-Object System.Windows.Forms.Form -Property @{TopMost = $true}; "
                  "if ($d.ShowDialog($o) -eq 'OK') { [Console]::Out.Write($d.SelectedPath) }")
            r = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", ps], capture_output=True, text=True,
                               timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            p = r.stdout.strip()
        else:
            r = subprocess.run(["zenity", "--file-selection", "--directory", "--title", prompt, "--filename", start + "/"],
                               capture_output=True, text=True, timeout=600)
            p = r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    if not p:
        return None
    if len(p) > 1:
        p = p.rstrip("/\\") or p
    home = str(Path.home())
    if p == home or p.startswith(home + os.sep):
        p = "~" + p[len(home):]   # same style as the defaults
    return p


def notify(title, text):
    """A system notification (best effort)."""
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["osascript", "-e", "on run argv", "-e", "display notification (item 1 of argv) with title (item 2 of argv)",
                              "-e", "end run", text, title], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif os.name == "nt":
            ps = ("Add-Type -AssemblyName System.Windows.Forms; $n = New-Object System.Windows.Forms.NotifyIcon; "
                  "$n.Icon = [System.Drawing.SystemIcons]::Information; $n.Visible = $true; "
                  "$n.ShowBalloonTip(4000, $args[0], $args[1], 'Info'); Start-Sleep -Seconds 5; $n.Dispose()")
            subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps, title, text],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    except Exception:
        pass


# ---------------------------------------------------------------- the grab folder
class Grab:
    def __init__(self, cfg_fn, data_dir, collection_fn):
        self.cfg_fn, self.data = cfg_fn, Path(data_dir)       # cfg_fn(): the current grab settings
        self.collection_fn = collection_fn                    # () -> [(id, artist, title, path)] from rekordbox
        self.cache_file = self.data / "grab_libcache.json"
        self._lib, self._lib_at, self._missing_dirs = None, 0, []
        self.last = None                                      # the last grab, for the page to show

    @property
    def dir(self):
        d = Path(self.cfg_fn()["dir"])
        d.mkdir(parents=True, exist_ok=True)
        return d

    def write_config(self):
        """What the Nicotine+ plugin reads."""
        c = self.cfg_fn()
        out = {k: c[k] for k in PLUGIN_KEYS}
        out["updated"] = time.time()
        (self.dir / "config.json").write_text(json.dumps(out, indent=1), encoding="utf-8")

    # ---- the library to check against: rekordbox's collection + folders
    def folders(self):
        c = self.cfg_fn()
        return [f for f in dict.fromkeys([c["downloads"], *c["folders"]]) if f]

    def library(self, fresh=False):
        if self._lib is not None and not fresh and time.time() - self._lib_at < 20:
            return self._lib
        try:
            cache = json.loads(self.cache_file.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
        lib, new_cache, missing = [], {}, []
        if self.cfg_fn().get("useCollection", True):
            for tid, a, t, p in self.collection_fn():
                lib.append(entry(a, t, p, tid))
        for d in self.folders():
            root = Path(os.path.expanduser(d))
            if not root.exists():
                missing.append(d)
                continue
            for dp, dn, files in os.walk(root):
                dn[:] = [x for x in dn if not x.startswith(".") and x != "__pycache__"]
                for f in files:
                    if f.startswith("._") or Path(f).suffix.lower() not in AUDIO:
                        continue
                    p = os.path.join(dp, f)
                    try:
                        mt = os.path.getmtime(p)
                    except OSError:
                        continue
                    hit = cache.get(p)
                    a, t = (hit[1], hit[2]) if hit and hit[0] == mt else read_tags(p)
                    new_cache[p] = [mt, a, t]
                    lib.append(entry(a, t, p))
        if missing:   # keep what we knew about a drive that's unplugged
            for p, v in cache.items():
                if p not in new_cache and any(p.startswith(os.path.expanduser(m)) for m in missing):
                    new_cache[p] = v
                    lib.append(entry(v[1], v[2], p))
        try:
            self.cache_file.write_text(json.dumps(new_cache), encoding="utf-8")
        except OSError:
            pass
        self._lib, self._lib_at, self._missing_dirs = Index(lib), time.time(), missing
        return self._lib

    def have(self, artist, title):
        m, s = self.library().best({"artist": artist, "title": title})
        return ("have" if s >= MATCH else "maybe" if s >= MAYBE else "no"), m, s

    # ---- wanted.txt
    def lines(self):
        f = self.dir / "wanted.txt"
        out = []
        if f.exists():
            for line in f.read_text(encoding="utf-8").splitlines():
                p = line.split("\t")
                if len(p) >= 3 and p[2].strip():
                    out.append({"when": p[0], "artist": p[1].strip(), "title": p[2].strip(),
                                "secs": int(p[3]) if len(p) > 3 and p[3].strip().isdigit() else 0, "raw": "\t".join(p[:3])})
        return out

    def add(self, artist, title, secs=0, force=False):
        """Put a song on the list. Skips one that's already on it, unless force (a requeue)."""
        artist, title = " ".join(str(artist).split()), " ".join(str(title).split())
        if not title:
            return False
        if not force and any(l["artist"] == artist and l["title"] == title for l in self.lines()):
            return False
        with open(self.dir / "wanted.txt", "a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{artist}\t{title}\t{int(secs or 0)}\n")
        return True

    def remove(self, keys):
        """Take songs off the list (every line for that artist + title)."""
        keys = set(keys)
        f = self.dir / "wanted.txt"
        if not f.exists():
            return 0
        kept, n = [], 0
        for line in f.read_text(encoding="utf-8").splitlines():
            p = line.split("\t")
            if len(p) >= 3 and f"{p[1].strip()}\t{p[2].strip()}" in keys:
                n += 1
                continue
            kept.append(line)
        f.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
        return n

    def grab_now(self):
        """The hotkey: what's playing on Spotify → have it? → onto the list. Returns what happened."""
        np_ = now_playing()
        if not np_:
            r = {"ok": False, "status": "nothing", "text": "Nothing playing on Spotify"}
            notify("DJ Grab", r["text"])
            self.last = dict(r, at=time.time())
            return r
        artist, title, secs = np_
        status, m, _s = self.have(artist, title)
        name = Path(m["path"]).name if m and m.get("path") else ""
        off = " (some folders aren't connected)" if self._missing_dirs else ""
        if status == "have":
            r = {"ok": True, "status": "have", "artist": artist, "title": title, "file": name, "text": f"Already in your library ✓  {name}{off}"}
            notify("Already in your library ✓", name + off)
        elif not self.add(artist, title, secs):
            r = {"ok": True, "status": "dupe", "artist": artist, "title": title, "text": f"Already grabbed: {artist} - {title}"}
            notify("DJ Grab", r["text"])
        else:
            r = {"ok": True, "status": "added", "artist": artist, "title": title,
                 "text": (f"Added, but you might have it: {name}" if status == "maybe" else f"{artist} - {title}") + off}
            notify("DJ Grab ✓", r["text"])
        self.last = dict(r, at=time.time())
        return r

    # ---- status of every song on the list (check.py, live)
    def log(self):
        f = self.dir / "grab_log.txt"
        out = []
        if f.exists():
            for line in f.read_text(encoding="utf-8").splitlines()[-2000:]:
                m = re.match(r"(\S+ \S+)\s+(DONE|QUEUED|NO MATCH)\s+(.*)", line)
                if m:
                    out.append((m.group(1), m.group(2), m.group(3)))
        return out

    def status(self):
        items, order = {}, []
        for l in self.lines():                       # one row per artist + title; the latest grab wins
            k = f"{l['artist']}\t{l['title']}"
            if k not in items:
                order.append(k)
            items[k] = dict(items.get(k, {}), **{k2: l[k2] for k2 in ("artist", "title", "secs")}, last=l["when"], raw=l["raw"],
                            first=items.get(k, {}).get("first", l["when"]), grabs=items.get(k, {}).get("grabs", 0) + 1)
        try:
            searched = set((self.dir / ".searched").read_text(encoding="utf-8").splitlines())
        except OSError:
            searched = set()
        logs = self.log()
        inc = Path(os.path.expanduser(self.cfg_fn()["incomplete"]))
        partial = [norm(f.name) for f in inc.glob("INCOMPLETE*")] if inc.exists() else []
        lib = self.library()
        out = []
        for k in reversed(order):
            it = items[k]
            label = f"{it['artist']} - {it['title']}"
            mine = [(w, kind, rest) for w, kind, rest in logs if rest.startswith(label)]
            last_log = mine[-1] if mine else None
            m, s = lib.best({"artist": it["artist"], "title": it["title"]})
            t_norm = norm(it["title"])
            if s >= MATCH:
                st = "have"
            elif s >= MAYBE:
                st = "maybe"
            elif t_norm and any(t_norm in p for p in partial):
                st = "downloading"
            elif last_log and last_log[1] == "QUEUED":
                st = "downloading"
            elif it["raw"] not in searched:
                st = "waiting"
            elif last_log and last_log[1] == "NO MATCH":
                st = "nomatch"
            else:
                st = "searched"
            out.append({"key": k, "artist": it["artist"], "title": it["title"], "when": it["last"], "first": it["first"], "grabs": it["grabs"],
                        "status": st, "file": (m or {}).get("path", "") if s >= MAYBE else "", "inCollection": bool((m or {}).get("id")) if s >= MAYBE else False,
                        "log": f"{last_log[1]} {last_log[0]}" if last_log else ""})
        return {"items": out, "offline": self._missing_dirs}

    # ---- Spotify check
    def check(self, tracks):
        lib = self.library(fresh=True)
        rows = []
        for t in tracks:
            m, s = lib.best(t)
            rows.append(dict(t, score=s, status="have" if s >= MATCH else "maybe" if s >= MAYBE else "missing",
                             match=f"{m['artist']} - {m['title']}" if m else "", path=(m or {}).get("path", ""), id=(m or {}).get("id")))
        return {"rows": rows, "offline": self._missing_dirs}


# ---------------------------------------------------------------- Spotify exports (Exportify CSV, or Spotify's own YourLibrary.json)
def _pick(row, *names):
    low = {k.lower().strip(): v for k, v in row.items() if k}
    return next((low[n] for n in names if n in low and low[n]), "")


def load_spotify(text, filename=""):
    tracks = []
    text = text.lstrip("\ufeff")
    if filename.lower().endswith(".json") or text.lstrip().startswith(("{", "[")):
        data = json.loads(text)
        for t in data.get("tracks", []) if isinstance(data, dict) else data:
            if isinstance(t, dict):
                tracks.append({"artist": t.get("artist", ""), "title": t.get("track", "") or t.get("name", ""), "album": t.get("album", ""), "added": ""})
    else:
        for r in csv.DictReader(io.StringIO(text)):
            title = _pick(r, "track name", "name", "title")
            if title:
                tracks.append({"artist": _pick(r, "artist name(s)", "artist names", "artist name", "artists", "artist"), "title": title,
                               "album": _pick(r, "album name", "album"), "added": _pick(r, "added at", "date added")})
    seen, out = set(), []
    for t in tracks:
        k = (norm(t["artist"]), norm(t["title"]))
        if k not in seen and t["title"]:
            seen.add(k)
            out.append(t)
    return out


# ---------------------------------------------------------------- the Nicotine+ plugin
PLUGIN_SRC = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "nicotine_plugin"


def plugin_dir():
    return nicotine_dir() / "plugins" / "dj_grab"


def plugin_status():
    d = plugin_dir()
    info = d / "PLUGININFO"
    ver = ""
    if info.exists():
        m = re.search(r'Version\s*=\s*"([^"]*)"', info.read_text(encoding="utf-8", errors="replace"))
        ver = m.group(1) if m else "?"
    mine = (PLUGIN_SRC / "PLUGININFO").read_text(encoding="utf-8") if (PLUGIN_SRC / "PLUGININFO").exists() else ""
    m = re.search(r'Version\s*=\s*"([^"]*)"', mine)
    return {"installed": info.exists(), "version": ver, "latest": m.group(1) if m else "", "path": str(d),
            "nicotine": nicotine_dir().exists(), "uptodate": bool(ver) and m is not None and ver == m.group(1)}


def install_plugin(grab_dir, backup_to):
    """Copy the plugin into Nicotine+'s plugins folder, pointed at this grab folder. The old copy is backed up."""
    d = plugin_dir()
    if d.exists():
        bk = Path(backup_to) / time.strftime("nicotine-plugin-%Y%m%d-%H%M%S")
        bk.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(d, bk, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.rmtree(d)
    d.mkdir(parents=True)
    shutil.copy2(PLUGIN_SRC / "PLUGININFO", d / "PLUGININFO")
    src = (PLUGIN_SRC / "__init__.py").read_text(encoding="utf-8")
    (d / "__init__.py").write_text(src.replace('"__GRAB_DIR__"', json.dumps(str(grab_dir))), encoding="utf-8")
    return plugin_status()
