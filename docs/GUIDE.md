# re:crate: the manual

Everything the app does, in the order you'll need it. Installing is in the [README](../README.md).

- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [The window](#the-window)
- [Tagging a track](#tagging-a-track)
- [Tag mode](#tag-mode)
- [Listening](#listening)
- [Cues](#cues)
- [Finding tracks](#finding-tracks)
- [Duplicates and deleting](#duplicates-and-deleting)
- [Right-click menu](#right-click-menu)
- [Syncing to rekordbox](#syncing-to-rekordbox)
- [Small window](#small-window)
- [Settings](#settings)
- [Keyboard shortcuts](#keyboard-shortcuts)
- [Troubleshooting](#troubleshooting)
- [Your data](#your-data)

---

## Quick start

1. Open **re:crate** from the Dock. Your rekordbox collection appears.
2. Click **Untagged** in the sidebar, then click the first track. It shows in the tag panel on the right.
3. Press **Space** to listen. It starts at the drop (cue B) so you hear the important part.
4. Press **1–8** for the mood, **⇧1 / ⇧3 / ⇧5** for energy, **C** to add a comment word, **P** to add it to a playlist.
5. Press **J** for the next track (or turn on **Tag mode** to move on automatically).
6. When you're done: **quit rekordbox**, click **Sync to rekordbox**, check the list, confirm.

---

## How it works

- re:crate **reads** your rekordbox library: tracks, playlists, cues, and rekordbox's analysis (waveform, beat grid, phrases).
- Every change you make is **pending**: saved in the app straight away (it survives quitting), shown with an orange dot on the track, and counted in the top bar (*"12 changes not synced"*). rekordbox and your files are untouched.
- **Sync** writes the pending changes into rekordbox's database, after backing it up. It also writes title, artist, genre, comment, stars and mood into the MP3 file's own tags as a second copy. Playlists and cues live only in rekordbox.
- **⌘Z** undoes any change, as many steps back as you like, until you sync.
- If you change something in rekordbox directly, re:crate picks it up the next time you open it or press **Reload**.

---

## The window

**Top bar.** Search · rekordbox status (open / closed) · changes not synced · **Reload** · **Tag mode** · **Sync to rekordbox** · **⚙ Settings** · **Quit**.

**Sidebar (left).**
- **Collection**: everything.
- **Untagged**: tracks missing a mood or stars.
- **Not synced**: tracks with pending changes.
- **Recently added**: added to rekordbox in the last 30 days (changeable in Settings).
- **Duplicates**, **Missing files**: see [Finding tracks](#finding-tracks).
- **Mood**, **Energy**: every track with that mood or star rating.
- **Quick playlists**: up to 5 pinned playlists (pin one with 📌 when you hover it in the list below). They get keys Q W E R T.
- **Playlists**: your rekordbox playlists and folders. **+ New playlist** makes one (created in rekordbox on Sync).
- Click a section heading to fold it.

**Track list (middle).** Click to select, ⇧-click for a range, ⌘-click to add or remove one. Double-click plays. Click any column heading to sort (A–Z, or low to high), again to reverse. The arrow shows which way; blanks always go last. Columns: mood colour bar, track / artist, genre, BPM, key (Camelot), stars, date added, playlists (hover for all of them), comment.

**Tag panel (right).** Everything about the selected track(s). See [Tagging a track](#tagging-a-track).

**Player (bottom).** Previous / play / next · what's playing · waveform · time · cue buttons **A B C D** and **✓** · **← 16 bars / 16 bars →** · shuffle · **Auto-play** · volume.

---

## Tagging a track

Select one track, or several to tag them all at once (the panel says *"Tagging 5 tracks"*).

### Track info
- **Title, artist**: double-click to edit. Enter saves, Esc cancels.
- **Genre**: double-click it, or press **G**. You pick from the genres you already use (most used first, type to narrow). **+ New genre** appears only if what you typed doesn't exist. With several tracks selected it sets the genre on all of them.
- **File**: after the BPM you'll see an MP3's bitrate (amber when it's under 320 kbps), or the format (WAV, FLAC, AIFF, M4A…) when it isn't an MP3.
- **🔍** next to the genre looks it up on **Beatport** and **Discogs** at once and lists the top matches from each, right in the panel. Click a genre or style to use it. Discogs needs your token once (discogs.com → Settings → Developers → Generate new token, paste it into the panel). This is the only thing in the app that goes online, and only when you click it.

### Mood (keys 1–8, 0 clears)
Sets rekordbox's track colour. Hover a mood to read what it's for.

| Key | Mood | Colour | For |
| --- | --- | --- | --- |
| 1 | Romantic | Pink | Romantic, sexy, vocal-heavy, commercial house, melodic pop vibes |
| 2 | Aggro | Red | Peak energy, bangers, intense techno, aggressive drops |
| 3 | Groovy | Orange | Groovy, upbeat, funky, warm house, feel-good disco vibes |
| 4 | Poppy | Yellow | Happy, poppy, sing-along, summer vibes |
| 5 | Organic | Green | Organic, chill, deep house, nature-inspired, earthy |
| 6 | Fresh | Aqua | Fresh, tropical, modern pop, airy tracks, moody but synth-bright |
| 7 | Moody | Blue | Darker, moody, melancholic, progressive, deep techno |
| 8 | Dark | Purple | Mysterious, hypnotic, trippy, minimal, after-hours vibes |

### Energy (⇧1 / ⇧3 / ⇧5, ⇧0 clears)
Sets rekordbox's star rating: ★ opener / chill, ★★★ solid groove, ★★★★★ peak hour.

### Playlists
- The 2 × 2 grid: **top row** = the last 2 playlists you added to (keys **A S**), **bottom row** = 2 best guesses from the track's genre, mood and stars (keys **F V**; hover to see why). Click to add, click again to remove. ✓ = the track is in it.
- **Any playlist… (P)**: search all playlists, your 2 most recent at the top. Type a new name and press Enter to create one.
- **In:** lists the playlists the track is in. Click a name to open that playlist; hover it for **×** to take the track out.
- Pinned playlists (Q W E R T) and a third recent one (D) work from the keyboard too.

### Comment
rekordbox's comment field, kept tidy as a list of words, plus an optional free-text note: `Trippy; Vocals | great 2nd drop`.
- **On track** (first row): every word in the track's comment right now. Click one to remove it.
- Suggestions below it: **Top** (your most used), **Genre** (most used on this genre; for a rare genre, the closest genre by name), **Recent** (words you added last). Click to add.
- **C** adds any word: type it, Enter. If it already exists in any capitalisation, your existing spelling is used, so words don't get duplicated. ↑↓ picks one of your words instead.
- **Note**: free text after the words. Click **+ note** to add one (it stays open once the track has a note). Give it a key in Settings if you want one.
- **Clean up words** (sidebar) finds words that look like the same thing (*Vocal* / *Vocals*, *Hard Techno* / *hardtechno*, typos), lets you pick the spelling to keep and merges it on every track. Likely typos start unticked so you check them first. It also lists every word with **Rename** and **Remove** (on every track). Pending until Sync; ⌘Z undoes.
- **Clean up genres** (sidebar) does the same for genres: groups that are the same genre written differently (capitals, dashes, slashes, & / and, word order, typos), plus every genre with a count where you can tick several and merge them into one, rename, or remove.
- Settings → **Comment words** controls which rows show and which words are never suggested (e.g. `320kbps`). Words that are exactly a genre name are kept out of Top and Genre.

---

## Tag mode

For going through a pile of tracks. Turn it on with the **Tag mode** button in the top bar (or **⇧T**).

When the selected track has **a mood, stars and at least one comment word**, the app moves to the next track in the list and plays it (from cue B). After a comment word it waits 1.5 seconds in case you add another; any other change resets the wait.

A fast loop: **Untagged** → Tag mode on → listen → `3` `⇧5` `C trippy ⏎` → next track starts by itself.

---

## Listening

- **Play**: Space, or double-click a track. **N / B**: next / previous.
- New tracks **start at cue B** (your rekordbox cue, else the suggested drop, else the beginning). Change to Beginning or Cue A in Settings → Playback.
- **Click the waveform** to jump there. **← / →** jump 16 bars.
- **Auto-play** (L): when a track ends, the next one starts. **Shuffle** (X): shuffles whatever list you're looking at.
- **Volume**: the slider, or **− / =**.

**Reading the waveform.** Colours are rekordbox's RGB view (red = lows, green = mids, blue = highs). While a track plays, the part still to come is dimmed. The strip underneath is rekordbox's phrase analysis. Thin lines every 16 bars. Hover for time, bar and phrase.

---

## Cues

| On the waveform | Meaning |
| --- | --- |
| Solid green flag | Hot cue in rekordbox |
| Solid white flag | Hot cue you set here, not synced yet |
| Dashed cyan / orange flag | Suggested cue (not saved anywhere yet) |
| Small grey tick at the top | Memory cue |

**Cue buttons A B C D** (above the 16-bar buttons):
- A cue that exists shows its time. Click it to play from there; hover for **×** to remove it. **‹ ›** on either side move it 1 bar (⇧-click: 8 bars, stopping at a drop).
- A suggested cue is dashed. Not playing: click to preview it. Playing: click to set the cue right where you are instead. Hover for **✓** to keep the suggestion; **‹ ›** move it like a real cue (moving B or D brings A or C along, 32 bars before).
- An empty one is grey: click it while the track plays to set that cue at the playhead.
- **✓** at the end keeps all suggested cues in one go.

**On the waveform:** drag any cue flag to move it (snaps to the beat). Right-click the waveform to set, move or remove A–D right there, or **⌥A–⌥D** to set them at the playhead. Everything snaps to the nearest beat.

**How suggestions work.** For every letter the track doesn't have yet. If it already has some cues, the suggestions fit around them: with your A set, B is the first drop after it; with B set, A is 32 bars before; D is the big drop after B and C 32 bars before D. Your cues are never moved, and a suggestion that would land out of order is left out.
- **D** = the big drop: the strongest drop after the biggest breakdown. **C** = 32 bars before it.
- **B** = a real drop before C (one that follows a breakdown; an intro kicking in doesn't count). **A** = 32 bars before it.
- Settings → Playback → **Suggested cues** switches between *strongest earlier drop*, *first real drop*, or the original *Classic* rule. **Run check** compares each rule with the B and D cues you've set yourself and tells you which matches you best.

---

## Finding tracks

- **Search** ( / ): artist, title, label, comment, genre.
- **Genre box** (next to the list title): click for your genres with counts, type to narrow, tick as many as you like. **×** clears.
- **Filters** button (next to the genre search): a BPM range (or ±3% / ±6% around what's playing), Camelot keys, or **Mixes with playing track** (same key, ±1, and the A/B swap).
- **Quality** (in the Filters box): **MP3 320**, **MP3 under 320**, or **Not MP3**.
- **Right-click a column header** to filter by it: Track (title contains), Artist (artist contains), Genre, BPM, Key, Stars, Added (last N days), Playlists (in none / in at least one), Comment (contains, or empty).
- **Each view has its own filters** (Collection, Untagged, each playlist…), so opening a playlist shows everything in it. Filters are saved, so they're still there next time. Whatever's on shows as chips above the list (× clears one, **Clear all** clears everything), and filtered columns get a dot.
- **Filters on / off** (left of the chips) turns this view's filters off for now; one click brings them back. A filter that can't apply in a view (Playlists inside a playlist, Added inside Recently added) is greyed "not used here".
- **Playlists & folders**: right-click one in the sidebar to rename, move to a folder, delete, or make a new playlist or folder in or next to it. Deleting never removes tracks from your collection. These wait for Sync like everything else, and ⌘Z undoes.
- **Select several**: tick the checkbox on a row (shift-click a checkbox to tick everything in between), or the header checkbox / **⌘A** for the whole list. A bar above the list then offers Add to playlist, Remove from this playlist, Set genre, Delete, Revert and Clear selection; mood, energy, stars and words in the panel apply to all of them.
- **Rules** button: build a search from rules, like “Genre has fewer than 5 songs”. **+ Add rule** for more, then match **All (and)** or **Any (or)**. Works on genre, artist, title, label, comment, playlists, mood, stars, BPM, key, plays, bitrate and date added. With a song-count rule, genres or artists are grouped smallest first with the count next to the name.
- **Tabs**: click an artist or genre in the list (or ↗ in the tag panel) to open it in a new tab. ⌘-click anything in the sidebar to open it in a tab, **+** for a new one. **⌃Tab** next, **⌃⇧Tab** previous, **⌥W** close. Each tab keeps its own search, filters, sort, scroll and back / forward. Tabs start fresh when you reopen the app.
- **Back / forward**: ‹ › next to the list title, **⌘[ / ⌘]**, or your mouse's side buttons. Back returns to the view you came from with its filters, search, sort, track and scroll exactly as you left them.
- These all combine with each other and with whatever is selected in the sidebar.
- **Duplicates**: see [Duplicates and deleting](#duplicates-and-deleting).
- **Missing files**: tracks whose file isn't where rekordbox expects. If a whole drive is unplugged you'll see one *"isn't connected"* note instead.
  - **Find missing files…** (top of that list) searches `~/Music` and every plugged-in drive by file name. *Same name + size* is ticked for you; *same name, check it* (e.g. re-encoded) is yours to tick; anything not found is listed. Relinks are pending until Sync, which puts the new location into rekordbox (and its analysis files), so the track stops being missing there too and keeps its cues, playlists and tags.
  - The very first time, it relinks **one** track as a test. After Sync, open rekordbox, check that track plays, and click **Yes, it works**. After that it does all the ones you tick.

---

## Duplicates and deleting

**Duplicates** (sidebar) groups tracks with the same artist + title, ignoring capitals, "feat." and "(Original Mix)"-style endings:
- *same file* / *same track* (length within 2 s, e.g. another bitrate) are real duplicates;
- *other version* (e.g. Extended vs Original) is shown but never removed.

In each group the copy worth keeping gets **⭐ keep**: the most hot cues, playlists, mood, stars, comment words, genre and plays (ties: higher bitrate, bigger file; a copy whose file is missing never wins). Select any copy to see the whole group in the tag panel, with why each copy scored as it did.
- **Keep this one** overrides the choice.
- **Merge & remove** (one group) or **Clean up N duplicate groups…** (top of the list, with a review first): the keeper takes over anything only the other copies had (their playlists, in the exact position the removed copy had, their cues if it has none, their comment words, their mood or stars if it has none), and the other copies are marked for deletion.

**Delete song** (right-click a track or a selection) marks tracks for deletion directly.

Deleting is pending like everything else (struck through, *deleting on sync*; ⌘Z or **Keep it** undoes). On **Sync** the track is removed from rekordbox together with its playlist entries and cues, so it doesn't show up as missing there, and its file is moved to the macOS **Trash**. Nothing is deleted for good until you empty the Trash, and rekordbox is backed up first.

The first time, macOS may ask to let re:crate control Finder (that's how files go to the Trash with *Put Back* working). Say OK.

**Before your first real clean-up**, run the one-time safety test: in Terminal,
```
cd ~/Music/recrate
python3.13 tools/rbdupe.py check "Some Title"     # find a track that has a duplicate
python3.13 tools/rbdupe.py remove <id>            # rekordbox closed; removes that copy only, file untouched
# open rekordbox, check it's gone and nothing shows as missing, quit rekordbox
python3.13 tools/rbdupe.py undo                   # puts it back exactly as it was
```

---

## Right-click menu

Right-click a track (or a selection):
- **Remove from "<playlist>"**: when you're viewing that playlist. Same as **⌫**.
- **Add to playlist…**, **Remove from playlist** (lists every playlist the selection is in).
- **Set genre…**
- **Delete song…**: removed from rekordbox, file to the Trash, on Sync.
- **Show in Finder**, **Copy "Artist – Title"**, **Google the genre**.
- **Revert unsynced changes**: throws away the pending edits on those tracks only.

All undoable with ⌘Z.

---

## Syncing to rekordbox

1. **Quit rekordbox.** The app won't write while it's open (rekordbox would overwrite the changes). The top bar shows whether it's closed.
2. Click **Sync to rekordbox**. You see every change grouped by type.
3. If something was **also changed in rekordbox** since you edited it, you pick which one wins, track by track.
4. Confirm. The app backs up rekordbox's database to `~/Music/rb_backups/`, writes the changes, then writes the MP3 tags.
5. Open rekordbox: it's all there. To get it on your player, export to USB from rekordbox as usual.

Names are reused: if an artist or genre already exists in rekordbox (any capitalisation), the track uses it rather than creating a near-duplicate. New playlists are created on Sync.

---

## Small window

Make the window narrow (under ~860 px) and it switches to a compact layout for listening while you do something else: 3 tracks on top, the tag panel below, the cue buttons in the player. **☰** (or **⇧G**) slides the sidebar out.

---

## Settings

**⚙** in the top bar. Changes only take effect when you click **Save changes**; Cancel throws them away.

- **Comment words**: which word rows show, hide words that are genre names, your list of never-suggested words.
- **Playback**: where new tracks start (Beginning / Cue A / Cue B), the suggested-cue rule and the check against your cues, how many days *Recently added* covers.
- **Keyboard shortcuts**: click a key to change it, **+ key** for a second one, **×** to remove. A key does one thing: giving it to another action asks first, and an action left with no key shows a red **!**. **Reset** puts defaults back.
- **Your shortcuts**: make a key that adds/removes a specific playlist, toggles a comment word, sets mood + stars in one press, or jumps to a cue.

---

## Keyboard shortcuts

Defaults (all changeable in Settings).

| Key | Does |
| --- | --- |
| Space | Play / pause (plays the selected track) |
| N / B | Next / previous track |
| ← / → | Jump 16 bars back / forward |
| J or ↓ / K or ↑ | Next / previous row |
| / | Search |
| 1–8 / 0 | Mood / clear mood |
| ⇧1 ⇧3 ⇧5 / ⇧0 | Stars / clear stars |
| A S D | Recent playlists 1–3 |
| F V | Best-guess playlists 1–2 |
| Q W E R T | Pinned playlists 1–5 |
| P | Any playlist (search / create) |
| ⌫ / Delete | Remove selected from the playlist you're viewing |
| C | Add a comment word |
| G | Change genre |
| ⌥A ⌥B ⌥C ⌥D | Set cue at the playhead |
| ⇧T | Tag mode on / off |
| L / X | Auto-play / shuffle on or off |
| − / = | Volume down / up |
| ⇧G | Show the sidebar (small window) |
| ⌘Z | Undo |
| Esc | Close a box / leave a text field |

No key by default (add one in Settings): jump to cue A–D, add suggested cues, comment note, Google the genre, open Sync.

---

## Troubleshooting

**"Can't play this file" / nothing plays.** macOS may be blocking the app from your external drive: System Settings → Privacy & Security → Files and Folders → re:crate → turn on **Removable Volumes**. Also check the drive is plugged in.

**"<drive> isn't connected".** The drive your music is on isn't plugged in. Tagging still works; playback and file tags need the drive.

**Sync says rekordbox is open.** Quit rekordbox completely (⌘Q), then click **Check again**.

**It opened in a Chrome window instead of its own.** The window couldn't be built, usually because the Command Line Tools are missing (`xcode-select --install`). The reason is at the end of `~/Music/recrate/data/launcher.log`. Fix it and reopen; the app retries when it updates.

**Didn't update.** It only updates when it can reach GitHub within 5 seconds and when you haven't edited its files yourself. In Terminal: `cd ~/Music/recrate && git pull`.

**Undo a sync.** Quit rekordbox. Open `~/Music/rb_backups/`, pick the folder from just before that sync (`djlib-YYYYMMDD-HHMMSS`), and copy its `master.db` over the one in `~/Library/Pioneer/rekordbox/`. Keep a copy of the current one first.

**Start over with unsynced edits.** Sync → **Discard all**, or right-click tracks → Revert unsynced changes.

---

## Your data

- Everything stays on your Mac. The app talks only to rekordbox's files, your music files, and GitHub (for updates). The 🔍 button opens Google in your browser.
- Your settings and unsynced edits are in `~/Music/recrate/data/`. They're never uploaded and survive updates.
- Each sync keeps a rekordbox backup in `~/Music/rb_backups/` (last 10).

### Placing cues precisely
- **▲ markers** along the bottom of the waveform are the drops re:crate found. Click one to put cue A–D exactly on it.
- Cues **snap** to beat 1 of the nearest bar, and to a phrase start when you're within a bar of one. Drag a flag with **⇧** for any bar, **⌥** for any beat.
- While you **drag** a cue flag, a zoomed view of ±8 bars shows every bar number.
- **⇧→ / ⇧←** jump the playhead phrase by phrase; press the set-cue key (⌥A…⌥D) when the drop hits.
