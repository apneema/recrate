# re:crate: notes for Claude

re:crate (was "DJ Library") tags and syncs Adrien's rekordbox library, and grabs songs from Spotify into Nicotine+.
Repo: apneema/recrate (public). Adrien's working copy: ~/Music/recrate on his Mac mini (also a copy on his MacBook Pro).

## Adrien's rules (always)
- **Don't push until he says "push" or "ship".** He comes up with ideas fast: commit locally on a `next` branch, batch everything, then merge to main and push once when he says so. Same for tags, releases and CI test runs: ask first.
- Casual, short answers. Concrete steps over theory. He pushes back on over-engineering.
- When you ship, write the CHANGELOG entry (plain language, what he'll notice) and bump VERSION.
- Never touch his real rekordbox database while rekordbox is open. Sync already backs it up to ~/Music/rb_backups first.

## How it fits together
- `app.py`: Python stdlib HTTP server on port 8765. Reads rekordbox's master.db via pyrekordbox (v6 and v7), keeps edits pending in `data/pending.json` until Sync, writes tags into MP3s with mutagen. Settings in `data/settings.json`.
- `grab.py`: Grab list and Spotify check. Matching (same rules as his old spotify_gap.py: remixes and other versions are different songs), Spotify now-playing (osascript on Mac, window title on Windows), wanted.txt / grab_log.txt / config.json in the grab folder, Nicotine+ plugin install.
- `nicotine_plugin/`: the DJ Grab plugin for Nicotine+ 3.3.x. Installed into ~/.local/share/nicotine/plugins/dj_grab (Mac) by the app; `__GRAB_DIR__` is replaced on install. Bump `Version` in PLUGININFO when it changes.
- `static/index.html`: the whole UI (vanilla JS, one file).
- `recrate.app/`: Mac launcher (bash) + `Resources/window/main.swift`, the native WKWebView window (global hotkey via Carbon, hidden Beatport tab). The launcher git-pulls, starts app.py with Python 3.13 and compiles the window once with swiftc. Bundle id stays `local.dreez.djlibrary` (keeps macOS drive permissions).
- `recrate (Windows).bat`: Windows start script for a code copy.
- `packaging/recrate.spec` + `.github/workflows/release.yml`: downloadable apps (Python bundled) for his brother. Publishing a GitHub release with a new `vX.Y.Z` tag builds the Mac (Apple Silicon) and Windows zips and attaches them. `packaging/START HERE.txt` goes in each zip. GitHub's Mac runners are sometimes out of capacity: if the Mac job is cancelled with "not acquired by Runner", re-run it, or build the Mac zip locally on his Mac mini (same steps as the workflow's mac job) and `gh release upload`.
- Packaged app keeps data in ~/Library/Application Support/recrate or %APPDATA%\recrate; a code copy uses `data/` in the repo. The app checks GitHub releases for updates and shows "Update to …".

## Testing
- Never test against his real library by accident. Env vars: `DJLIB_FAKE_DB` (unencrypted stand-in master.db), `DJLIB_DATA`, `DJLIB_BACKUPS`, `DJLIB_PORT`.
- `python3 app.py --version` is the quick smoke test. `python3 app.py --no-browser` runs it; the UI is at http://localhost:8765.
- If the real app is open, it already holds port 8765: use another `DJLIB_PORT` for tests.

## Open items (Dec 2026)
- First real-world run of the Windows app on his brother's PC (hotkey, Recycle Bin, notifications, window title now-playing were never run on real Windows).
- v1.31.0 release: check both zips are attached.
- Ideas he floated: a playlist clean-up tool (empty playlists, the same song twice in a playlist, near-duplicate playlists to merge). Not scoped yet.
- MacBook Pro copy still needs the djlib → recrate folder move.
- Release workflow: make the release step attach whatever built (don't skip Windows when the Mac runner is unavailable).
