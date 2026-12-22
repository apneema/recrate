# DJ Grab - Nicotine+ 3.3 plugin, installed and kept up to date by DJ Library.
# Reads wanted.txt in DJ Library's grab folder (lines: time<TAB>artist<TAB>title<TAB>seconds),
# runs one global search per new line, and optionally auto-downloads the best match.
# Its rules (auto-download, formats, bitrate…) are set in DJ Library → Settings → Grab, which writes config.json here.

import json
import os
import re
import time
import unicodedata

from pynicotine.events import events
from pynicotine.pluginsystem import BasePlugin
from pynicotine.slskmessages import UserStatus

DIR = os.path.expanduser("__GRAB_DIR__")   # filled in by DJ Library when it installs the plugin
CONFIG = os.path.join(DIR, "config.json")
WANTED = os.path.join(DIR, "wanted.txt")
SEARCHED = os.path.join(DIR, ".searched")       # keys of lines already searched
LOG = os.path.join(DIR, "grab_log.txt")         # what auto-download picked (or didn't)

VERSION_WORDS = {"remix", "rmx", "edit", "dub", "rework", "vip", "bootleg", "flip",
                 "instrumental", "live", "acoustic", "reprise"}
JUNK = re.compile(r"\b(original mix|extended mix|remaster(ed)?( \d{4})?|\d{4} remaster(ed)?|"
                  r"radio edit|album version|explicit|clean)\b")
SPECIAL = str.maketrans({"ø": "o", "Ø": "o", "æ": "ae", "Æ": "ae", "ß": "ss", "đ": "d", "ł": "l", "Ł": "l"})
AUDIO = {"flac", "aiff", "aif", "wav", "mp3", "m4a", "ogg", "opus", "alac"}


def norm(text, drop_junk=True):
    text = str(text or "").translate(SPECIAL)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    text = text.replace("&", " and ")
    text = re.sub(r"\b(feat|ft|featuring)\b\.?.*?(?=[\)\]\-]|$)", " ", text)
    if drop_junk:
        text = JUNK.sub(" ", text)
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def split_artists(text):
    return [a.strip() for a in re.split(r"[;,]|\s&\s|\bx\b|\bvs\.?\b", str(text or "")) if a.strip()]


class Plugin(BasePlugin):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.settings = {
            "search_gap": 8,
            "auto_download": False,
            "wait_seconds": 30,
            "formats": "flac,aiff,mp3,wav",
            "min_mp3_bitrate": 320,
            "min_size_mb": 3,
            "free_slot_only": False,
            "close_tab_when_done": True,
            "switch_to_new_tab": True,
        }
        self.defaults = dict(self.settings)
        self.config_mtime = None
        self.metasettings = {}   # set in DJ Library → Settings → Grab
        _unused = {
            "search_gap": {
                "description": "Seconds between searches (the server ignores searches sent too fast)",
                "type": "int", "minimum": 3
            },
            "auto_download": {
                "description": "Auto-download the best matching result (off = search only, you pick)",
                "type": "bool"
            },
            "wait_seconds": {
                "description": "Auto-download: seconds to collect results before picking",
                "type": "int", "minimum": 10
            },
            "formats": {
                "description": "Auto-download: allowed formats, best first (comma separated)",
                "type": "string"
            },
            "min_mp3_bitrate": {
                "description": "Auto-download: minimum MP3 bitrate (kbps)",
                "type": "int", "minimum": 128
            },
            "min_size_mb": {
                "description": "Auto-download: skip files smaller than this (MB)",
                "type": "int", "minimum": 0
            },
            "free_slot_only": {
                "description": "Auto-download: only pick users with a free upload slot",
                "type": "bool"
            },
            "close_tab_when_done": {
                "description": "Close a song's search tab once its download finishes (tabs left open = retry)",
                "type": "bool"
            },
            "switch_to_new_tab": {
                "description": "Jump to each new search tab when it opens (also switches Nicotine+ to the Search page)",
                "type": "bool"
            },
        }

        self.timer_id = None
        self.searched = set()
        self.queue = []            # wanted items waiting to be searched
        self.pending = {}          # token -> {"item":..., "best":..., "deadline":...}
        self.open_tabs = {}        # token -> item, for every search this plugin opened
        self.auto_picks = {}       # (username, virtual_path) -> token, for auto-downloads
        self.last_search = 0

    # ---------- lifecycle ----------

    def _read_config(self):
        """DJ Library's settings for this plugin; re-read whenever the file changes."""
        try:
            mtime = os.path.getmtime(CONFIG)
        except OSError:
            return
        if mtime == self.config_mtime:
            return
        self.config_mtime = mtime
        try:
            with open(CONFIG, encoding="utf-8") as fh:
                conf = json.load(fh)
        except (OSError, ValueError):
            return
        for k, v in conf.items():
            if k in self.defaults and type(v) is type(self.defaults[k]):
                self.settings[k] = v

    def loaded_notification(self):
        os.makedirs(DIR, exist_ok=True)
        self._read_config()
        if os.path.exists(SEARCHED):
            with open(SEARCHED, encoding="utf-8") as fh:
                self.searched = {line.rstrip("\n") for line in fh if line.strip()}

        events.connect("file-search-response", self._on_response)
        self.timer_id = events.schedule(delay=2, callback=self._tick, repeat=True)
        self.log("watching %s", WANTED)

    def disable(self):
        if self.timer_id is not None:
            events.cancel_scheduled(self.timer_id)
            self.timer_id = None
        try:
            events.disconnect("file-search-response", self._on_response)
        except ValueError:
            pass

    # ---------- wanted.txt ----------

    def _read_wanted(self):
        if not os.path.exists(WANTED):
            return []
        items = []
        with open(WANTED, encoding="utf-8") as fh:
            for line in fh:
                parts = line.rstrip("\n").split("\t")
                if len(parts) < 3 or not parts[2].strip():
                    continue
                key = "\t".join(parts[:3])
                secs = int(parts[3]) if len(parts) > 3 and parts[3].strip().isdigit() else 0
                items.append({"key": key, "artist": parts[1], "title": parts[2], "secs": secs})
        return items

    def _mark_searched(self, item):
        self.searched.add(item["key"])
        with open(SEARCHED, "a", encoding="utf-8") as fh:
            fh.write(item["key"] + "\n")

    @staticmethod
    def search_term(item):
        # "&" is dropped, not turned into "and" (files rarely spell it out)
        artist = split_artists(item["artist"])
        artist = norm(artist[0].replace("&", " ")) if artist else ""
        title = item["title"].replace("&", " ")
        title = re.sub(r"\s+-\s+", " ", title)   # "Song - Maurer Remix" -> "Song Maurer Remix"
        return f"{artist} {norm(title)}".strip()

    # ---------- main loop (runs every 2s on the main thread) ----------

    def _tick(self):
        now = time.monotonic()
        self._read_config()

        # finish auto-download decisions whose wait is over
        for token in [t for t, p in self.pending.items() if now >= p["deadline"]]:
            self._finish(token)

        if self.core.users.login_status == UserStatus.OFFLINE:
            return

        queued_keys = {i["key"] for i in self.queue}
        for item in self._read_wanted():
            if item["key"] not in self.searched and item["key"] not in queued_keys:
                self.queue.append(item)

        if self.queue and now - self.last_search >= self.settings["search_gap"]:
            item = self.queue.pop(0)
            term = self.search_term(item)
            self.core.search.do_search(term, "global", switch_page=self.settings["switch_to_new_tab"])
            self.open_tabs[self.core.search.token] = item
            self.last_search = now
            self._mark_searched(item)
            self.log("searched: %s", term)

            if self.settings["auto_download"]:
                self.pending[self.core.search.token] = {
                    "item": item, "best": None, "count": 0,
                    "deadline": now + self.settings["wait_seconds"],
                }

    # ---------- auto-download ----------

    def _on_response(self, msg):
        pending = self.pending.get(msg.token)
        if pending is None or not msg.list:
            return

        for _code, virtual_path, size, _ext, attrs in msg.list:
            score = self._score(pending["item"], virtual_path, size, attrs or {}, msg)
            if score is None:
                continue
            pending["count"] += 1
            if pending["best"] is None or score > pending["best"][0]:
                pending["best"] = (score, msg.username, virtual_path, size, attrs)

    def _score(self, item, virtual_path, size, attrs, msg):
        filename = virtual_path.rsplit("\\", 1)[-1]
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        formats = [f.strip().lower() for f in self.settings["formats"].split(",") if f.strip()]
        if ext == "aif":
            ext = "aiff"
        if ext not in AUDIO or ext not in formats:
            return None
        if size < self.settings["min_size_mb"] * 1024 * 1024:
            return None
        bitrate = attrs.get(0) or attrs.get("0")
        if ext == "mp3" and (not bitrate or bitrate < self.settings["min_mp3_bitrate"]):
            return None
        if self.settings["free_slot_only"] and not msg.freeulslots:
            return None

        if not self._matches(item, virtual_path):
            return None
        title_words = set(norm(item["title"]).split()) - {"and"}

        # a remix/edit in the file name that the Spotify title doesn't have = wrong version
        file_words = set(norm(filename.rsplit(".", 1)[0].replace("_", " "), drop_junk=False).split())
        if (file_words & VERSION_WORDS) - title_words:
            return None

        score = (len(formats) - formats.index(ext)) * 100
        if msg.freeulslots:
            score += 40
        score -= min(msg.inqueue or 0, 40)
        score += min((msg.ulspeed or 0) / 100000, 20)       # ~MB/s, capped
        duration = attrs.get(1) or attrs.get("1")
        if duration and item["secs"]:
            diff = abs(duration - item["secs"])
            score += 30 if diff <= 5 else (10 if diff <= 20 else 0)
        return score

    @staticmethod
    def _matches(item, path_text, need_artist=True):
        """File path (with its folders) contains all title words (and an artist)."""
        path = norm(path_text.replace("\\", " ").replace("/", " ").replace("_", " "), drop_junk=False)
        title_words = set(norm(item["title"]).split()) - {"and"}   # "&" may or may not be in the file name
        if not title_words or not title_words <= set(path.split()):
            return False
        artists = [norm(a) for a in split_artists(item["artist"])]
        return not need_artist or not artists or any(a and a in path for a in artists)

    # ---------- close the tab when a download finishes ----------

    def download_finished_notification(self, user, virtual_path, real_path):
        # which wanted song is this? auto-picks are known exactly, hand picks are matched by name
        token = self.auto_picks.pop((user, virtual_path), None)
        item = self.open_tabs.get(token) if token is not None else None
        if item is None:
            text = virtual_path + " " + real_path
            wanted = list(reversed(self._read_wanted()))
            item = next((i for i in wanted if self._matches(i, text)), None)
            if item is None:
                # many files don't name the artist: accept a title-only match,
                # but only for songs that still have a search tab open
                open_terms = {t for s in self.core.search.searches.values() for t in (s.term, s.term_sanitized)}
                item = next((i for i in wanted if self.search_term(i) in open_terms
                             and self._matches(i, text, need_artist=False)), None)
        if item is None:
            return
        self._write_log(f"DONE      {item['artist']} - {item['title']}  ->  {real_path}")
        if not self.settings["close_tab_when_done"]:
            return

        # close every open search tab for that song, including tabs opened before a plugin reload
        term = self.search_term(item)
        tokens = {t for t, i in self.open_tabs.items() if i["key"] == item["key"]}
        tokens |= {t for t, search in self.core.search.searches.items()
                   if term in (search.term, search.term_sanitized)}
        for t in tokens:
            self.open_tabs.pop(t, None)
            self.core.search.remove_search(t)

    def _finish(self, token):
        pending = self.pending.pop(token)
        item = pending["item"]
        label = f"{item['artist']} - {item['title']}"
        best = pending["best"]

        if best is None:
            self._write_log(f"NO MATCH  {label}  (pick manually from the search tab)")
            self.log("no auto match for %s", label)
            return

        _score, username, virtual_path, size, attrs = best
        self.auto_picks[(username, virtual_path)] = token
        self.core.downloads.enqueue_download(username, virtual_path, size=size, file_attributes=attrs)
        self._write_log(f"QUEUED    {label}  <-  {username}: {virtual_path}")
        self.log("auto-downloading %s from %s", (label, username))

    @staticmethod
    def _write_log(text):
        with open(LOG, "a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {text}\n")
