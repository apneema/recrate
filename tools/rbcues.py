#!/usr/bin/env python3
"""rbcues: prove we can write hot cues A-D into rekordbox v6 (one track, fully undoable).

  python3.13 tools/rbcues.py inspect "Pylon"   read-only: how rekordbox stores your existing hot cues,
                                          and the A-D the app suggests for this track
  python3.13 tools/rbcues.py write "Pylon"     backs up, then adds the 4 suggested hot cues to that track
  python3.13 tools/rbcues.py undo              removes exactly those 4 cues again

rekordbox must be closed for write and undo. The track must have no hot cues yet.
New cues copy the format of a hot cue rekordbox itself created in your library.
"""
import json
import os
import shutil
import sys
import time
import uuid
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import app  # the djlib app: reading rekordbox, waveform analysis, cue suggestions
from pyrekordbox.masterdb import models as M

BACKUPS = Path(os.environ.get("RBCUES_BACKUPS", Path.home() / "Music" / "rb_backups"))
SKIP = {"ID", "ContentID", "ContentUUID", "UUID", "InMsec", "InFrame", "InMpegFrame", "InMpegAbs",
        "CueMicrosec", "InPointSeekInfo", "Kind", "usn", "rb_local_usn", "created_at", "updated_at"}


def cols():
    return [c.name for c in M.DjmdCue.__table__.columns]


def row(c):
    return {k: getattr(c, k) for k in cols()}


def find(db, text):
    hits = [c for c in db.search_content(text) if not getattr(c, "rb_local_deleted", 0)]
    exact = [c for c in hits if (c.Title or "").lower() == text.lower()]
    hits = exact or hits
    if len(hits) != 1:
        print(f"{len(hits)} tracks match {text!r}" + (":" if hits else ""))
        for c in hits[:10]:
            print("   -", c.Title)
        sys.exit(1)
    return hits[0]


def hot_cues(db, content_id):
    return sorted([c for c in db.query(M.DjmdCue).filter(M.DjmdCue.ContentID == str(content_id))
                   if (c.Kind or 0) > 0 and not getattr(c, "rb_local_deleted", 0)], key=lambda c: c.InMsec or 0)


def suggestions(db, content):
    app.SHARE_DIR = app.db_dir(db) / "share"
    w = app.read_wave(content.AnalysisDataPath or "")
    if w.get("error"):
        sys.exit(f"No rekordbox analysis for this track ({w['error']}). Analyze it in rekordbox first.")
    s = app.suggest_cues(w)
    if not s.get("cues"):
        sys.exit(f"No cue suggestion for this track: {s.get('error')}")
    return s


def learn_format(db):
    """Kind numbers for A, B, C, D and time ratios, learned from tracks that already have 4+ hot cues."""
    kinds_seen = Counter()
    per_track = {}
    for c in db.query(M.DjmdCue).filter(M.DjmdCue.Kind > 0):
        if getattr(c, "rb_local_deleted", 0):
            continue
        kinds_seen[c.Kind] += 1
        per_track.setdefault(c.ContentID, []).append(c)
    loops = sum(1 for cs in per_track.values() for c in cs if (c.OutMsec or -1) not in (-1, 0, None))
    plain = [c for cs in per_track.values() for c in cs if (c.OutMsec or -1) in (-1, None) and (c.InMsec or 0) > 1000]
    ratio = lambda f: sorted((getattr(c, f) or 0) / c.InMsec for c in plain)[len(plain) // 2] if plain else None
    order = sorted(kinds_seen)
    return {"kinds_seen": dict(sorted(kinds_seen.items())), "abcd": order[:4], "tracks_with_hot": len(per_track),
            "loops": loops, "template": plain[0] if plain else None,
            "frame_per_ms": ratio("InFrame"), "micro_per_ms": ratio("CueMicrosec")}


def cmd_inspect(text):
    db = app.open_db()
    f = learn_format(db)
    print(f"Hot cues in your library: {sum(f['kinds_seen'].values())} on {f['tracks_with_hot']} tracks ({f['loops']} are loops)")
    print(f"Kind numbers used: {f['kinds_seen']}  ->  A-D would be Kind {f['abcd']}")
    print(f"InFrame per ms: {f['frame_per_ms']}   CueMicrosec per ms: {f['micro_per_ms']}")
    t = f["template"]
    if t is not None:
        print("\nOne hot cue rekordbox made (all fields):")
        for k, v in row(t).items():
            print(f"   {k:18s} {v!r}")
        others = hot_cues(db, t.ContentID)
        print(f"\nAll hot cues on that same track ({db.get_content(ID=t.ContentID).Title}):")
        for c in others:
            print(f"   Kind={c.Kind} InMsec={c.InMsec} InFrame={c.InFrame} InMpegFrame={c.InMpegFrame} "
                  f"InMpegAbs={c.InMpegAbs} OutMsec={c.OutMsec} Color={c.Color} ColorTableIndex={c.ColorTableIndex} "
                  f"CueMicrosec={c.CueMicrosec} Seek={c.InPointSeekInfo!r}")
    if text:
        c = find(db, text)
        existing = hot_cues(db, c.ID)
        print(f"\nTrack: {c.Title}  [id {c.ID}]  hot cues now: {len(existing)}")
        s = suggestions(db, c)
        for q in s["cues"]:
            print(f"   would add {q['name']}  {int(q['t'] // 60)}:{q['t'] % 60:05.2f}  bar {q['bar']}  ({q['what']})")
        for fl in s["flags"]:
            print("   note:", fl)


def cmd_write(text):
    if app.rb_running():
        sys.exit("Close rekordbox first, then run this again.")
    if list(BACKUPS.glob("*/cues_added.json")):
        sys.exit("A cue test is still in place. Run  python3.13 tools/rbcues.py undo  first.")
    db = app.open_db()
    f = learn_format(db)
    if f["template"] is None or len(f["abcd"]) < 4 or not f["frame_per_ms"]:
        sys.exit("Need at least one track with hot cues A-D made in rekordbox to copy the format from.")
    c = find(db, text)
    if hot_cues(db, c.ID):
        sys.exit(f"{c.Title} already has hot cues; pick a track without any.")
    s = suggestions(db, c)
    tpl = row(f["template"])
    out = BACKUPS / ("cues-" + time.strftime("%Y%m%d-%H%M%S"))
    out.mkdir(parents=True, exist_ok=True)
    src = app.db_dir(db)
    for name in ("master.db", "masterPlaylists6.xml"):
        if (src / name).exists():
            shutil.copy2(src / name, out / name)
    print(f"backup saved: {out}")
    kind_for = dict(zip("ABCD", f["abcd"]))
    title, cid = c.Title, str(c.ID)
    added = []
    for q in s["cues"]:
        ms = int(round(q["t"] * 1000))
        fields = {k: v for k, v in tpl.items() if k not in SKIP}
        fields.update(
            ID=str(db.generate_unused_id(M.DjmdCue)), ContentID=str(c.ID), ContentUUID=c.UUID, UUID=str(uuid.uuid4()),
            Kind=kind_for[q["name"]], InMsec=ms, InFrame=int(round(ms * f["frame_per_ms"])),
            CueMicrosec=int(round(ms * f["micro_per_ms"])) if f["micro_per_ms"] else tpl.get("CueMicrosec"),
            InMpegFrame=0, InMpegAbs=0, InPointSeekInfo="", Comment="",
        )
        cue = M.DjmdCue(**{k: v for k, v in fields.items() if k in cols()})
        db.add(cue)
        added.append({"id": fields["ID"], "name": q["name"], "ms": ms, "kind": fields["Kind"]})
    # receipt first, so undo always knows what to remove even if anything below fails
    json.dump({"track": title, "content_id": cid, "cues": added}, open(out / "cues_added.json", "w"), indent=1)
    db.commit()
    db.close()
    db2 = app.open_db()
    back = hot_cues(db2, cid)
    print(f"\nRead back from master.db: {title}")
    for b in back:
        print(f"   Kind={b.Kind}  {b.InMsec / 1000:.2f}s  InFrame={b.InFrame}")
    ok = len(back) == len(added)
    print(f"\n{'PASS' if ok else 'FAIL'}: {len(back)} of {len(added)} hot cues in the database.")
    print("Now open rekordbox and check the track (steps in chat).")


def cmd_undo():
    if app.rb_running():
        sys.exit("Close rekordbox first, then run this again.")
    runs = sorted(BACKUPS.glob("*/cues_added.json"))
    if not runs:
        sys.exit("Nothing to undo.")
    info = json.load(open(runs[-1]))
    db = app.open_db()
    ids = {a["id"] for a in info["cues"]}
    n = 0
    for cue in db.query(M.DjmdCue).filter(M.DjmdCue.ID.in_(ids)):
        db.delete(cue)
        n += 1
    db.commit()
    db.close()
    left = hot_cues(app.open_db(), info["content_id"])
    print(f"Removed {n} test cues from {info['track']}. Hot cues left on it: {len(left)}")
    runs[-1].rename(runs[-1].with_name("cues_added.undone.json"))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("inspect", "write", "undo"):
        sys.exit(__doc__)
    if a[0] == "inspect":
        cmd_inspect(a[1] if len(a) > 1 else "")
    elif a[0] == "write":
        if len(a) < 2:
            sys.exit('Give a track title, e.g.  python3.13 tools/rbcues.py write "Pylon"')
        cmd_write(a[1])
    else:
        cmd_undo()
