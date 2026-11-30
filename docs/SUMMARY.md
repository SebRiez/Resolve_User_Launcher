# Resolve User Launcher – Summary

As of 30 Nov 2026 · Version 0.2 (+ backup fixes) · tested with DaVinci Resolve Studio 21.2 on macOS

## What it is

Several people work with DaVinci Resolve on the same computer. Each of them should get their own interface
on start: window layout, Media Pool column view, saved column layouts and keyboard mapping. Layout presets
are shared through a common archive.

Resolve offers neither an API for this nor an entry point in the Project Manager. The settings, however, live
in a few files that Resolve reads on start and writes on quit. The launcher is started **instead of** Resolve:
it puts the selected user's files in place, starts Resolve and saves the new state back to the profile after
Resolve quits.

## How it works

- **Pick a profile → "Start Resolve as …".** The launcher checks that Resolve is closed, backs up the current
  settings files and applies the profile.
- **After Resolve quits** it stores window layout, column layouts and keyboard choice in the profile.
  New or changed layout presets: add to the archive, park with the user, or discard.
- **Files involved:** `UI.preset` (window layout and layout presets), `user.data.xml` (column layouts) and
  two lines in `config.user.xml` (active keyboard mapping). Nothing else.
- **Profile storage** local or on a NAS; available as an app for macOS and Windows, plus a command line.

## Advantages

- Every user finds their familiar interface without loading layouts by hand.
- Layout presets are maintained centrally and available to everyone.
- No changes to Resolve itself: no plugins, no scripts inside Resolve, needs no Studio features.
- Projects, databases and media are never touched.
- A crash, or Resolve started without the launcher, is detected; the launcher asks instead of silently overwriting.
- Hand-tested with real Resolve on the Mac (command line and interface), plus 27 automated tests that also
  run on Windows.

## Disadvantages and limits

- **Switching only while Resolve is closed.** Switching users inside the running program or the Project
  Manager is not possible with Resolve's means.
- **Requires discipline:** always start Resolve through the launcher. Otherwise changes end up with the last
  active user (the launcher detects this and asks).
- **Unofficial file format.** A Resolve update may change it. The launcher aborts on an unknown structure
  instead of writing, and warns about a different Resolve version. Repeat the hand tests after updates.
- `UI.preset` also contains a few operating options (e.g. audio scrubbing); these travel with the user.
- Keyboard presets themselves are stored per computer. If a user's preset is missing on a machine, the
  keyboard stays unchanged and the launcher warns.
- Not signed: macOS and Windows warn on first start.

## Protection against data loss

**Covered:**

- Project libraries, databases, `dblist.conf`, `activedb.conf` and licence files are never written.
- Files are written only while Resolve is not running (checked beforehand).
- **Before every start** `UI.preset`, `user.data.xml` and `config.user.xml` are backed up
  (`sicherung/<date>_<time>_vor_start`, the last 20).
- **Before a profile is overwritten** its previous state is backed up
  (`sicherung/profile/<user>/<date>_<time>`, the last 20 per user). *New.*
- **Clean-up deletes only old start backups** – never removed profiles, removed archive presets, profile
  versions or the backup just created. *Fixed: previously removed profiles were counted and could be deleted.*
- Removing a profile or an archive preset moves it into the backup folder instead of deleting it.
- `UI.preset` and `config.user.xml` are written via a temporary file – an interruption leaves the old file intact.
- `UI.preset` is parsed strictly; an unknown or damaged file aborts before anything is overwritten. The
  profile then stays unchanged.

**Remaining risks (low):**

- Restoring an older state is manual: copy files back from `sicherung/`.
- `user.data.xml` is copied directly; an interruption at exactly that moment leaves an incomplete file
  (the start backup still has it).
- NAS: the lock against opening a profile on two computers at once is not watertight if both start at the
  same instant. After a crash the lock remains and must be deleted by hand.
- "Discard" for an unfinished session or a new layout preset really discards (after confirmation).

## Status and open points

- Tested: macOS with Resolve Studio 21.2 (single user).
- Not tested: Windows with real Resolve (guide `docs/handtests/TEST_WINDOWS.md`, German), NAS with several
  computers, collaboration (Project Server / Blackmagic Cloud), behaviour after a Resolve update.
- Recommended before use: run the Windows hand test, decide on storage (local or NAS), repeat the hand tests
  after every Resolve update.
