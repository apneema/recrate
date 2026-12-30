# Changelog

## Unreleased (held for the next push)
- **Sort by any column**: Playlists sorts now too. Click a heading for A–Z, again for Z–A, with an arrow showing which way. Capital letters no longer split the order, blanks go last, and the playlists on a song are listed A–Z. To filter by playlists, right-click the heading.

## 1.31.2
- **Sharper logo**: same purple, colon and play button, redrawn with softer corners, lighter dots and even spacing. In the app, the Mac and Windows icons and the browser tab.
- **Tabs**: click an artist or genre in the list (or the ↗ next to it in the tag panel) to open everything by that artist or in that genre in a new tab. ⌘-click anything in the sidebar to open it in a tab, + for a new one. Each tab keeps its own search, filters, sort, place in the list and back / forward. ⌃Tab switches, ⌥W closes. An artist tab also finds their collabs.
- **Rules**: a new button next to Filters. Build a search like “Genre has fewer than 5 songs”, add more rules and match all or any of them: genre, artist, title, label, comment, playlists, mood, stars, BPM, key, plays, bitrate, date added. Genres and artists found this way are grouped, smallest first, with the song count next to the name.
- **Browse… buttons for folders**: Settings → Grab (download folder, extra “have it” folders, Nicotine+ incomplete folder, grab folder) and the first-launch setup open your computer’s own folder picker, so you don’t have to type paths.

## 1.31.1
- **The Mac download opens on macOS 14 (Sonoma) and newer.** 1.31.0 crashed right away on anything older than macOS 15. The git copy was never affected.

## 1.31.0
- **DJ Library is now re:crate**: new name and purple cue + play icon, in the app, window, menus, notifications and manual. Files and folders are called `recrate` (Mac file names can't hold a colon): `recrate.app`, `~/Music/recrate`, the repo `apneema/recrate`. Settings, unsynced edits and backups carry over. The window rebuilds itself once on the next launch.
- **Make it yours**: the first time DJ Library opens on a new install, a setup screen asks what each of rekordbox's 8 mood colors means to you (name + description), what 1 / 3 / 5 stars mean, your starter comment words, whether to suggest hot cues, and (optionally) a Discogs token. Change any of it later in Settings → Moods, stars & starter words → Edit…, or Reset to defaults. Mood names show everywhere: the panel, sidebar, keyboard shortcuts and the mood written into the MP3. Existing installs skip the setup and keep today's names.
- Suggested cues can be turned **Off** (the ▲ drop markers stay).
- **Windows**: start with *DJ Library (Windows).bat* (opens in an Edge/Chrome app window). Deleting a song moves it to the Recycle Bin, *Show in Explorer* selects the file, tracks on an unplugged drive (D:, E:…) show as offline instead of missing, and *Find them on this computer* searches your Music folder and every plugged-in drive.
- A blank or damaged settings file no longer stops the app from loading.
- **Grab list** (sidebar): DJ Grab is now part of DJ Library. Press the hotkey (⌃⌥S by default; any combo in Settings → Grab) while a song plays on Spotify, from any app: DJ Library checks whether you already have it (rekordbox's collection plus your folders), adds it to the list and shows a notification, and the Nicotine+ plugin searches it. The list shows every song as waiting, searched, no match, downloading, maybe or in your library, with *Again* (search it again), *Copy* and ✕, plus *Search the N not found again* and *Clear the N you have*. Picks up the existing ~/Music/Scripts/dj_grab list and history. Works on Mac (in DJ Library's window) and Windows.
- **Spotify check** (sidebar): drop an Exportify CSV (or Spotify's YourLibrary.json) to see which songs you have, which maybe, and which are missing. *Grab N ticked* sends the missing ones to Nicotine+; *Make a playlist of the N you have* creates a rekordbox playlist of them on Sync.
- **Settings → Grab**: the hotkey, your download folder, more folders that count as “have it”, whether rekordbox's collection counts, the Nicotine+ incomplete folder, and all the plugin's rules (auto-download, formats, lowest MP3 bitrate, smallest file, wait time, free slots only, closing finished tabs, jumping to new tabs, time between searches). *Install / update* puts the DJ Grab plugin into Nicotine+ (the old one is backed up).
- The first-launch setup also asks for the download folder and installs the Nicotine+ plugin.
- **Download it, no Python needed**: each release now has a Mac app (Apple Silicon) and a Windows app with everything built in, made by GitHub Actions. The downloaded app keeps your settings in Application Support / %APPDATA%, shows **Update to …** in the sidebar when a newer release is out, and opening it a second time just brings up the window. Your git copy keeps working (and updating) as before.

## 1.30.0 (Dec 20, 2026)
- **▲ Drop markers** on the waveform: every drop DJ Library found gets a ▲ along the bottom. Hover shows “Drop · bar 92 · 2:53”; click it for a menu to put cue A–D exactly there (or play from it).
- **Cues snap to the bar**, and to the start of a phrase (every 8 bars, rekordbox's phrases, the drops) when you're within a bar of one, whether you set them at the playhead, from the right-click menu or by dragging. Drag with ⇧ for any bar, ⌥ for any beat. ‹ › nudges still move exactly 1 bar (⇧ 8).
- **Zoom while dragging**: dragging a cue flag shows a close-up of ±8 bars above the waveform, every bar numbered, phrase starts and drops brighter.
- **Bar lines** every 8 bars on the waveform, brighter every 32. Hovering shows the bar number, as before.
- **Jump by phrase**: ⇧→ / ⇧← move the playhead to the next / previous phrase start (or drop), so you can skip through, hear the drop, and set the cue on it. ← / → (16 bars) now land on beat 1 of a bar.
- Suggested cues: a big drop late in the track no longer pushes everything to the end. B can come from an earlier drop with a shorter breakdown (or one 16–32 bars before the big drop), so A–D spread across the track. Two suggested cues never land on top of each other: when drop B is already (about) 32 bars before the big drop, C is left out.
- Genre lookup: in DJ Library's own window, Beatport is now looked up by a hidden browser tab (the same engine as Safari), so Beatport's bot check sees a normal visit instead of blocking the app (the “HTTP 403 Forbidden” error). The window rebuilds itself once on the next launch. If Beatport ever asks you to prove you're human, the panel shows **Open Beatport**: tick the box, close that window, ↻. Beatport's heading has a ↗ to open the same search on beatport.com. In the Chrome fallback the app asks Beatport directly, as before.

## 1.29.0 (Dec 20, 2026)
- Genre lookup: each Beatport match also shows its record label (dashed button). Click it to add the label's name to the comment as a word (e.g. “Groove Disorder”); click again to take it out.
- Genre lookup shows only results that are your track: same artist and same title on Beatport (the matching mix first), same artist on Discogs, up to 3 each. Everything else Beatport or Discogs found is behind “Show N other results”. A mix name that's already in the title isn't repeated.

## 1.28.0 (Dec 20, 2026)
- **Genre lookup** (🔍 next to the genre, or its shortcut): asks Beatport and Discogs at the same time and shows the top matches from each in the panel: title / mix, artists, label, year, BPM (Beatport) or format and country (Discogs), with a ↗ link to the page. Click any genre or style to set it; the one the track already has is green. Discogs needs your personal token once (discogs.com → Settings → Developers → Generate new token; paste it in the panel). Only runs when you click 🔍; results are kept while the app is open. “Search Google ↗” is still there as a fallback.
- Clean up words / genres, All list: each entry is one tidy line (long links are cut off with …; hover for the full text and track count), click a word to tick it, and rename ✎ / remove ✕ show on hover instead of crowding every row. Ticked rows are highlighted.
- **Tick all** (everything shown, so filter first to tick a subset) and **Tick websites & links** (links, sites and “Visit … / Download from …” notes) — then **Remove N ticked** clears them from every track in one go.
- Smarter “likely typo” suggestions: numbers must match and each word must start with the same letter, so Energy 6 / Energy 8, Pumping / Bumping, Afro House / Euro House and Hard House / Warehouse are no longer suggested as the same thing.
- **Artist column** next to Track: click to sort by artist (then title), right-click to filter (“artist contains”). Track now sorts and filters by title only. In the compact window the artist goes back under the title.

## 1.27.0 (Dec 16, 2026)
- Clean up words / genres: the All list reads down each column (A, B, C… down the first column, then the next), not across rows.
- Tick several words or genres and **Remove N ticked** takes them all off every track in one go (genres leave those tracks with no genre). Confirms first; ⌘Z undoes.

## 1.26.0 (Dec 16, 2026)
- Clean up words / genres: sort the All list by **Most used** or **A–Z**, so similar ones (Dub, Dub Techno, Dubby) sit side by side for ticking. Your choice is remembered.
- **Clean up genres** (sidebar, under Clean up words): finds genres that are the same thing written differently — capitals, dashes, slashes, “&” vs “and”, word order (“Techno / Dub Techno” = “Dub Techno/Techno”), singular/plural, and likely typos (those start unticked so you check them). Pick the genre to keep and merge one group or all ticked groups. Below that, every genre with its track count: tick several and merge them into one (e.g. Tech House + Tech-House + tech house → Tech House), rename, or remove. Pending until Sync; ⌘Z undoes.

## 1.25.0 (Dec 15, 2026)
- The “BPM / Key” button is now called **Filters**, and its File row is now **Quality** (MP3 320 / MP3 under 320 / Not MP3). The button shows what's on, e.g. “120–128 · MP3 320”.
- Filters on / off is now a clear switch (green when on), with an amber “Filters are off · showing everything” note when off. Picking or changing any filter turns this view's filters back on, so a filter you just set never silently does nothing.
- Playlists and folders: right-click one in the sidebar for **Rename…**, **Move to folder…** (or the top level), **Delete…**, **New playlist** / **New folder** inside or next to it, and Open. Right-click “Playlists” or “+ New playlist” for a new playlist or folder at the top level. Deleting a playlist or folder never touches the tracks; they stay in your collection. Like every other change these wait for Sync (renamed or moved ones show an orange •, new ones “new”), show up in the Sync window, and ⌘Z undoes them.
- Playlist picker shows each playlist's folder in grey before its name ("Gigs › 2025 › sunrise"), so same-named playlists are easy to tell apart. You can also search by folder: "gigs sun" finds sunrise inside Gigs.
- Clean up words → All words: tick words to merge them into one. A bar shows the ticked words; pick the one to keep (it starts on the most-used) and **Merge into “Dub”**. Ticks stay while you change the filter, so you can gather words from several searches. Tracks that already had the kept word don't get it twice.
- Clean up words keeps your place in the list after a merge, rename, remove or tick instead of jumping back to the top. ⌘Z now also works while the window is open.

## 1.24.0 (Dec 14, 2026)
- Multi-select: a checkbox on every row (shows on hover, or always once more than one track is selected). Click it to tick or untick without losing the rest; shift-click a checkbox to tick everything between. The header checkbox and **⌘A** select every track in the list (⌘A in a text box still selects the text). Shift-click and ⌘-click on rows work as before.
- Bulk bar: with more than one track selected, a bar above the list shows how many and gives **Add to playlist…**, **Remove from “this playlist”**, **Set genre…**, **Delete…**, **Revert changes** and **Clear selection**. Mood, energy, stars and words in the panel already apply to every selected track. ⌘Z undoes a bulk change in one step.

## 1.23.0 (Dec 14, 2026)
- Duplicate box: **Compare details** shows every copy side by side (title, artist, length, BPM, key, kbps or format, size, added, genre, mood, stars, cues, playlists, comment, folder, file name), with the differences in white. It also says why copies were called different versions ("lengths differ by 18 s"), and you can overrule it: **They're the same song** makes Merge & remove available, **They're different versions** does the opposite, **Undo my call** goes back to the automatic call. Your calls are saved.

## 1.22.0 (Dec 14, 2026)
- Back and forward: ‹ › next to the list title, ⌘[ / ⌘], or your mouse's back/forward buttons. Back takes you to the view you were in with its filters exactly as they were, the same search and sort, the same track, and the same scroll position.
- Each view keeps its own filters: Collection, Untagged, every playlist and so on. Opening a playlist shows everything in it; set filters there and they're kept for that playlist. Still saved between sessions.
- Filters on / off: one click (left of the chips) turns this view's filters off for now; click again to bring them back.
- A filter that can't apply in a view (Playlists inside a playlist, Added inside Recently added, Stars inside a stars view) is set aside there, shown greyed "not used here".
- When filters hide everything: "No tracks to show · N hidden by this view's filters · Show them".
- Add a word: words that are also a genre name (Ambient, Indie…) are suggested as soon as you start typing them, instead of only after you've typed the whole word.
- Playlist and genre search is looser: capitals, underscores, dashes, dots and brackets don't matter and words can be in any order, so "tech house" finds "Tech_House" and "techno peak" finds "Techno (Peak Time / Driving)". "+ New playlist" / "+ New genre" only appears when nothing like it exists.
- Duplicate box: click another copy to open it in the panel (even if it isn't in the list you're viewing); "← Back to …" at the top of the panel takes you back to the track you were on, at the same spot in the list. ▶ plays any copy so you can compare. Each copy shows title, artist, length, kbps (or format), genre and what it has; the title no longer gets squeezed out.

## 1.21.0 (Dec 14, 2026)
- Right-click a column header to filter by it: Track (title or artist contains), Genre, BPM, Key, Stars, Added (last N days), Playlists (in none / in at least one), Comment (contains, or empty). Click Playlists to filter too. Filters are still on next time you open the app. Active filters show as chips above the list, each with ×, plus Clear all; filtered columns get a dot.
- File quality: the tag panel shows an MP3's kbps next to BPM (amber when it's under 320), or the format (WAV, FLAC, AIFF, M4A…) when it isn't an MP3. The BPM / Key filter has a File row: MP3 320, MP3 under 320, or Not MP3.

## 1.20.0 (Nov 24, 2026)
- Sync to rekordbox: the Write N changes button is also at the top, so you don't have to scroll past a long list.
- In a playlist, taking the selected track out of it from the tag panel (playlist buttons or × in "In:") keeps it on screen, dimmed and marked "removed from this playlist", until you move to another track. ⌫ and right-click "Remove from…" still jump to the next track.
- Double-click the track name in the player to open the playing track in the tag panel.
- Clean up words (sidebar): finds comment words that look like the same thing (capitals, spaces, dashes, singular/plural, likely typos), you pick the spelling to keep and merge it on every track. Likely typos start unticked so you check them first. Also a list of every word with Rename and Remove (everywhere). Pending until Sync, undoable.
- The highlighted choice in pickers (Add a word, genre, playlists, menus) is much easier to see.
- Settings: changes are a draft until you click Save changes; Cancel (or Esc / clicking outside) asks before throwing them away.
- Giving a shortcut a key that's already used asks first ("1 is already used by Mood: Romantic…"). An action left without a key is marked red with !.
- Auto-play button is icon-only.
- Cues anywhere: while a track plays, clicking a cue button sets that cue at the playhead, even when it shows a suggestion (not playing: clicking a suggestion previews it). Drag any cue flag on the waveform to move it (snaps to the beat).
- ‹ › on every cue (real or suggested, A–D): 1 bar per click, ⇧-click 8 bars (stops at a drop). Bigger, always-visible arrows.
- Find missing files (Missing files view): searches ~/Music and every plugged-in drive for each missing track's file by name; same name + size is ticked, same name with a different size is offered to check, the rest are listed as not found. On Sync the new location goes into rekordbox (database and analysis files), so the track is found there too, keeping its cues, playlists and tags. It plays from the new spot right away.
- The first relink is a one-track test: after Sync, check it in rekordbox and confirm; then it relinks everything you tick.

## 1.19.0 (Nov 23, 2026)
- ‹ › on suggested B and D move 8 bars per click anywhere in the track (a detected drop on the way is a stop), instead of only jumping between detected drops.
- Comment: new first row "On track" always shows every word in the track's comment (including genre names and hidden words), click to remove. Top / Genre / Recent only suggest words the track doesn't have. Note collapses to "+ note" unless the track has one.
- Suggested cues now also show on tracks that already have some cues: only the missing letters, fitted around yours (A set → B = the first drop after it; B set → A 32 bars before; D = the big drop after B; C 32 bars before D). Your cues are never moved, and a suggestion that would break A ≤ B ≤ C ≤ D is left out. ‹ ›, the ✓ buttons and "start at cue B" use them too.

## 1.18.0 (Nov 23, 2026)
- Duplicates: groups split into same file / same track (real duplicates) and other version (left alone). The best copy (most cues, playlists, tags, plays; missing files never win) is starred; "Keep this one" overrides. "Merge & remove" / "Clean up N groups…" (with review): the keeper takes the others' playlists (in the exact spot the removed copy had, so set order is kept), cues (if it has none), comment words, mood and stars, and the others are deleted on Sync.
- Delete song (right-click): removed from rekordbox with its playlist entries and cues on Sync, file moved to the Trash (recoverable). Pending until Sync, undoable.
- tools/rbdupe.py: one-time test that removing a track from rekordbox works on your library (check / remove / undo).
- Docs: README rewritten as an install guide; full user manual in docs/GUIDE.md (every panel, tagging, Tag mode, cues, syncing, settings, all shortcuts, troubleshooting, restoring a backup).
- ✓ to the right of the cue buttons keeps all suggested cues in one click (greyed out when there are none). ⌘Z undoes.
- Fix: a word you add with C that's also a genre name (e.g. "Indie") now shows on the track and in Recent. Genre-name hiding only applies to the Top and Genre suggestion rows; your own hidden-words list still hides everywhere.

## 1.17.0 (Nov 23, 2026)
- Smarter suggested cues: D = the big drop (strongest drop after the biggest breakdown), C 32 bars before; B = the strongest earlier drop (or the first real one), A 32 bars before. An intro kicking in no longer counts as a drop.
- ‹ › on the suggested B and D buttons step to the previous / next drop the app found; A and C follow, 32 bars before.
- Settings → Playback → Suggested cues: Smart · strongest B / Smart · first B / Classic, plus "Check against your own cues": compares each rule with the B and D cues you set yourself (up to 400 tracks, read-only) and offers the best one.

## 1.16.0 (Nov 23, 2026)
- C adds a comment word: type it, Enter applies it to the selected tracks (your existing spelling if it's already a word) and it shows up as a suggestion from then on. ↑↓ picks one of your words instead. The Add a word box in the panel is gone.
- G changes the genre (opens the genre picker for the selection). Showing the sidebar in the small window moved to ⇧G.
- Comment note has no key by default; give it one in Settings.

## 1.15.1 (Nov 23, 2026)
- Cue buttons show suggested cues too (dashed, with the time): click plays from it, ✓ on hover keeps it as a real cue. Each letter keeps its suggestion until it has a real cue.
- Tag mode button moved to the top bar.

## 1.15.0 (Nov 23, 2026)
- Tag mode (button in the player, ⇧T): once a track has a mood, stars and at least one comment word, it moves to the next track and plays it (waits 1.5 s after a word in case you add another).
- New tracks start at cue B (your rekordbox cue, else the suggested one, else the beginning). Change it in Settings → Playback (Beginning / Cue A / Cue B). Clicking the waveform or a cue still goes where you click.
- Batch genre: with several tracks selected, double-click "Genre" in the panel or right-click → Set genre….
- Added column (sortable) and a Recently added view (last 30 days, changeable in Settings).
- Missing files view; tracks on a drive that isn't plugged in show as one "isn't connected" note instead.
- Duplicates view: same artist + title (ignoring capitals, feat. and "(Original Mix)"-style suffixes), labelled "same file twice" or "other version".
- Volume slider in the player (− / =).
- BPM / Key filter next to the genre search: BPM range, ±3% / ±6% around the playing track, Camelot keys, "Mixes with playing track".

## 1.14.0 (Nov 23, 2026)
- Right-click a track (or a selection): Remove from the playlist you're viewing, Add to playlist…, Remove from playlist (with "2 of 5" counts for a selection), Show in Finder, Copy "Artist – Title", Google the genre, Revert unsynced changes.
- ⌫ / Delete removes the selected tracks from the playlist you're viewing (like rekordbox).
- "In:" list: hover a playlist for a × that removes the track from it.
- In a playlist, removed tracks leave the list right away; ⌘Z brings them back. Revert can be undone too.

## 1.13.0 (Nov 23, 2026)
- Cue buttons A B C D in the player, above the 16-bar buttons. Set: shows the time (green = in rekordbox, white = not synced yet); click plays from it, × (on hover) removes it. Empty: greyed out; click sets it at the playhead (snapped to the beat).
- Auto-play button is labelled "Auto-play" with a clearer icon.
- Comment words: words that are exactly one of your genre names are no longer suggested, and 320kbps is hidden (your comments keep them). New "Comment words" section in Settings: turn the Top / Genre / Recent rows on or off, genre-name hiding on or off (shows what it's catching), and your own hidden-words list.

## 1.12.0 (Nov 23, 2026)
- Comment words in rows: Top (your most used), Genre (most used on this genre; an obscure genre borrows from the closest one by name), Recent (words you added last). Each row is one line, as many words as fit, no repeats. Words already on the track that aren't shown get a Track row.
- Playlists 2 x 2: last 2 playlists you used (A S), then 2 best guesses from genre, mood and stars (F V; hover for why). "Any playlist" (P) moved to the section header.
- "In:" playlists are links: click to open that playlist, the track stays selected.

## 1.11.1 (Nov 23, 2026)
- Comment → Add a word searches every word already in your comments (most used first, with counts). Enter picks the existing spelling, so "trippy" adds your "Trippy". A new word is only added from "+ New word". Focus stays in the box so you can add several.

## 1.11.0 (Nov 23, 2026)
- Set hot cues anywhere: right-click the waveform → Set / Move cue A–D here, or Remove. Or ⌥A–⌥D at the playhead. Snaps to the nearest beat. Pending until Sync, then written into rekordbox (moves an existing cue in place; new ones copy the format of a cue rekordbox made). Undo works.
- Suggested A–D only show when the track has no hot cues in rekordbox and you haven't set any. Right-click → "Add suggested A–D" to take them.
- Cues group in Settings (set / jump / add suggested).
- 🔍 button in the track info: Googles "title artist genre" (drops "(Original Mix)" style suffixes).

## 1.10.1 (Nov 23, 2026)
- Tighter tag panel: removed playlist suggestions, the "comment written to rekordbox" preview, and the Cues section (cues still show on the waveform).

## 1.10.0 (Nov 23, 2026)
- Genre filter is now a search box with multi-select: click it for the list, type to narrow it, click or Enter to tick as many genres as you want (picked ones float to the top). × clears. Works on top of any view.

## 1.9.1 (Nov 23, 2026)
- Playlists back above Comment.
- Playlist buttons are a strict 2-column grid: same size cells, long names cut off (full name on hover), "Any playlist" is a regular cell.

## 1.9.0 (Nov 23, 2026)
- Its own Mac window: shows as "DJ Library" in the Dock and Cmd+Tab (it was a Chrome window). Built once on your Mac with Apple's Swift compiler the first time you open it, about 30 seconds. Remembers its size and position. Closing the window or Cmd+Q quits. Falls back to Chrome if it can't be built (or if `data/use-chrome` exists).
- Tag panel: Comment now comes before Playlists. Playlists are a 2-column grid. Energy is just the stars (the label shows on hover).
- Hovering a mood shows its full description.
- The tag panel scrolls back to the top when the track changes (like when the next song starts).
- New playlist, reset shortcuts and discard use in-app dialogs instead of browser popups.

## 1.8.0 (Nov 23, 2026)
- Genre filter next to the list title (with counts). Works on top of any view: Collection, a playlist, a mood, a search.
- Edit title, artist and genre: double-click them in the tag panel. Genre picks from your existing genres first; "+ New genre" only if you type one that doesn't exist. Undo (⌘Z) works.
- Sync writes them into rekordbox (reusing existing artists and genres, matching regardless of capitals) and into the MP3 tags (TIT2, TPE1, TCON).

## 1.7.1 (Nov 23, 2026)
- Compact view: ☰ (or G) slides the sidebar out over the list. Picking a playlist, Esc, or clicking outside closes it.
- Fix: the list title no longer shows the shortcut letter ("QThe Vault").

## 1.7.0 (Nov 23, 2026)
- Compact view: make the window narrow (under ~860px) and the list shrinks to 3 tracks on top, with tagging filling the rest. Made for listening while doing something else.
- Tag panel order is now Mood, Energy, Playlists, Comment, Cues.
- The playlist picker (P) lists the 2 playlists you added to most recently at the top.

## 1.6.0 (Nov 23, 2026)
- Settings (⚙ in the top bar): change any keyboard shortcut, give an action several keys, or remove one. A key does one thing, so taking a key moves it from whatever had it. Reset one or all.
- Your own shortcuts: add/remove a specific playlist, toggle a comment word, set mood + stars in one press, jump to cue A–D.
- Key hints on the tag panel follow your bindings.

## 1.5.0 (Nov 23, 2026)
- Auto-play: the next track starts when one ends, following the list on screen (playlist, search, filter). Toggle with the button or L.
- Shuffle over the list on screen, no repeats until every track has played. Toggle with the button or X.
- Next / previous buttons (N / B). The selection follows playback unless you clicked away to tag another track.

## 1.4.1 (Nov 23, 2026)
- When a track won't play, the app now says why: macOS blocking access to the drive (with where to allow it), drive not connected, or file missing.
- Launcher log now includes the app's own output.

## 1.4.0 (Nov 23, 2026)
- Playlist suggestions in the tag panel: up to 3 playlists where you usually put tracks of the same genre (strongest signal), mood and stars, with the reason shown. Playlists that hold a bit of everything are left out.

## 1.3.0 (Nov 23, 2026)
- Suggested hot cues A–D on tracks with no cues: B = drop 1, A = 32 bars before; D = drop 2, C = 32 bars before. Drops come from rekordbox's phrase analysis, falling back to energy jumps. Shown on the waveform and in the tag panel (preview only).
- Waveform colors match rekordbox's RGB mode.
- Mac app: `DJ Library.app` launcher with auto-update from GitHub; Quit button.
- `tools/rbcues.py`: one-track test for writing hot cues into rekordbox (passed).

## 1.2.0 (Nov 23, 2026)
- Waveform in the player from rekordbox's own analysis: 16-bar lines, phrase strip, existing cues, click to play from a point.

## 1.1.0 (Nov 23, 2026)
- Double-click plays a track.
- Playlists column: hover shows every playlist with its folder path.
- Sidebar sections and playlist folders collapse (remembered).
- Tag panel: last 3 playlists added on keys A S D.

## 1.0.0 (Nov 23, 2026)
- Library view, mood colors (Romantic, Aggro, Groovy, Poppy, Organic, Fresh, Moody, Dark), 1/3/5 stars, playlists, comment chips, keyboard tagging, undo.
- Sync to rekordbox: preview, conflict choice, backup of master.db before every write, mirror into MP3 tags.
