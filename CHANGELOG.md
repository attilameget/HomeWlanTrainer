# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.6.0] - 2026-12-06

**Zwift Click intensity control, and grade that stays through ERG.**

### Fixed

- Incline changes are sent again after every target-power write, so ERG mode does not drop the grade. On a real KICKR, speed, distance, and elevation follow that grade even though the trainer's own ERG speed stays flat
- The macOS app bundle version matches the release. Finder Get Info was still showing an older stamp

### Added

- Official Zwift Click on macOS and Windows: Settings Discover / Connect / Disconnect and autoconnect. **+** and **−** step workout intensity by 5% (FR-42)
- Saved rides table shows distance and elevation from the FIT file

## [1.5.3] - 2026-12-05

**Saved rides column alignment and power-profile sketches.**

### Fixed

- Saved rides column headers line up with date, time, length, and average watts. The Download / Delete cell stays a table cell so the grid is shared with the header row

### Added

- Saved rides table includes a power-profile sketch for each ride, drawn from downsampled FIT record power (`profile` on `GET /api/rides`)

## [1.5.2] - 2026-11-22

**Finished-ride handoff and reconnect hardening.**

### Fixed

- Ride screen no longer stays open as a frozen zombie when the host reaches **Finished** (Skip on the last stage, natural finish, or remote stop); summary handoff returns to Home and ride controls disable when the session is inactive
- Metrics-loop exit or control-point failures during reconnect recovery no longer leave the workout clock stuck in **Reconnecting** while the trainer TCP link is still up; DirCon disconnect wakes blocked metrics waiters

## [1.5.1] - 2026-11-22

**Ride clock recovery when the trainer link stays up.**

### Fixed

- Ride clock and live metrics could freeze in **Reconnecting** after a failed ERG target write even when the trainer TCP link was still up. Transient send failures no longer stick the session there; mid-ride Connect / Resume restores the clock and metrics loop

## [1.5.0] - 2026-10-31

**Incline control, richer ride stats, and clearer training-plan preferences.**

### Added

- Trainer incline / grade control (FTMS), default **0%**. Settings field plus ride ±0.5% buttons; value is persisted and re-sent on start, resume, and reconnect
- Workout summary shows **estimated kcal** from work (avg W × elapsed / 1000)
- Workout summary shows **distance** (FTMS Total Distance when present, otherwise integrated from speed) and **ascent** estimated from incline × distance; saved FIT session/lap distance (and ascent when > 0)
- Ride screen shows live **Distance**, **Elevation**, **Speed**, and **Energy (kcal)** beside the combined Target/Actual power card
- Plan form: optional **Long ride day** and **Long run day** (Any or Mon–Sun; cannot be rest days; same day allowed as a double); persisted with other `plan_*` preferences

### Changed

- Ride layout: HR at top; Target and Actual in one card; compact labeled **Intensity** and **Incline** adjusters side by side (session controls are Pause / Skip / Prev / Stop)
- Emulator virtual **speed** falls as incline rises (and rises slightly on descent) so the ride Speed readout tracks grade
- Training plan bike weeks enforce a mix of **Z2**, **intervals**, and **threshold** (tempo) — not all-tempo — in Claude validation and the rules fallback; long sessions pin to preferred weekdays when set

### Fixed

- Ride **Total** went blank when a later stage was open-ended (typical Garmin cooldown). It now shows the remaining timed stages, and **∞** only when nothing timed is left

## [1.4.0] - 2026-10-16

**The ride chart shows the next 10 minutes from the start.**

### Added

- **Windows 11 port:** tray agent (`--windows-agent`) with Open UI, Reload, Copy phone URL, Open at Login (Startup folder), and Quit; Edge WebView2 window via pywebview (browser fallback); portable zip build scripts under `deploy/windows/`
- GitHub Actions **Windows zip** workflow (`.github/workflows/windows-zip.yml`) builds `steadyGrind-<version>-windows.zip` on `windows-latest`
- `dist/previous-builds/1.3.6/steadyGrind-1.3.6-windows.zip` portable installer (tray agent + WebView2)
- BLE heart-rate strap support on Windows (bleak/WinRT), matching macOS Settings → Heart rate
- Host sleep guard on Windows (`SetThreadExecutionState`) while a workout session is active
- **Open backup folder** works in File Explorer on Windows (and Finder on macOS)

### Changed

- Spec and README cover macOS and Windows 11 as target platforms (FR-40)
- Backup help copy is host-neutral (“this computer” / Open backup folder)
- During a structured ride the chart starts at 0 and grows the past until 10 minutes are visible, while the next 10 minutes stay on the right. Workout length on Home and the ride total is the parsed stage sum, shown in hours and minutes

### Fixed

- A structured ride whose workout id could not be reloaded stayed on the power-only chart. The ride screen now uses the stages already loaded in the session, so the next 10 minutes of structure still appear

## [1.3.6] - 2026-10-11

**The plan list starts at today.**

### Changed

- The plan calendar hides yesterday and earlier. Today’s rows are highlighted, and a line above the list names today’s sessions or the next one

## [1.3.5] - 2026-10-11

**Rounded splash, chart countdown, and a Riding status.**

### Changed

- The startup splash has rounded corners
- The stage countdown covers only the structure chart, and the digits use a yellow-to-red pastel
- The header status chip says **Riding** while a session is underway, so it is not read as the run sport

## [1.3.4] - 2026-10-10

**Plan hours, session counts, and rest days stay saved.**

### Fixed

- Plan hours, session counts, and rest days stay saved. Quitting before the Plan form has loaded no longer writes the factory values over them, and an active plan refills the form when that overwrite already happened

## [1.3.3] - 2026-10-10

**Startup splash, and a 1-2-3 cue before the next stage.**

### Added

- A small splash (app icon, name, “Looking for the trainer…”) shows while the trainer search holds the first window
- During a structured ride, a transparent overlay counts 1, then 2, then 3 in the last 3 seconds before the next stage

## [1.3.2] - 2026-10-10

**macOS only, and the package name is steadyGrind.**

### Changed

- The program, command, and Python package are **steadyGrind** (`steadygrind`). A data folder saved under the previous name is moved across, including settings, rides, the plan, and backups
- macOS is the only install target

### Added

- README **Why?** explains the Wi-Fi trainer control, Garmin recording, and AI duathlon plans

## [1.3.1] - 2026-10-10

**Library sketches, and closing the window quits the app.**

### Added

- Home **Library** has a Structure column: a small pale sketch of each workout’s stages

### Fixed

- Closing the macOS window with the red button quits the app, so it leaves the Dock. A full-screen window still leaves that desktop first

## [1.3.0] - 2026-10-10

**Settings backup and restore.**

### Added

- Settings **Backup**: save a timestamped local file (FTP, trainer preferences, plan form, active training plan), pick one from a dropdown, and restore it. A collapsed panel explains why and how. Open the folder in Finder on macOS. The Claude API key, Garmin login, and saved rides stay out of the file

## [1.2.1] - 2026-10-10

**Start-button names, and closing a full-screen window returns to the previous desktop.**

### Fixed

- Closing the macOS window while it is full screen leaves that desktop first, so the Mac returns to the previous desktop instead of a black space

### Changed

- Workout preview button is **Start Riding**
- Home manual button is **Start Manual Ride**
- Current macOS installer is `dist/latest/`; older builds are `dist/previous-builds/<version>/`

## [1.2.0] - 2026-10-10

**macOS window and a longer look ahead on structured rides.**

### Added

- Header shows the app icon as a 28px mark to the left of **steadyGrind** (same mark on every screen; also the page icon)
- macOS **app window** (FR-38): **Open UI** shows steadyGrind in a system WebKit window (no browser toolbar). Same-host pages stay in the window; other links open in the default browser; FIT files save to Downloads; alerts and confirms are native dialogs. Closing the window hides it and leaves the ride running. After the window has been shown, the Dock icon stays until Quit. Open at Login still does not open the window
- macOS dev launch (`./deploy/macos/run.sh`) opens that same window from the source tree. Running it again stops the steadyGrind already on port 8080 and loads a fresh page (empty WebKit cache). **View → Reload** does the same refresh without quitting
- macOS **menu-bar agent** (`steadygrind --macos-agent`): Open UI, Copy phone URL, Open at Login, Quit — replaces the Quit dialog; branded **AppIcon** in the DMG app bundle

### Fixed

- macOS DMG Finder layout mounts the image at `/Volumes/<volume name>` so the drag-to-Applications window can be written

### Changed

- Connected states use a pastel green: trainer chip, Garmin logged-in line, trainer and heart-rate status, and the ride HR value while a strap is connected. The engine chip uses the same green while the ride is **Running**
- Structured ride chart looks **10 minutes ahead** (−2m…+10m) so the next block is visible before it reaches the now line
- macOS DMG opens a drag-to-Applications Finder window: background arrow, and fixed positions for steadyGrind, Applications, and Read Me (`deploy/macos/build_dmg.sh`)
- README keeps a full **What's new** section immediately above Screenshots; `publish_dmg.sh` / macOS DMG CI publish the versioned GitHub Release as **Latest** so the repo page right-rail matches the current DMG
- README screenshots refreshed at half resolution (1280×800) and include Plan / Claude training stills (`plan.png`, `plan-active.png`)
- Packaged macOS app is a menu-bar–only agent (`LSUIElement`) with default **Open at Login** via `com.steadygrind.trainer` LaunchAgent

## [1.1.0] - 2026-10-04

**Plan 1.1.** Rest days, strength sessions, Garmin-load sizing, and coach reasoning — generate only on demand.

Requirements: [specification/SPEC.md](specification/SPEC.md) (FR-33–35, FR-37).

### Added

- Plan **rest-day chips** (Mon–Sun) and **strength days / week** on the generate form; weekly Mon–Sun blocks honor selected rest days (FR-33–35)
- Claude / rules plans use a structured **Garmin load profile** (FTP, 7d/28d bike+run hours & km, typical run distance, recent sessions) with hard week-1 volume caps; run days carry `distance_km` clamped to recent mileage (FR-33)
- **Coach reasoning** on the active plan: goal, why this plan, what to expect after the block (FR-34)

### Changed

- Plan generate form persists bike·run·**strength** days and **rest weekdays**; Clear plan does not erase preferences; startup backfills new `plan_*` keys without dropping legacy keys (FR-35)
- SQLite uses additive `schema_meta` migrations (`CREATE IF NOT EXISTS` / add-column helpers) so upgrades preserve settings, rides, and the active plan
- Plan calendar strength sessions use a Strength sport pill
- **Removed post-ride auto-replan** (former FR-36): plans regenerate only when the rider taps **Generate plan**

### Fixed

- Starting with `KICKR_TRAINER_MODE=simulated` no longer gets overwritten by a prior Real KICKR Settings row, so desk Emulator boots connected instead of failing mDNS with “no trainer found” (FR-24)
- Discover / Apply Real KICKR with no bike on the LAN now points riders to **Emulator (dev)** for desk/cloud use instead of only the Local Network hint (FR-15, FR-24)
- Trainer Discover now **resolves an IPv4 address before connecting** (macOS `dns-sd -G` when needed) and, if mDNS is empty, **probes the LAN for TCP :36866** so a reachable KICKR IP is found even when Bonjour name lookup fails (FR-07)
- Garmin login felt stuck after credentials: Settings no longer waits on Home calendar/library refresh; Home loads workouts in one parallelized request; password login skips a stale-token probe before SSO (FR-01)
- Claude plan sketches that under-count bike/run/strength days or violate rest weekdays are replaced with the on-host rules calendar (generator `rules-fallback`)

## [1.0.0] - 2026-10-04

**LLM-based multi-sport training plan.** Optional Anthropic Claude sketches on Plan; on-host adaptive bike+run weeks with rules fallback; Sync to Garmin.

Requirements: [specification/SPEC.md](specification/SPEC.md) (FR-33–37).

### Added

- **LLM training plan (Claude):** Plan screen can sketch bike+run weeks with Anthropic Claude when an API key is set (default `claude-sonnet-5-5`); rules fallback otherwise (FR-33, FR-35, FR-37)
- **Adaptive multi-sport training plan:** on-host bike+run calendar from FTP, local saved rides, and Garmin activity history; bike days are ERG-playable; run days are guidance; optional Sync to Garmin (FR-33–35)
- **Post-ride week-ahead refresh:** after a saved ride ≥30 min, regenerate the next week starting tomorrow (FR-36)
- Plan **Claude** card: API key + model, setup steps, **Test connection** (`POST /api/plan/claude/test`) + Save

### Changed

- v1.0.0 What's New leads with the **LLM training plan**; release notes stay free of personal weekly day counts
- Plan UI is isolated behind the **Plan** button; Home only gains plan bike rows in **Library** (Source: Plan). No Home proposal strip; Today stays Garmin-only; Claude controls live on the Plan page (FR-35)
- Plan generate form (weeks / hours / bike·run days / goal / notes) is persisted in Settings and restored on Plan open; Preview **Back** from a Plan bike day returns to Plan (FR-35)
- Plan calendar shows a **Weekday** column after Date
- **Removed local Ollama** (install scripts, `ensure_ollama.sh`, Plan Ollama UI). Plan sketches use a user-provided Anthropic API key instead
- Plan goals no longer silently cut run days when bike+run > 6; same-day doubles are used so requested run counts are honored (FR-34)

### Fixed

- Claude Messages requests no longer send `temperature` / `top_p` / `top_k` (rejected by newer models such as `claude-sonnet-5-5`); default model is `claude-sonnet-5-5`
- Requested bike+run day totals above six calendar days were clamped down to one run/week; clamp removed and doubles supported
- Claude plan sketches that under-count bike/run days are replaced with the on-host rules calendar (generator `rules-fallback`); prompt now inlines exact required session counts
- Plan calendar **Date** (and Weekday / Length) cells no longer wrap mid-value
- Plan **Claude** settings live in a collapsed `<details>` panel under Generate (summary shows key status)
- Anthropic API key is never echoed by `GET /api/settings` (only `anthropic_configured`); Clear key control removes it from local Settings

## [0.3.4] - 2026-10-03

**Saved rides as FIT.** Stop a ride to keep a downloadable FIT file on Home.

Requirements: [specification/SPEC.md](specification/SPEC.md) (FR-19).

### Added

- **Saved rides:** Stop writes a FIT activity (Real KICKR and Emulator); Home lists date, time, length, and average watts with Download and Delete (FR-19)

### Changed

- Home vertical spacing is even between Today/Manual, Library, and Saved rides

## [0.3.3] - 2026-10-03

**macOS heart rate.** Connect a Garmin HRM-Pro or other Bluetooth strap from Settings and see bpm on the ride screen.

Requirements: [specification/SPEC.md](specification/SPEC.md) (FR-20).

### Added

- macOS Settings **Heart rate**: Discover / Connect / Disconnect and Autoconnect for a Garmin HRM-Pro or other Bluetooth strap; the ride screen shows bpm (no chart) (FR-20)

## [0.3.2] - 2026-10-03

### Added

- README features Emulator UI screenshots (home, preview, ride, settings)

## [0.3.1] - 2026-10-03

**steadyGrind** product rename, ride structure+power overlay, Garmin record help, and Settings during rides.

Requirements: [specification/SPEC.md](specification/SPEC.md) (FR-30–FR-32).

### Added

- Settings **Record session with Garmin** opens a help modal (ANT+ pairing, watch settings, Strava tips) (FR-30)
- Ride **structure + power overlay**: zone profile under adherence power line (−2m…+8m; Manual stays power-only) (FR-31)
- README screenshot capture skill + Emulator UI stills under `docs/screenshots/`

### Changed

- Product name is **steadyGrind** (macOS app, DMG, dialogs, docs). Python package / CLI remain `steadygrind` for compatibility.

### Fixed

- Opening Settings during a ride no longer snaps back to the ride view on each live tick; Settings back link becomes **Back to ride** while a session is active (FR-32)

## [0.3.0] - 2026-10-02

**steadyGrind** UI theme, ride-flow polish, Autoconnect, and a Playwright e2e harness.

Requirements: [specification/SPEC.md](specification/SPEC.md) (FR-06, FR-18, FR-21–FR-29).

### Added

- **Autoconnect** Settings toggle (persisted): when Real KICKR is offline, rediscover/reconnect ~every 15 s; Disconnect pauses until Connect or Autoconnect is turned on again
- Auto-pause/resume workout clock when the trainer pauses or cadence stops (~3 s); auto-resume when pedaling / trainer restarts (manual Pause still requires Resume)
- In-app stop **Workout summary** dialog: elapsed time, average watts; **Back to workout** / **Back to main screen**
- Start / Start manual disabled when trainer or Emulator is not connected
- Workout preview **power profile chart** (zone-coloured stages, FTP line, tap for duration / target / % FTP / zone)
- Emulator desk API `POST /api/emulator/cadence` to set reported rpm
- **UI E2E harness** under `e2e/` (Playwright + Emulator; not shipped): Manual ERG golden path, trainer chip, connection buttons, timer/cadence, Autoconnect, preview chart
- macOS builds run unit + UI e2e tests before packaging (`deploy/macos/run_pre_dist_tests.sh`)

### Changed

- **UI theme (steadyGrind):** light cool-blue palette, Public Sans, home with Today chart + Manual watt stepper + Library table, connection pills
- Emulator panel only visible on the ride screen when Emulator mode is active
- SPEC stamp 2026-10-02; FR list through FR-29 (Autoconnect, preview chart, e2e)

### Fixed

- Ride timer starts / advances only when cadence is present (no elapsed without pedaling)
- Settings Discover / Connect / Disconnect enablement follows Real KICKR connection state (Discover/Connect disabled in Emulator mode)
- Trainer status chip reflects connected vs off (ok / bad)

## [0.2.0] - 2026-10-02

Desk **Trainer Emulator** for development without a physical KICKR, plus ride UI polish.

### Added

- **Trainer Emulator (dev):** Settings Real KICKR ↔ Emulator hot-swap while idle; works even when the bike is offline
- Emulator ride panel (side-by-side on laptop): sticky Set watts, Pause/Resume, Follow workout, short presets (`quick_stages`, `ramp_up_down`)
- Emulator-only API (`/api/emulator/*`) gated to `SimulatedTrainer`; 404 when DirCon is active
- Unit/API tests for ramp, pause, desk hold, presets, and DirCon gating

### Changed

- Power history chart uses an adherence-colored **line** (with fill) instead of bars
- Simulated trainer always connects at startup when Emulator mode is selected
- DirCon connect during mode switch is timed so offline bikes do not block Emulator ↔ Real switches

### Notes

- Emulator is a Settings “dev” panel — leave mode on Real KICKR for normal riding
- Desk Set watts holds until you change it, run a preset, or press Follow workout

## [0.1.0] - 2026-09-30

First public release of **steadyGrind** — run Garmin Connect cycling workouts on a Wahoo KICKR v6 over Wi‑Fi, with no subscription software.

### Added

- Live Wahoo **Direct Connect** (DirCon) trainer link over Wi‑Fi, with mDNS discovery (`_wahoo-fitness-tnp._tcp`)
- Garmin Connect login (incl. MFA), today’s calendar workout, library browse, and **Garmin Coach** adaptive workouts
- Workout engine: ERG targets, stage timing, pause/resume, skip/previous, ±5 % intensity, manual ERG hold
- Mobile-first web UI: home, preview, ride screen with live power/cadence and pause-aware power chart
- Settings: FTP, Garmin login/logout, trainer discover / connect / **disconnect**
- Screen **Wake Lock** during rides (re-acquires on tab focus / lock release)
- Host sleep guard on macOS (`caffeinate`) while a session is active
- LAN listen on `0.0.0.0:8080` with startup URLs for phone-on-bars use
- **macOS DMG** installer (Apple silicon), published under `dist/<version>/` and as GitHub Release `v0.1.0`

### Changed

- Settings control moved to a compact top-right header button
- Stop ends the session and returns to Home; ride chart pauses the clock while paused

### Notes

- Wake Lock requires a secure context (HTTPS or localhost) on many phones; plain `http://…local` may not keep the screen awake until TLS is added
- Direct Connect is 1:1 — disconnect (or quit) before opening Zwift / the Wahoo app

[Unreleased]: https://github.com/attilameget/HomeWlanTrainer/compare/v1.5.0...HEAD
[1.5.0]: https://github.com/attilameget/HomeWlanTrainer/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/attilameget/HomeWlanTrainer/compare/v1.3.6...v1.4.0
[1.3.6]: https://github.com/attilameget/HomeWlanTrainer/compare/v1.3.5...v1.3.6
[1.3.5]: https://github.com/attilameget/HomeWlanTrainer/compare/v1.3.4...v1.3.5
[1.3.4]: https://github.com/attilameget/HomeWlanTrainer/compare/v1.3.3...v1.3.4
[1.3.3]: https://github.com/attilameget/HomeWlanTrainer/compare/v1.3.2...v1.3.3
[1.3.2]: https://github.com/attilameget/HomeWlanTrainer/compare/v1.3.1...v1.3.2
[1.3.1]: https://github.com/attilameget/HomeWlanTrainer/compare/v1.3.0...v1.3.1
[1.3.0]: https://github.com/attilameget/HomeWlanTrainer/compare/v1.2.1...v1.3.0
[1.2.1]: https://github.com/attilameget/HomeWlanTrainer/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/attilameget/HomeWlanTrainer/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/attilameget/HomeWlanTrainer/releases/tag/v1.1.0
[1.0.0]: https://github.com/attilameget/HomeWlanTrainer/releases/tag/v1.0.0
[0.3.4]: https://github.com/attilameget/HomeWlanTrainer/releases/tag/v0.3.4
[0.3.3]: https://github.com/attilameget/HomeWlanTrainer/releases/tag/v0.3.3
[0.3.2]: https://github.com/attilameget/HomeWlanTrainer/releases/tag/v0.3.2
[0.3.1]: https://github.com/attilameget/HomeWlanTrainer/releases/tag/v0.3.1
[0.3.0]: https://github.com/attilameget/HomeWlanTrainer/releases/tag/v0.3.0
[0.2.0]: https://github.com/attilameget/HomeWlanTrainer/releases/tag/v0.2.0
[0.1.0]: https://github.com/attilameget/HomeWlanTrainer/releases/tag/v0.1.0
