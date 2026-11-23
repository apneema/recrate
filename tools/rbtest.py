#!/usr/bin/env python3
"""rbtest: prove we can write color, stars, comment and a playlist into rekordbox v6.

  python3.13 tools/rbtest.py check  "Pylon"    read-only: shows the track's current values in rekordbox
  python3.13 tools/rbtest.py write  "Pylon"    backs up, then sets Purple / 3 stars / comment / playlist _rbtest
  python3.13 tools/rbtest.py undo              puts the track back exactly as it was, deletes _rbtest

rekordbox must be closed for write and undo (pyrekordbox refuses otherwise).
Backups go to ~/Music/rb_backups/<time>/ : master.db + masterPlaylists6.xml + before.json
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

try:  # pyrekordbox 0.5+
    from pyrekordbox.masterdb import MasterDatabase as DB
except ImportError:  # older pyrekordbox
    from pyrekordbox import Rekordbox6Database as DB
import pyrekordbox

BACKUPS = Path(os.environ.get("RBTEST_BACKUPS", Path.home() / "Music" / "rb_backups"))
PLAYLIST = "_rbtest"
TEST = {"color": "Purple", "stars": 3, "comment": "Trippy | rbtest"}


def open_db():
    # RBTEST_FAKE_DB is only for testing this script against a fake, unencrypted database
    fake = os.environ.get("RBTEST_FAKE_DB")
    return DB(path=fake, unlock=False) if fake else DB()


def rb_running():
    try:
        from pyrekordbox.utils import get_rekordbox_pid
        return bool(get_rekordbox_pid())
    except Exception:
        return False


def colors(db):
    return {str(c.ID): (c.Commnt or "").strip() for c in db.get_color()}


def find(db, text):
    hits = [c for c in db.search_content(text) if not getattr(c, "rb_local_deleted", 0)]
    exact = [c for c in hits if (c.Title or "").lower() == text.lower()]
    hits = exact or hits
    if not hits:
        sys.exit(f"No track matching {text!r} in rekordbox.")
    if len(hits) > 1:
        print(f"{len(hits)} tracks match {text!r}; be more specific:")
        for c in hits[:10]:
            print(f"   - {c.Title}  ({c.ArtistName if hasattr(c, 'ArtistName') else ''})")
        sys.exit(1)
    return hits[0]


def playlists_of(db, content):
    try:
        return sorted(s.Playlist.Name for s in db.get_playlist_songs(ContentID=content.ID) if s.Playlist)
    except Exception as e:
        return [f"(couldn't read: {e.__class__.__name__})"]


def show(db, c, label):
    cmap = colors(db)
    print(f"\n{label}")
    print(f"   track     {c.Title}  [id {c.ID}]")
    print(f"   file      {c.FolderPath}")
    print(f"   color     {cmap.get(str(c.ColorID), 'none')}  (ColorID={c.ColorID!r})")
    print(f"   stars     {c.Rating!r}")
    print(f"   comment   {c.Commnt!r}")
    print(f"   playlists {playlists_of(db, c)}")


def backup(db):
    db_dir = Path(db.db_directory if hasattr(db, "db_directory") else db._db_dir)
    out = BACKUPS / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    for name in ("master.db", "masterPlaylists6.xml"):
        if (db_dir / name).exists():
            shutil.copy2(db_dir / name, out / name)
    return out


def cmd_check(text):
    db = open_db()
    print(f"pyrekordbox {pyrekordbox.__version__} · Python {sys.version.split()[0]}")
    print(f"rekordbox running: {'YES (fine for check, close it before write)' if rb_running() else 'no'}")
    print(f"tracks in collection: {db.get_content().count()}")
    print(f"colors: {colors(db)}")
    if text:
        show(db, find(db, text), "CURRENT VALUES")
    pl = db.get_playlist(Name=PLAYLIST).first()
    print(f"\n{PLAYLIST} playlist exists: {'yes' if pl else 'no'}")


def cmd_write(text):
    if rb_running():
        sys.exit("Close rekordbox first, then run this again.")
    if list(BACKUPS.glob("*/before.json")):
        sys.exit("A test write is still in place. Run  python3.13 tools/rbtest.py undo  first.")
    db = open_db()
    c = find(db, text)
    track_id = c.ID
    cmap = colors(db)
    color_id = next((k for k, v in cmap.items() if v.lower() == TEST["color"].lower()), None)
    if color_id is None:
        sys.exit(f"Couldn't find color {TEST['color']!r} in {cmap}")
    show(db, c, "BEFORE")
    out = backup(db)
    json.dump({"id": c.ID, "title": c.Title, "ColorID": c.ColorID, "Rating": c.Rating, "Commnt": c.Commnt,
               "had_playlist": bool(db.get_playlist(Name=PLAYLIST).first())},
              open(out / "before.json", "w"), indent=1, default=str)
    print(f"\nbackup saved: {out}")

    # the four writes
    c.ColorID = type(c.ColorID)(color_id) if c.ColorID is not None else color_id
    c.Rating = TEST["stars"]
    c.Commnt = TEST["comment"]
    pl = db.get_playlist(Name=PLAYLIST).first() or db.create_playlist(PLAYLIST)
    if c.ID not in [s.ContentID for s in db.get_playlist_songs(PlaylistID=pl.ID)]:
        db.add_to_playlist(pl, c)
    db.commit()
    db.close()

    # read back with a fresh connection, so we see what's really on disk
    db2 = open_db()
    c2 = db2.get_content(ID=track_id)
    show(db2, c2, "AFTER (read back from master.db)")
    ok = (colors(db2).get(str(c2.ColorID)) == TEST["color"] and c2.Rating == TEST["stars"]
          and c2.Commnt == TEST["comment"] and PLAYLIST in playlists_of(db2, c2))
    print(f"\n{'PASS' if ok else 'FAIL'}: database {'has' if ok else 'does NOT have'} all four changes.")
    print("Now open rekordbox and check the track (steps in chat).")


def cmd_undo():
    if rb_running():
        sys.exit("Close rekordbox first, then run this again.")
    runs = sorted(p for p in BACKUPS.glob("*/before.json"))
    if not runs:
        sys.exit("Nothing to undo.")
    before = json.load(open(runs[-1]))
    db = open_db()
    c = db.get_content(ID=before["id"])
    c.ColorID, c.Rating, c.Commnt = before["ColorID"], before["Rating"], before["Commnt"]
    pl = db.get_playlist(Name=PLAYLIST).first()
    if pl and not before["had_playlist"]:
        db.delete_playlist(pl)
    db.commit()
    db.close()
    db2 = open_db()
    show(db2, db2.get_content(ID=before["id"]), "RESTORED")
    runs[-1].rename(runs[-1].with_name("before.undone.json"))


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] not in ("check", "write", "undo"):
        sys.exit(__doc__)
    if args[0] == "check":
        cmd_check(args[1] if len(args) > 1 else "")
    elif args[0] == "write":
        if len(args) < 2:
            sys.exit('Give a track title, e.g.  python3.13 tools/rbtest.py write "Pylon"')
        cmd_write(args[1])
    else:
        cmd_undo()
