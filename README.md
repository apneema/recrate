# DJ Library

A fast tagging app for a **rekordbox** library, on Mac and Windows. Set mood colours, energy stars, playlists, comment words and hot cues with single keystrokes, then sync it all back into rekordbox (and from there to your CDJs / XDJ).

- Reads rekordbox's own database and analysis: waveforms, beat grid, phrases, cues.
- Nothing touches rekordbox until you press **Sync**. Sync backs up rekordbox first and also writes the tags into the MP3 files.
- **Grab**: press a hotkey while a song plays on Spotify; DJ Library checks whether you already have it, and the Nicotine+ plugin finds and downloads it. **Spotify check** shows which songs of a playlist you have.
- Runs entirely on your computer.

**→ Full manual: [docs/GUIDE.md](docs/GUIDE.md)**

## Download (easiest: nothing else to install)

Get the latest from the **[Releases page](https://github.com/apneema/djlib/releases)**:

- **Mac** (Apple Silicon: M1 and newer): `DJ-Library-…-mac.zip`. Unzip, drag **DJ Library** to Applications. The first time, right-click it → **Open** → Open (it isn't signed by Apple). On macOS 15, if there's no Open button: System Settings → Privacy & Security → scroll down → **Open Anyway**.
- **Windows**: `DJ-Library-…-windows.zip`. Unzip it somewhere to keep (e.g. Documents), open the folder and double-click **DJ Library.exe**. If Windows says it protected your PC: **More info → Run anyway**. Right-click the exe → Pin to Start, to find it again.

The first time it opens, a short setup asks what your mood colours and stars mean, your starter comment words, where Nicotine+ saves downloads, and installs the Nicotine+ plugin (then restart Nicotine+ and turn on **DJ Grab** in Preferences → Plugins). Everything can be changed later in **Settings**.

Your settings live outside the app (Mac: `~/Library/Application Support/DJ Library`, Windows: `%APPDATA%\DJ Library`), so a new version keeps them: when one is out, DJ Library shows **Update to …** in the sidebar; download it and replace the old app.

## Run from the code instead (Adrien's setup)

### What you need

- A Mac with **rekordbox 6** (7 should work but isn't tested) and its library already analysed
- **Python 3.13**
- Apple's **Command Line Tools** (gives you `git` and builds the app window)
- Access to this GitHub repo (it's private; ask the owner to add you)

### Install (once)

1. **Command Line Tools**: open Terminal and run `xcode-select --install`. If it says they're already installed, you're good.
2. **Python 3.13**: download it from [python.org](https://www.python.org/downloads/macos/) and install. Then open *Applications → Python 3.13* and double-click **Install Certificates.command**.
3. **Sign in to GitHub** (needed because the repo is private). Easiest: `brew install gh` then `gh auth login`. Or create a classic token with `repo` access on GitHub and paste it when git asks for a password.
4. **Get the app** and its two libraries:
   ```
   git clone https://github.com/apneema/djlib.git ~/Music/djlib
   python3.13 -m pip install -r ~/Music/djlib/requirements.txt
   ```
5. In Finder, open `~/Music/djlib`, drag **DJ Library.app** to your Dock.
6. **First launch**: right-click the app → **Open** → Open (it isn't signed by Apple, so macOS asks once). It then builds its window, which takes about 30 seconds, and opens.
7. If your music is on an external drive and a track won't play, allow access: **System Settings → Privacy & Security → Files and Folders → DJ Library → Removable Volumes**.

### Windows from the code

1. Install **Python 3.11 or newer** from python.org. On the first screen, tick **Add python.exe to PATH**.
2. Download this repo (green **Code** button → Download ZIP) and unzip it somewhere, e.g. `Music\djlib`.
3. Double-click **DJ Library (Windows).bat**. The first time it installs what it needs (a minute), then opens DJ Library in its own window (Edge or Chrome).

Works with rekordbox 6 and 7. What's Mac-only for now: the native app window and the hidden-tab Beatport lookup (on Windows, Beatport may block lookups; Discogs works).

## Every day

Open **DJ Library** from the Dock. Tag. When you're done, **quit rekordbox** and press **Sync to rekordbox**. Open rekordbox to see the changes, and export to USB as usual.

Start with the [Quick start](docs/GUIDE.md#quick-start) in the manual.

## Updating

Automatic: each time you open the app it pulls the latest version (gives up after 5 seconds if you're offline). To get an update that just came out, **Quit** and reopen. The first open after a big update can take a little longer.

## Roll back

Each version is one commit called `DJ Library 1.x.x: …`.
```
cd ~/Music/djlib
git log --oneline        # find the version you want
git checkout <id>        # run that version (the app won't auto-update while you're on it)
git checkout main        # back to the latest
```
What changed in each version: [CHANGELOG.md](CHANGELOG.md).

## Where things live

| What | Where |
| --- | --- |
| Your settings, shortcuts, unsynced edits | `~/Music/djlib/data/` (never uploaded) |
| rekordbox backups (one per Sync, last 10 kept) | `~/Music/rb_backups/` |
| Launch / error log | `~/Music/djlib/data/launcher.log` |
| Safety tests for writing to rekordbox | `tools/rbtest.py` (tags), `tools/rbcues.py` (cues), `tools/rbdupe.py` (deleting) |
| Manual | [docs/GUIDE.md](docs/GUIDE.md) |

Built with Claude.
