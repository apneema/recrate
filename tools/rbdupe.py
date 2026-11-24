#!/usr/bin/env python3
"""rbdupe: prove DJ Library can remove a track from the rekordbox collection (fully undoable).

  python3.13 tools/rbdupe.py check "Title"   read-only: every track with that title, with its id, file, cues, playlists
  python3.13 tools/rbdupe.py remove <id>     backs up master.db, then removes that ONE track from the collection
                                             (its playlist entries and cues too). The music file is NOT touched.
  python3.13 tools/rbdupe.py undo            puts master.db back exactly as it was before the remove

rekordbox must be closed for remove and undo.
"""
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import app  # noqa: E402

BACKUPS = Path.home() / "Music" / "rb_backups"


def info(db, c):
    from pyrekordbox.masterdb import models as M
    cues = db.query(M.DjmdCue).filter(M.DjmdCue.ContentID == str(c.ID)).count()
    pls = [s.Playlist.Name for s in db.get_playlist_songs(ContentID=c.ID) if s.Playlist]
    return f"id {c.ID}  ·  {c.Title} — {c.ArtistName if hasattr(c, 'ArtistName') else ''}\n     file: {c.FolderPath}\n     cues: {cues}  playlists: {pls}"


def cmd_check(title):
    db = app.open_db()
    hits = [c for c in db.search_content(title) if (c.Title or "").lower().startswith(title.lower())]
    if not hits:
        sys.exit(f"No track titled {title!r}.")
    for c in hits:
        print(info(db, c))
    print(f"\n{len(hits)} track(s). To test, pick the copy you'd delete:  python3.13 tools/rbdupe.py remove <id>")


def cmd_remove(tid):
    if app.rb_running():
        sys.exit("Close rekordbox first, then run this again.")
    if list(BACKUPS.glob("dupetest-*/receipt.json")):
        sys.exit("A test remove is still in place. Run  python3.13 tools/rbdupe.py undo  first.")
    db = app.open_db()
    c = db.get_content(ID=tid)
    if c is None:
        sys.exit(f"No track with id {tid}.")
    print("Removing from the collection (file stays where it is):\n" + info(db, c))
    src = app.db_dir(db)
    out = BACKUPS / ("dupetest-" + time.strftime("%Y%m%d-%H%M%S"))
    out.mkdir(parents=True, exist_ok=True)
    for name in ("master.db", "masterPlaylists6.xml"):
        if (src / name).exists():
            shutil.copy2(src / name, out / name)
    json.dump({"id": str(c.ID), "title": c.Title, "db_dir": str(src)}, open(out / "receipt.json", "w"))
    print(f"backup saved: {out}")
    app.remove_track(db, c)
    db.commit()
    db.close()
    gone = app.open_db().get_content(ID=tid) is None
    print(f"\n{'PASS' if gone else 'FAIL'}: track {'is gone from' if gone else 'is still in'} the database.")
    print("Now open rekordbox: the track should be gone from the collection and its playlists, with nothing")
    print("showing as missing. Then quit rekordbox and run:  python3.13 tools/rbdupe.py undo")


def cmd_undo():
    if app.rb_running():
        sys.exit("Close rekordbox first, then run this again.")
    runs = sorted(BACKUPS.glob("dupetest-*/receipt.json"))
    if not runs:
        sys.exit("Nothing to undo.")
    r = json.load(open(runs[-1]))
    dst = Path(r["db_dir"])
    for name in ("master.db", "masterPlaylists6.xml"):
        if (runs[-1].parent / name).exists():
            shutil.copy2(runs[-1].parent / name, dst / name)
    runs[-1].rename(runs[-1].with_name("receipt.undone.json"))
    back = app.open_db().get_content(ID=r["id"]) is not None
    print(f"{'Restored' if back else 'Restore FAILED for'}: {r['title']} (id {r['id']}).")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("check", "remove", "undo") or (a[0] != "undo" and len(a) < 2):
        sys.exit(__doc__)
    {"check": cmd_check, "remove": cmd_remove}.get(a[0], lambda _=None: cmd_undo())(a[1] if len(a) > 1 else None)
