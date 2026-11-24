# DJ Library

Tag a rekordbox library fast (mood color, energy stars, playlists, comments) and sync it straight back into rekordbox v6, then on to the XDJ-AZ.

Reads rekordbox's own database and analysis (waveforms, beat grid, phrases). Edits wait as "pending" until you press **Sync**, which runs only with rekordbox closed, backs up `master.db` first, and mirrors comment / stars / mood into the MP3 tags.

## Setup (once per Mac)

1. Install **Python 3.13** from [python.org](https://www.python.org/downloads/macos/), then run *Install Certificates.command* from the Python folder in Applications.
2. Install the two libraries:
   ```
   python3.13 -m pip install -r requirements.txt
   ```
3. Clone this repo to `~/Music/djlib`.
4. Drag **DJ Library.app** to the Dock. First launch: right-click → Open (it isn't signed by Apple).

## Using it

Open **DJ Library** from the Dock. It updates itself from GitHub, starts, and opens in its own window. **Quit** in the top bar, closing the window, or Cmd+Q stops it; unsynced edits are kept.

The window is a small native Mac app, built on your Mac the first time (needs Apple's Command Line Tools, which git already installed). If that build fails, it opens in a Chrome window instead; the reason is in `data/launcher.log`. To force Chrome, create an empty file `data/use-chrome`.

Without the app: `python3.13 app.py`, then open http://localhost:8765.

| Key | Does |
| --- | --- |
| Space / double-click | Play |
| J / K | Next / previous track |
| 1–8, 0 | Mood (Romantic, Aggro, Groovy, Poppy, Organic, Fresh, Moody, Dark), clear |
| ⇧1 ⇧3 ⇧5, ⇧0 | Stars, clear |
| Q W E R T | Pinned playlists (📌 in the sidebar) |
| A S D | Last 3 playlists added to |
| P | Any playlist (search, create) |
| C | Add a comment word |
| G | Change genre |
| ← / → | Jump 16 bars |
| ⌘Z | Undo |
| N / B | Next / previous track |
| X / L | Shuffle / auto-play on or off |

Double-click the title, artist or genre in the tag panel to edit them. The 🔍 next to them Googles the track's genre.

Cues: right-click the waveform to set, move or remove hot cues A–D (snapped to the beat), or ⌥A–⌥D at the playhead. They're written to rekordbox on Sync.

These are the defaults. Change any of them, or add your own (a specific playlist, a comment word, mood + stars in one press, jump to a cue), under ⚙ Settings.

## Where things live

- Your settings and unsynced edits: `data/` (not in git)
- rekordbox backups: `~/Music/rb_backups` (last 10 kept)
- Tests for writing into rekordbox: `tools/rbtest.py` (color, stars, comment, playlist) and `tools/rbcues.py` (hot cues)

## Roll back

```
git log --oneline        # each version is one commit, named "DJ Library 1.x.x: …"
git checkout <id>        # run that version
git checkout main        # back to the latest
```

Built with Claude.
