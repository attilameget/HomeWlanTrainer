# steadyGrind – Software Specification

Version: 2026-12-06 · Author: Attila


> Spec for Cursor. Build in the milestone order of section 12. Target platforms: macOS and Windows 11. Keep this document current whenever behaviour ships. Product name: **steadyGrind**.

## 1. Purpose and scope

**steadyGrind** is a self-hosted desktop app (macOS and Windows 11) that runs Garmin Connect workouts on a Wahoo KICKR v6 over Wi-Fi, with no subscription software. The rider picks a workout (or today's scheduled one), starts it, and follows each stage live. The UI is the steadyGrind window; a phone on the same network uses a browser. A **Trainer Emulator** supports desk development without a physical bike.

**Goals**

- List workouts from the rider's Garmin Connect library and the workout scheduled for today (including Garmin Coach adaptive bike sessions).
- Run a selected workout in ERG mode on the KICKR v6 over Wi-Fi (Wahoo Direct Connect), or in **Manual ERG** with a rider-chosen watt target.
- Show the current stage, target vs. actual power, cadence, heart rate on a Mac, and time remaining in a web UI usable from a phone on the handlebars.
- Keep the Garmin watch or ELEMNT as the recording device, so training load and history stay in Garmin Connect.
- Generate an **on-host adaptive multi-sport training plan** from FTP, local saved rides, and Garmin bike + run history; bike days are ERG-playable; run and **strength (gym)** days are guidance; optional Sync to Garmin for bike/run.
- Allow developers to exercise the full app with the Emulator when no KICKR is available.

**Non-goals (v1)**

- No virtual worlds, maps or video.
- No multi-user support; one rider, one trainer.
- No free-form workout editor; workouts come from Garmin Connect or from the adaptive plan generator (structured templates, not a stage designer).
- No upload of completed activities to Garmin (the watch records the ride). Plan sync may create/schedule **future** workouts on Garmin.
- No third-party cloud LLM APIs unless the rider pastes an **Anthropic API key**. Optional **Claude** may sketch the week; ERG stages still materialize on-host. Rules generator is the fallback.
- Emulator is a **dev** Settings mode, not a product feature for end riders.
- The KICKR does not execute run sessions; run days are never started as ERG rides.

## 2. User stories and main flow

The core flow takes four taps from opening the page to riding: open, pick, start, ride.

**User stories**

- As a rider, I open the web UI on my phone and see today's scheduled Garmin workout at the top, so I can start it with one tap.
- As a rider, I can browse my Garmin workout library and pick any cycling workout instead.
- As a rider, I can start a **Manual ERG** hold with a chosen watt target without loading a Garmin workout.
- As a rider, I see a preview of the workout as a **power profile chart** (zone colours, FTP line) with stage details (duration, target, % FTP, zone) before starting.
- As a rider, I see the trainer connection state and **cannot start** (Manual or structured) until the trainer or Emulator is connected.
- As a rider, I power on the KICKR and the app **autoconnects** when Autoconnect is enabled (default), without needing Discover/Connect each time.
- As a rider, I follow the current stage live: target power, actual power, cadence, stage time left, total time left, next stage, and a pause-aware power history line chart.
- As a rider on a Mac or Windows PC, opening steadyGrind shows the UI in its own window, and I can still open the same ride from my phone's browser.
- As a rider on a Mac or Windows PC, I connect a Garmin HRM-Pro (or another Bluetooth heart-rate strap) in Settings and see heart rate on the ride screen.
- As a rider, I can pause, resume, skip a stage, go back a stage, adjust intensity by ±5 %, or stop.
- As a rider, when I stop I see an **in-app summary** (elapsed time, average watts, estimated kcal, distance, ascent) and can return to the workout or go to Home (not a browser `confirm`).
- As a rider, if the trainer pauses or I stop pedaling (~3 s), the workout **auto-pauses** and freezes the clock; when I resume pedaling / the trainer restarts, the workout **auto-resumes** (manual Pause still requires Resume). The ride timer does **not** start or advance until cadence is present.
- As a rider, I can set my FTP so % FTP targets are converted to watts and preview zones colour correctly.
- As a rider, I can open **Plan**, set weeks / hours / bike / run / strength days, choose rest weekdays, and generate an adaptive multi-sport plan that uses Garmin bike+run history (when logged in) plus local saved rides and FTP. Plans regenerate only when I tap Generate.
- As a dual athlete, I see run days as guidance (distance/time) and bike days as ERG workouts I can Open / Start Riding on the KICKR.
- As a rider, I can optionally **Sync to Garmin** so plan sessions appear on my Connect calendar (bike + run workouts scheduled by date).
- As a rider, I can paste an Anthropic API key on the Plan page so Claude sketches the week; without a key the rules planner is used.
- As a developer, I can switch Settings to **Emulator (dev)** even if the real KICKR is offline, and drive simulated power from a side panel on the ride screen.

**Main flow**

1. Rider powers on the KICKR and the host (Mac or Windows PC); the host discovers the KICKR on the LAN.
2. Double-clicking steadyGrind opens the UI in the app window. A phone on the same network opens `http://<host-name>.local:8080` (or the LAN IP on Windows).
3. Home screen shows **Today's workout** (from the Garmin calendar) and the **Library**.
4. Rider selects a workout and sees the preview (FTP-coloured power profile chart).
5. Rider taps **Start Riding** only when the trainer/Emulator is connected; the app takes FTMS control (or emulator control) and sets the first target.
6. The workout screen follows stages live; the engine sends a new target at every stage change; auto-pause freezes the clock if the trainer/cadence stops.
7. On Stop, an in-app summary shows elapsed time, average power, estimated kcal, distance, and ascent; the rider returns to the workout or to Home.
8. Rider stops recording on the watch/ELEMNT, which syncs to Garmin Connect as usual.

## 3. System architecture

One Python process on the host holds the workout engine. The Mac app window and the phone browser are thin clients, so a phone going to sleep never interrupts the ride.

```mermaid
flowchart LR
    DeskWin["steadyGrind window<br/>macOS WebKit / Win WebView2"] <--> Web
    Browser["Browser<br/>phone on the bars"] <--> Web
    GC["Garmin Connect<br/>workouts, calendar, Coach, activities"] <--> Garmin
    subgraph Host["Mac or Windows 11"]
        Web["Web server<br/>FastAPI: REST + WebSocket"] --> Engine["Workout engine<br/>stages, timing, ramps, ERG targets"]
        Web --> Plan["Adaptive plan<br/>bike + run"]
        Engine --> Garmin["Garmin client<br/>garminconnect"]
        Plan --> Garmin
        Plan --> DB
        Engine --> Link["TrainerLink"]
        Link --> DirCon["DirConTrainer<br/>real KICKR"]
        Link --> Emu["SimulatedTrainer<br/>emulator"]
        Web --> EmuAPI["/api/emulator/*"]
        EmuAPI --> Emu
        Garmin --> DB["SQLite<br/>rides, active plan"]
    end
    DirCon <--> KICKR["KICKR v6<br/>Direct Connect, Wi-Fi"]
    KICKR -- "ANT+ power" --> Watch["Watch or ELEMNT<br/>records the ride"]
```

The engine talks only to `TrainerLink`. Emulator-only controls live on `/api/emulator/*` and never extend DirCon. The watch or ELEMNT only listens to the KICKR's ANT+ power broadcast.

| Layer | Choice |
| --- | --- |
| Language | Python 3.11+, `asyncio` throughout |
| Web | FastAPI + Uvicorn, WebSocket for live data |
| Frontend | Plain HTML + CSS + JS SPA (static assets served by FastAPI); mobile-first dark UI |
| Garmin | `garminconnect` (Coach adaptive workouts via calendar + by-UUID fetch) |
| Trainer | `TrainerLink`: `DirConTrainer` (Direct Connect) and `SimulatedTrainer` (emulator); `zeroconf` for mDNS |
| Heart rate | BLE Heart Rate profile via `bleak` on macOS (CoreBluetooth) and Windows 11 (WinRT); Garmin HRM-Pro and similar |
| Zwift Click | Official Zwift Click over the same `bleak` link (macOS and Windows). `+` / `−` step intensity ±5% |
| Storage | SQLite via repository helper with additive `schema_meta` migrations; settings JSON is merge-written so unknown keys survive upgrades; Garmin tokens as files under the config dir. App data lives under **steadyGrind**. If that folder is empty and the previous `kickr-pi` folder still has the database, the old folder is moved across (settings, rides, plan, backups, Garmin tokens) |
| Service | macOS **menu-bar agent** in `steadyGrind.app` (WebKit + LaunchAgent); Windows 11 **tray agent** (`--windows-agent`, Edge WebView2 + Startup folder); current macOS DMG under `dist/latest/`; Windows portable zip via `deploy/windows/build_zip.ps1`; older builds under `dist/previous-builds/<version>/` |

## 4. Functional requirements

The v1 must-haves are Garmin fetch, workout selection, ERG control over Wi-Fi and the live stage view; everything else can follow.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-01 | Authenticate to Garmin Connect once and persist session tokens on the host; Settings login must surface MFA when required and must not block the UI on post-login library refresh | Must |
| FR-02 | Fetch today's scheduled workout(s) from the Garmin calendar, including Garmin Coach adaptive bike sessions | Must |
| FR-03 | List cycling workouts from the Garmin workout library, with name, duration and sport type | Must |
| FR-04 | Parse a Garmin workout into a flat list of stages, expanding repeat blocks | Must |
| FR-05 | Convert targets (watts, % FTP, power zone) into target watts using the configured FTP | Must |
| FR-06 | Show a workout preview: **power profile chart** (stages as zone-coloured bars over time, FTP reference line); tap a stage for duration, target, % FTP, zone; Coggan colours from settings FTP | Must |
| FR-07 | Discover the KICKR v6 on the LAN via mDNS and connect over Wahoo Direct Connect (TCP); resolve to an IPv4 address before connecting (dns-sd `-G` on macOS when needed); if mDNS yields nothing, probe the local `/24` for TCP port 36866; support disconnect so other apps can take Direct Connect | Must |
| FR-08 | Take FTMS control and set target power (ERG) at every stage change | Must |
| FR-41 | Trainer **incline / grade** control via FTMS Set Target Inclination (default **0%** flat); Settings field and ride ±0.5% buttons; value persisted in settings and re-sent on start / resume / reconnect | Must |
| FR-42 | **Zwift Click** (macOS and Windows): Discover, Connect, and Disconnect an official Zwift Click; Autoconnect to the saved BLE id (Disconnect pauses it). Each press of **+** raises intensity 5% and **−** lowers it 5% (same 50–150% range as the ride Intensity control), including during a workout. The first button snapshot after connect is a baseline and does not change intensity. Disconnect is allowed during a ride | Must |
| FR-09 | Stream live power, cadence and speed from the trainer to the UI at 1 Hz or better | Must |
| FR-10 | Live stage view: current stage, target, actual, time left in stage and in workout, next stage; in the last 3 seconds before the next stage a transparent overlay on the **structure chart** counts **1**, then **2**, then **3** in a yellow-to-red pastel and disappears when that stage starts (off for Manual ERG, the last stage, and while paused); pause-aware power history **line** chart (adherence colours) | Must |
| FR-11 | Controls: start, pause, resume, stop | Must |
| FR-12 | Controls: skip stage, previous stage, intensity ±5 % | Should |
| FR-13 | Ramp stages: interpolate target power every second | Should |
| FR-14 | Handle open-ended / manual ERG stages with UI to change target watts (± buttons / absolute set) | Should |
| FR-15 | Settings page: FTP, Garmin login/logout, Real KICKR vs Emulator mode, discover / connect / disconnect (buttons enabled/disabled from actual connection: Real offline → Discover+Connect; Real connected → Disconnect; Emulator → Discover/Connect disabled), **Autoconnect** toggle for Real KICKR, **Record session with Garmin** help | Must |
| FR-29 | **Autoconnect:** when enabled (default on), periodically discover/connect Real KICKR while offline; manual Disconnect pauses until Connect or Autoconnect re-saved on; Emulator unaffected | Must |
| FR-30 | Settings **Record session with Garmin**: visible heading + button opens a modal with ANT+ power-meter pairing, recommended watch settings, and Strava 0 W gap tips (Forerunner 970 menu names noted) | Must |

| FR-16 | Cache fetched workouts locally so the library works offline | Should |
| FR-17 | Auto-reconnect to the trainer and resume the current target after a drop. Transient FTMS write failures must **not** leave the ride stuck in `reconnecting` with a frozen clock while the TCP link is still up; when the link returns (or Settings → Connect succeeds mid-ride), restart metrics and resume RUNNING. Resume also works from `reconnecting`. If metrics end while TCP is still up, respawn metrics and keep RUNNING. Control-point failures during restore must not keep the clock frozen when the link is up | Must |
| FR-18 | Post-workout / stop summary: elapsed time, average power, **estimated kcal** (work in kJ ≈ kcal from session average power × elapsed), **distance** (trainer Total Distance when reported, else integrated from speed), and **ascent** (estimated from positive incline × distance) in an in-app dialog (Back to workout / Back to main). When the host reaches `finished` while the ride view is open (Skip on last stage, natural finish, or remote stop), show the same summary and return to Home — do not leave a zombie ride screen with frozen timers and live HR | Must |
| FR-19 | **Saved rides:** on Stop (not natural finish), persist the ride as a FIT activity for **both Real KICKR and Emulator** sessions; Home **Saved rides** list shows date, time, length, average watts, distance, elevation, and a **power-profile sketch** (downsampled FIT record power) with Download FIT and Delete only (no detail view). Column headers share a fixed grid with those values. Skip empty rides (&lt; 1 s) | Must |
| FR-20 | Discover, connect, and disconnect a Bluetooth heart-rate strap (Garmin HRM-Pro and other standard BLE HR monitors); Autoconnect to the saved strap (Disconnect pauses it); show bpm on the ride screen. No heart-rate chart | Must |
| FR-21 | **Manual ERG** session from Home without a Garmin workout | Must |
| FR-22 | Disable Start Riding / Start Manual Ride when trainer (or Emulator) is not connected | Must |
| FR-23 | Workout clock advances only while cadence is present (≥ ~5 rpm); auto-pause when trainer reports paused or cadence stays ~0 for ~3 s; auto-resume when pedaling / trainer resumes (manual Pause does not auto-resume) | Must |
| FR-24 | **Trainer Emulator (dev):** `SimulatedTrainer` behind `TrainerLink`; Settings hot-swap Real ↔ Emulator while idle; works if KICKR offline; desk Set watts holds until Follow workout / preset; reported **speed** scales with incline (slower on climbs, slightly faster on descents); process env `KICKR_TRAINER_MODE=simulated` overrides a persisted Real KICKR mode for that launch (implies allow) | Must (dev) |
| FR-25 | Emulator-only REST: `/api/emulator/status|target|preset|pause|resume|cadence|follow` — 404 unless active trainer is `SimulatedTrainer` | Must (dev) |
| FR-26 | Emulator ride-side panel only when Emulator mode is on and the ride view is visible (side-by-side on laptop widths) | Must (dev) |
| FR-27 | Screen Wake Lock during rides; host sleep guard on macOS (`caffeinate`) and Windows 11 (`SetThreadExecutionState`) while a session is active | Should |
| FR-28 | **UI E2E harness (dev):** Playwright + pytest under `e2e/` (not shipped); golden path Manual ERG + Emulator; chip / timer / connection buttons / Autoconnect / **preview chart** / Settings Garmin help / **ride structure panel** / Settings during ride / **saved rides** / **Plan generate + bike Open** / **Skip-finish summary handoff**; update harness when UI/ride-flow changes | Must (dev) |
| FR-31 | Ride **structure + power overlay** (structured workouts): one chart with zone-coloured profile underlay and adherence power line on top. The window always includes the **next 10 minutes**. The past starts at **0** and grows until **10 minutes** are on screen, then slides (−10m · −5m · now · +10m). Upcoming segments are labeled with name and target and scaled to the watts in the window. Vertical **now** marker. Stages fetched once via `GET /api/workouts/{id}`, or from the loaded session (`GET /api/session/workout`) when that id cannot be reloaded. Manual ERG shows power-only (−10 min → now). Home, library, preview, and the ride total use that parsed length in **hours and minutes** | Must |
| FR-32 | During an active ride the rider may open **Settings** (live updates must not force navigation back to Ride); Settings back is **Back to ride** while the session is active | Must |
| FR-33 | **Adaptive training plan:** generate a multi-week multi-sport plan (Mon–Sun weekly blocks) from goals, **FTP**, Garmin bike+run **hours and km** (when logged in), and local rides; prefer **Anthropic Claude** (default `claude-sonnet-5-5`) when an API key is set; otherwise on-host rules. Claude receives a structured recent-load profile (7d / 28d averages, typical run km, recent sessions) and **must** size run `distance_km` near that history; on-host **volume caps** (~+10% week-1 vs recent weekly run km; per-session easy/tempo/long caps) clamp oversized runs. Enforce bike/run/strength day counts, rest weekdays, optional **long ride / long run weekdays**, and a weekly bike intensity mix (**Z2** `endurance`/`long`, **intervals**, **threshold** `tempo` — at most one tempo; rules fallback if violated). Store one active plan in SQLite; regenerate **only** on explicit **Generate plan** | Must |
| FR-34 | Plan **bike** days include ERG stages playable via Preview/Start Riding (`plan-day-…` workout ids); **run** and **strength** days are guidance only (not startable on the trainer); **rest** days on user-selected weekdays; honor session counts (doubles when needed). Avoid stacking hard bike + hard run when possible. After Generate, show **Coach reasoning** (`coaching.goal` / `why` / `expect`): why the plan was built from FTP + recent mileage, and what to expect after the block | Must |
| FR-35 | Plan UI: header **Plan** opens the only planning page (generate / clear / calendar / rest-day chips / **long ride day** + **long run day** selects (Any or Mon–Sun; cannot be rest days; same weekday allowed as a bike+run double) / strength days / coach reasoning / **collapsible** Claude API key + model with setup steps + **Test connection** / Sync to Garmin). The calendar lists today and later only; yesterday and earlier stay hidden. Today’s rows are highlighted, the date reads **Today**, and a line above the list gives today’s sessions (or says it is a rest day and names the next one). Persist generate form fields (`plan_*` including long weekdays) and Claude settings in the SQLite **settings** blob (merge-write; flush on edit debounce, Generate, and page hide). The form is not written until those saved values have loaded, so quitting from Home does not replace them with the factory hours, session counts, and rest days. If that overwrite already happened, opening Plan restores the form from the active plan's goals. Restore them whenever Plan is opened (including after Clear — Clear removes only the active calendar). Opening a bike day from Plan → Preview **Back** returns to Plan (not Home). Home Library lists playable plan bike workouts from today onward (`source: plan`). No Home proposal strip; Today stays Garmin-only | Must |
| FR-37 | **Optional Anthropic key:** Plan page (or `KICKR_ANTHROPIC_API_KEY` / `KICKR_ANTHROPIC_MODEL`) configures Claude; empty key → rules planner only; `POST /api/plan/claude/test` probes the key/model; training load and goals are sent to Anthropic only on Generate or Claude Test | Must |
| FR-39 | **Settings backup:** bottom of Settings has a collapsed **How backup and restore work** panel (why to make a copy, what is included, how to create one, how to restore one), then **Backup**, a dropdown of timestamped local files (newest first), **Restore**, and on macOS/Windows **Open backup folder** (Finder or File Explorer). Each backup is a new file under the app data `backups/` folder (FTP, trainer preferences, heart-rate strap, plan form, Claude model name, and the active training plan). The Claude API key, Garmin login, and saved rides are not in the file. Restore merges those settings (the Claude key already on this computer stays) and replaces the active plan | Must |
| FR-38 | **macOS app window:** the menu-bar agent shows the UI in a steadyGrind window (system WebKit) with no browser toolbar. While the trainer search holds the server, a small splash with rounded corners shows the app icon, **steadyGrind**, and “Looking for the trainer…”, then closes when the main window opens. Open at Login does not show it. A packaged app that is already running opens the main window directly. Pages on `127.0.0.1` / `localhost` stay in that window; other links open in the default browser; FIT downloads save to Downloads; script alerts and confirms are native dialogs. Closing the window quits the app, so it leaves the Dock. Closing it while full screen leaves that desktop first, then quits, so the Mac returns to the previous desktop instead of a black space. After the window has been shown, the Dock icon stays until the window is closed or the rider chooses Quit. **Open at Login** (`--no-browser`) does not show the window. The phone URL is unchanged. If WebKit cannot load, **Open UI** falls back to the default browser. **Dev:** `deploy/macos/run.sh` opens this window from the source tree. Starting it again stops a steadyGrind already listening on port 8080 (source or the login app) and loads the page with an empty cache. **View → Reload** does that same fresh load without quitting | Must (macOS) |
| FR-40 | **Windows 11 tray agent:** `steadygrind --windows-agent` shows a system-tray icon with **Open UI**, **Reload**, **Copy phone URL**, **Open at Login**, and **Quit**. **Open UI** shows a steadyGrind window (Edge WebView2 via pywebview, no browser chrome) when WebView2 is available; otherwise the default browser opens `http://127.0.0.1:8080`. Closing the window leaves the tray agent running. **Open at Login** installs a Startup-folder `.cmd` that launches with `--no-browser` (no window until Open UI). Packaged builds enable Open at Login by default on first successful start. **Dev:** `deploy/windows/run.ps1` (or `run.cmd`) opens the tray agent from the source tree and stops a prior listener on port 8080. Portable zip via `deploy/windows/build_zip.ps1` → `dist/latest/steadyGrind-<version>-windows.zip`; CI workflow `.github/workflows/windows-zip.yml` builds it on `windows-latest` (unit + e2e first). BLE heart rate uses bleak/WinRT. Sleep guard uses `SetThreadExecutionState` while a session is active | Must (Windows) |

Cadence- and heart-rate-based targets from Garmin workouts are shown as guidance only; the trainer runs those stages in resistance mode rather than ERG.

## 5. Garmin integration

Workouts come from Garmin Connect through the unofficial `python-garminconnect` library (built on `garth`), because Garmin offers no official API for individual users. The integration sits behind a `WorkoutSource` interface so an intervals.icu source can replace it if Garmin access breaks.

**Authentication**

- First login in the settings page with Garmin email and password; MFA code supported. Garmin SSO can take up to about a minute; the MFA field appears when Garmin requires a code. After a successful login, Settings updates immediately and Home workouts refresh in the background.
- Only the OAuth tokens are stored (in `~/.steadygrind/garth/`, file mode 600); the password is never persisted.
- Tokens are refreshed automatically; on failure the UI shows a "re-login" banner.

**Data retrieved**

- Today's workout: Garmin calendar for the current month, filtered to today's date and to scheduled workouts with sport type cycling; includes **Garmin Coach** adaptive (`fbtAdaptiveWorkout`) resolved by UUID when needed.
- Library: the workout list, filtered to cycling; today's Coach session is surfaced first as **Today's workout**.
- Workout detail: the workout JSON with its segments and steps.
- **Recent activities (for planning):** last ~28 days of cycling and running activities (duration, sport, optional avg power / distance) used only to size and balance the adaptive plan.
- **Plan sync (optional write):** create workout definitions and schedule them on calendar dates for plan bike and run days (strength/rest stay local).

**Parsing rules**

1. Walk the step tree; expand repeat groups N times into a flat stage list.
2. Map each step to a stage: type (warm-up, interval, recovery, rest, cool-down), duration, target.
3. Duration types: time → seconds; "lap button" → open-ended; distance → converted using a default speed and flagged as approximate.
4. Target types: power in watts → as-is; % FTP → FTP × %; power zone → middle of the zone from the rider's Garmin power zones (fallback midpoints in settings); range → midpoint; no target → free ride (resistance mode).
5. Keep the original step description text to show in the UI.
6. Preview UI maps stage watts to Coggan zones Z1–Z7 as % of configured FTP for table colouring.

**Caching and refresh**

- Library and today's workout are fetched on page load, at most every 10 minutes, and on manual refresh.
- The last successful result is cached in SQLite so the UI works when Garmin is unreachable.

## 6. KICKR v6 Wi-Fi interface (Wahoo Direct Connect)

The host talks to the KICKR v6 over its built-in 2.4 GHz Wi-Fi using Wahoo Direct Connect, which tunnels standard Bluetooth GATT operations over TCP. The same `TrainerLink` interface also gets a BLE implementation (`bleak`) as a fallback.

**Discovery and connection**

- Browse mDNS for `_wahoo-fitness-tnp._tcp` (python `zeroconf`; on macOS also `dns-sd` in parallel).
- **Resolve to IPv4 before connecting** (`getaddrinfo`, and on macOS `dns-sd -G v4` when a `.local` name has no address yet). Hostname-only results are discarded.
- If mDNS finds nothing, **probe the local `/24` for TCP port 36866** and treat open hosts as candidate trainers (IP first).
- Open one TCP connection; Direct Connect is effectively 1:1, so no other app may be connected.
- Discover services and characteristics, then enable notifications on the ones below.
- Allow a manual IP/port override in settings for networks where mDNS is blocked.

**Framing** (per public reverse-engineered implementations; verify against the Berg0162/DirCon project)

- 6-byte header: protocol version, message type, sequence number, response code, payload length (2 bytes, big-endian), then payload.
- Message types used: discover services, discover characteristics, read, write, enable notifications, and unsolicited notification from the trainer.
- UUIDs travel as 16-byte values; characteristic values are the raw BLE payloads.

**FTMS usage**

| Characteristic | UUID | Use |
| --- | --- | --- |
| Fitness Machine Control Point | 0x2AD9 | Write commands, receive indicated responses |
| Indoor Bike Data | 0x2AD2 | Notifications: speed, cadence, power |
| Fitness Machine Status | 0x2ADA | Notifications: control lost, target changed, paused |
| Supported Power Range | 0x2AD8 | Read once: min/max/increment for target clamping |
| Cycling Power Measurement | 0x2A63 | Optional fallback source for power |

| Control Point command | Opcode | Parameter |
| --- | --- | --- |
| Request control | 0x00 | none |
| Reset | 0x01 | none |
| Set target inclination | 0x03 | sint16, 0.1 % grade steps (default 0% / flat) |
| Set target resistance level | 0x04 | uint8, 0.1 % steps (free-ride stages) |
| Set target power | 0x05 | sint16, watts |
| Start or resume | 0x07 | none |
| Stop or pause | 0x08 | 0x01 stop, 0x02 pause |

**Behaviour rules**

- Every control-point write waits for its response indication (timeout 2 s, 2 retries).
- Target power is clamped to the supported power range and only re-sent when it changes by 1 W or more, plus a keep-alive re-send every 10 s.
- Inclination defaults to **0%** (flat). The rider’s preferred grade is stored in settings (`incline_pct`) and sent after control is taken on start / resume / reconnect, and whenever the ride UI or Settings changes it (clamped about −10%…+20%, 0.1% steps). Every target-power write is followed by Set Target Inclination so ERG mode does not clear the grade. On the Emulator, virtual speed is reduced as grade increases (and increased slightly on negative grade). A real KICKR in ERG mode reports a flat speed, so steadyGrind applies that same grade factor to the reported speed (and then to distance and elevation) as soon as the grade changes.
- On TCP drop: reconnect with backoff (1, 2, 4, 8 s, then every 10 s), re-request control, re-send the current target; the workout clock pauses automatically if no data arrives for 5 s.
- Watch or ELEMNT pairs to the KICKR only as an ANT+ power meter, so it never competes for control.

## 7. Workout engine

The engine is a state machine with a 1-second tick that owns the workout clock and is the only sender of trainer targets.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loaded: select / manual
    Loaded --> Running: Start
    Running --> Paused: Pause or trainer/cadence idle
    Paused --> Running: Resume or trainer/cadence resume
    Running --> Reconnecting: connection lost
    Reconnecting --> Running: connection back
    Running --> Finished: last stage or Stop
    Paused --> Finished: Stop
    Reconnecting --> Finished: Stop
    Finished --> Idle: Done
```

The workout clock does not advance in Paused or Reconnecting.

**Tick (every 1 s while Running)**

1. If cadence is below the pedaling threshold (~5 rpm), do **not** advance elapsed time. After `auto_pause_idle_s` (default 3 s) without pedaling, enter Paused (source=`trainer`).
2. When cadence is present, advance stage elapsed time; if the stage is complete, move to the next stage and emit a stage-change event.
3. Compute the target: fixed watts, or for a ramp the linear interpolation between start and end watts.
4. Apply the intensity factor (100 % ± 5 % steps, range 50–150 %) and clamp to the trainer's power range. The Zwift Click uses these same steps.
5. Send the target if it changed by 1 W or more, or the keep-alive interval has passed.
6. Publish the live state to the WebSocket.

**Stage handling**

- ERG stages: set target power (opcode 0x05).
- Free-ride and cadence/HR-target stages: set resistance level from settings (opcode 0x04); show the Garmin target as guidance.
- Open-ended / **Manual ERG**: hold the current watt target; rider may change target from the ride UI anytime.
- Skip and previous: jump to the start of the target stage and send its target immediately.

**Safety and auto-pause rules**

- The workout clock **starts and advances only while cadence is present** (≥ ~5 rpm). Pressing Start Riding with no pedaling leaves elapsed at 0 until the rider pedals.
- If cadence stays below the pedaling threshold for 3 s while Running, **auto-pause** the workout (freeze clock). Message: waiting for pedaling. When cadence returns (≥ ~5 rpm) and pause source is `trainer`, **auto-resume** and re-send the ERG target.
- If the trainer reports paused (FTMS Fitness Machine Status, or Emulator pause), auto-pause the workout the same way; auto-resume when the trainer resumes and cadence is present.
- User Pause (UI) sets pause source `user` and still releases ERG to a low resistance; it does **not** auto-resume on pedaling — the rider must tap Resume.
- While ERG and cadence is briefly zero before the auto-pause threshold, the configurable ERG zero-cadence drop (default 50 %) may still apply as a soft safety.
- On Stop or Finished, send the stop command and release control; the UI shows an in-app summary (elapsed, average power, estimated kcal, distance, ascent).

## 8. Web UI and API

The UI is a single-page app served by the host, designed mobile-first for a phone on the handlebars, with large type and dark mode. Live data flows over one WebSocket; everything else is REST.

**Screens**

| Screen | Content | Actions |
| --- | --- | --- |
| Home | App-icon mark plus **steadyGrind** brand header; trainer/engine chips (trainer chip pastel green when connected; engine chip pastel green while **Riding**); **Plan**; Settings; **Today** card with power profile chart + Ride / Open; **Manual** watt stepper; **Library** table (Garmin + plan bike rows / source / duration / **structure sketch** / Open); **Saved rides** (date, time, length, avg W, distance, elevation, **power-profile sketch**, Download / Delete) | Start Manual Ride, open workout (Garmin or Plan), open Plan, settings; download or delete a saved ride |
| Plan | Goals form (persisted: weeks / hours / bike·run·strength days / rest chips / long ride·run days / goal / notes); Generate / Sync / Clear; **collapsible Claude**; active-plan summary + **coach reasoning** (goal / why / expect) + calendar from today onward (today highlighted, with a one-line lineup; bike Open; run/strength guidance) | Edit goals, pick rest and long days, generate (user action only), read coach reasoning, sync, clear, open bike preview |
| Workout preview | Name, total time, **power profile chart** (zone colours + FTP line) with tap-to-inspect stage detail (duration, target, % FTP, zone) | **Start Riding** (disabled if trainer off); **Back** to Plan when opened from Plan, otherwise Home |
| Ride | Stage name/index; **HR** at top when supported; **one power card** (Target + Actual side by side, Actual colour vs. target); **small Distance + Elevation + Speed + Energy (kcal) card**; cadence / stage left / total left; next stage; transparent **1 · 2 · 3** veil on the structure chart (yellow-to-red pastel) in the last 3 seconds before the next stage; **structure + power overlay** chart (next 10 min of labeled segments; past grows from 0 to 10 min; Manual: power-only last 10 min); compact labeled **Intensity** (−5% / +5%) and **Incline** (−0.5% / +0.5%, default 0%) adjusters side by side; Emulator side panel when Emulator mode is on | Pause/resume, skip, previous, stop; intensity ±5% (also Zwift Click); incline ±0.5%; stop summary: elapsed, avg W, kcal, distance, ascent |
| Summary | Duration, avg power, estimated kcal, distance, ascent (also shown on stop dialog) | Back to workout / Back to main |
| Settings | FTP, **Incline (%)** (default 0 / flat), Garmin login/logout, trainer Real/Emulator mode, Autoconnect, discovery and manual IP, keep-alive and ramp options; **Heart rate** (macOS and Windows); **Zwift Click** (macOS and Windows); **Record session with Garmin** help; **Backup** (timestamped files, restore, open folder on macOS/Windows); reachable during an active ride | Save, Apply mode, Discover / Connect / Disconnect; heart-rate and Zwift Click Discover / Connect / Disconnect on macOS/Windows; open Garmin record help modal; Backup / Restore / Open backup folder; **Back to ride** while session active (otherwise Back to Home) |

**Home / preview rules**

- Home uses the **steadyGrind** light theme: Today card (profile chart + Ride / Open), Manual watt stepper, Library table, Saved rides table.
- A live connection uses one pastel green: the trainer chip when the KICKR or Emulator is connected, the Settings lines for Garmin logged in, the trainer endpoint, and a connected heart-rate strap, and the ride HR value while the strap is connected. Disconnected trainer stays the red chip. The engine chip uses that same green while the ride is **Riding**; Idle, Paused, and Finished stay the neutral chip.
- Home includes a **Manual** card (set watts + Start Manual Ride), Today's workout / Library, and **Saved rides** (date, time, length, avg W, distance, elevation, and a power-profile sketch from the FIT file; Download FIT / Delete). Headers and values share one fixed column grid. Emulator desk rides are saved the same way as Real KICKR when the rider taps Stop.
- **Library** lists Garmin cycling workouts and, when an active plan exists, playable plan **bike** days from today onward (`source: plan`, dated name). Duration is hours and minutes from the parsed stages once the workout detail is loaded (a calendar estimate is only the placeholder). Each row has a rough **structure** sketch (stage blocks by duration and power, in a paler tint of the preview colours). Plan rows include `stages` on `GET /api/workouts`; Garmin rows fill in after each workout detail loads. Run / strength / rest days stay on the Plan page only.
- All plan generation, calendar, Claude settings, and Sync live on the **Plan** page behind the header Plan button. Generate-form parameters are persisted in Settings and restored on every Plan visit; Clear removes the calendar only. Preview opened from a Plan bike day returns to Plan on Back.
- **Start Riding** and **Start Manual Ride** are disabled when `trainer_connected` is false (Real KICKR offline or Emulator not active).
- Settings **Discover / Connect / Disconnect** follow the active mode and connection: with Real KICKR, Connect is enabled only when offline and Disconnect only when connected; with Emulator, Discover and Connect are disabled. If Discover finds no KICKR on the LAN, the UI points to **Emulator (dev)** for desk/cloud use (and Local Network permission on macOS for a real bike).
- Settings **Autoconnect** (default on): while Real KICKR is selected and disconnected, the host rediscovers/reconnects about every 15 s when the bike appears on the LAN. Manual **Disconnect** pauses autoconnect so other apps can take Direct Connect; **Connect** or saving Autoconnect on resumes it. Toggle is disabled in Emulator mode.
- Settings **Heart rate** (macOS and Windows): Discover scans for a Bluetooth heart-rate strap (Garmin HRM-Pro and similar), Connect pairs the selected strap, Disconnect drops it and pauses strap autoconnect. Autoconnect (default on) reconnects to the saved BLE id without scanning. Disconnect is allowed during a ride; the workout keeps running. Offline → Discover + Connect enabled; connected → Disconnect only.
- Settings **Zwift Click** (macOS and Windows): Discover scans for an official Zwift Click (press a button so it wakes), Connect pairs the selected Click, Disconnect drops it and pauses Click autoconnect. Autoconnect (default on) reconnects to the saved BLE id without scanning. **+** steps intensity +5% and **−** steps −5% (range 50–150%), including during a workout. The first button report after connect does not change intensity. Quit Zwift so steadyGrind can take the Click. Disconnect is allowed during a ride. Offline → Discover + Connect enabled; connected → Disconnect only.
- Settings **Record session with Garmin**: short teaser plus **How to record with Garmin** opens a scrollable modal (ANT+ power meter, not Indoor Trainer / not Bluetooth; Every second recording; Auto Pause off; Strava 0 W tips). Close via button, backdrop, or Escape.
- Settings remains usable during an active ride (after the rider opens Settings, live ticks must not force the ride view). While a session is running/paused/reconnecting, the Settings back control is **Back to ride**; otherwise **Back** returns to Home. Reloading the page (or a session started while still on Home) still opens the ride view.
- Preview **power profile chart** uses settings FTP; zone colours: Z1 Recovery … Z7 Neuromuscular (Coggan % FTP bounds). Tap a stage for the same facts the old table showed (duration, target, % FTP, zone).
- **Plan** screen: sole planning UI (goals including strength days and rest-day chips, generate on user action only, calendar, Sync; Claude API key in a collapsed panel). Prefers Claude when an API key is set; ERG stages always built on-host. Bike days also appear in Home Library. Run and strength days stay on the Plan calendar only (guidance).

**Ride screen rules**

- Actual power is shown as a 3-second average; green within ±5 % of target, amber beyond ±10 %.
- In the last 3 seconds before the next stage, a transparent overlay on the structure chart counts **1**, then **2**, then **3** in a yellow-to-red pastel, and disappears when that stage starts. Clicks pass through it. It stays off for Manual ERG, the last stage, and while the engine is paused.
- **Structure + power overlay** (not Manual): the right edge is always 10 minutes from now. At the start the left edge is **0** (no empty time before the workout). The past grows until 10 minutes are visible, then the axis reads **−10m**, **−5m**, **now**, **+10m**. Upcoming segments fill that lookahead and are scaled to the watts in the window, so a later hard block does not flatten them. Each is labeled with name and target. The power line covers only the past and now. Manual ERG keeps power-only (−10 min → now). Stage list is cached from `GET /api/workouts/{id}`, and from `GET /api/session/workout` when that id cannot be reloaded (not on WebSocket).
- **Workout length** on Home (Today and Library) and the preview is the sum of the parsed timed stages, shown in hours and minutes (`1 h 16 min`, or `45 min` under an hour). A shorter calendar estimate does not replace that length.
- **Ride Total** is time remaining across timed stages still ahead (same `m:ss` style as Stage). An open-ended stage later (common Garmin free cooldown) does **not** blank Total — those open leftovers are ignored in the sum. When only open-ended stages remain, Total shows **∞**.
- **Incline** defaults to **0%** (flat). Settings stores the preferred grade; the ride screen shows the live value with **−0.5%** / **+0.5%** buttons (range about −10%…+20%). The engine sends FTMS Set Target Inclination on start, resume, reconnect, whenever the rider changes it, and again after every target-power write. On a real KICKR the reported speed is then scaled by that grade. The value is persisted so the next ride starts at the same grade.
- Power history / overlay clock does not advance while paused.
- The screen keeps itself awake (Wake Lock API) during a ride; re-acquires on visibility change when possible.
- Reloading the page or opening it on a second device shows the running workout; the engine lives on the host, not in the browser.
- Stop opens an in-app dialog (not `window.confirm`) with elapsed time, average watts, **estimated kcal** (avg W × elapsed seconds / 1000), **distance** (FTMS Total Distance when the trainer reports it, otherwise integrated from instantaneous speed while the clock advances), and **ascent** (metres climbed from positive incline × distance; flat/negative grade adds none); **Back to workout** dismisses, **Back to main screen** stops the session and navigates Home. Saved FIT files store session/lap total distance and ascent when ascent > 0.
- When Emulator mode is on, a compact Emulator panel appears beside the ride content on wide screens (hidden entirely when Real KICKR is active).
- On macOS, the cadence row includes heart rate (bpm, or — when there is no fresh reading). There is no heart-rate chart. The number is hidden when the host is not macOS. A reading older than about 5 s is shown as —.

**REST API**

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /api/status | Trainer, Garmin and engine state (`emulator` flag, `hr_supported`, `hr_connected`) |
| GET | /api/workouts/today | Today's scheduled Garmin workout(s) only |
| GET | /api/workouts | Library: Garmin today + library, then playable plan bike days (`source: plan`). Plan rows include `stages` for the Home structure sketch |
| GET | /api/workouts/{id} | Parsed workout with stages in watts (Garmin id, `manual`, `demo`, or `plan-day-…`) |
| POST | /api/session | Start a workout: `{workoutId}` or manual `{workoutId:"manual", targetW}` |
| GET | /api/session/workout | Stages of the structured workout already loaded in the engine (404 for Manual or when idle) |
| POST | /api/session/command | `pause`, `resume`, `skip`, `previous`, `stop`, `intensity:+5`, `incline:+0.5` / `incline:-0.5` / `incline:0`, `target:…`. On `stop`, may include `saved_ride` when a FIT was written |
| GET | /api/rides | Saved rides newest first (`id`, `started_at`, `duration_s`, `avg_power_w`, `distance_m`, `ascent_m`, `profile` as downsampled watts, …). Does not include the FIT path |
| GET | /api/rides/{id}/fit | Download the ride FIT (`application/octet-stream`) |
| DELETE | /api/rides/{id} | Delete ride row and FIT file |
| GET | /api/plan | Active training plan or `{plan: null}` |
| POST | /api/plan/generate | Body: weeks, hoursPerWeek, bikeDaysPerWeek, runDaysPerWeek, goal, notes, startDate?; returns generated plan |
| DELETE | /api/plan | Clear active plan |
| POST | /api/plan/sync-garmin | Upload+schedule plan days to Garmin (401 if not logged in) |
| POST | /api/plan/claude/test | Probe Anthropic API key + model (`ok`, `configured`, `message`) |
| GET, PUT | /api/settings | Read and change settings (`ftp_w`, `incline_pct` default 0, `trainer_mode`, `allow_simulated`, `hr_*`, `click_*`, `anthropic_model`, `plan_*`, …). GET returns `anthropic_configured` but **never** the raw Anthropic API key; PUT may set/clear `anthropic_api_key` |
| GET | /api/backups | Timestamped local backups, newest first (`id`, `label`, `created_at`) plus `reveal` (true on macOS) |
| POST | /api/backups | Write a new backup of settings and the active plan. Omits `anthropic_api_key`, Garmin tokens, and saved rides |
| POST | /api/backups/{id}/restore | Restore that file: merge settings (Claude key on disk stays) and replace the active plan |
| POST | /api/backups/reveal | Open the backup folder in Finder (macOS) or File Explorer (Windows) |
| POST | /api/garmin/login | Login with credentials and optional MFA code |
| POST | /api/garmin/logout | Clear Garmin session |
| POST | /api/trainer/discover | Re-run mDNS discovery |
| POST | /api/trainer/connect | Connect to host/port |
| POST | /api/trainer/disconnect | Drop Direct Connect session |
| POST | /api/hr/discover | Scan for BLE heart-rate straps (404 unless macOS) |
| POST | /api/hr/connect | Connect to a strap id (404 unless macOS) |
| POST | /api/hr/disconnect | Drop the strap; pauses HR autoconnect; allowed during a ride (404 unless macOS) |
| POST | /api/click/discover | Scan for an official Zwift Click (404 unless macOS or Windows) |
| POST | /api/click/connect | Connect to a Click id (404 unless macOS or Windows) |
| POST | /api/click/disconnect | Drop the Click; pauses Click autoconnect; allowed during a ride (404 unless macOS or Windows) |
| POST | /api/trainer/mode | Hot-swap `dircon` ↔ `simulated` when engine idle |
| GET | /api/emulator/status | Emulator state (404 if not SimulatedTrainer) |
| POST | /api/emulator/target | Desk hold watts (sticky vs engine ERG) |
| POST | /api/emulator/preset | Run built-in preset (`quick_stages`, `ramp_up_down`) |
| POST | /api/emulator/pause | Emulator pause |
| POST | /api/emulator/resume | Emulator resume |
| POST | /api/emulator/cadence | Set reported cadence rpm (0 = no pedaling; desk/dev) |
| POST | /api/emulator/follow | Clear desk hold; follow workout ERG again |

**WebSocket** `/ws/live` pushes one message per second: engine state, stage index, stage time left, total time left, target W, power, cadence, speed, `distance_m`, `ascent_m`, `kcal`, `intensity_pct`, `incline_pct`, `heart_rate_bpm`, `hr_connected`, `click_connected`, connection flags, optional `message`, and top-level `emulator` boolean.

## 9. Data model

Four entities cover v1; they are stored in SQLite, with Garmin tokens kept as files.

| Entity | Fields | Notes |
| --- | --- | --- |
| Workout | id, source (garmin), source_id, name, sport, scheduled_date, total_s, stages[], raw_json, fetched_at | Cached copy of a Garmin workout |
| Stage | index, name, kind (warmup, interval, recovery, rest, cooldown, free), duration_s or open_ended, target_mode (erg, ramp, resistance), target_w or [start_w, end_w], resistance_pct, cadence_hint, note | Derived when parsing; stored inside Workout as JSON |
| Session | id, workout_id, started_at, ended_at, state, current_stage, stage_elapsed_s, intensity_pct, samples_file | Runtime engine state (not a durable table) |
| Ride | id, started_at, ended_at, duration_s, avg_power_w, workout_name, fit_path | Saved on Stop; FIT under data dir `rides/` |
| TrainingPlan | id, created_at, ftp_w, goals{…}, summary, history_note, coaching{goal, why, expect}?, days[], synced_to_garmin, generator (`rules`\|`claude`\|`rules-fallback`), model? | Single active plan row in SQLite (`training_plans`); weeks are Mon–Sun blocks; coaching explains goal / why / expected outcome |
| PlanDay | id (`plan-day-YYYY-MM-DD-bike\|run\|strength\|rest`), date, sport (`cycling`\|`running`\|`strength`\|`rest`), kind, title, duration_s, rationale, playable, stages[], distance_m?, intensity_note?, garmin_workout_id?, scheduled | Bike days carry ERG stages; run/strength are guidance |
| Settings | ftp_w, incline_pct (default 0), power_zones, trainer_mode (`dircon`\|`simulated`), allow_simulated, auto_connect, trainer_host, trainer_port, trainer_serial, keepalive_s, ramp_step_s, erg_zero_cadence_drop, auto_pause_idle_s, hr_device_id, hr_device_name, hr_auto_connect, click_device_id, click_device_name, click_auto_connect, anthropic_api_key, anthropic_model, plan_weeks, plan_hours_per_week, plan_bike_days_per_week, plan_run_days_per_week, plan_strength_days_per_week, plan_rest_weekdays, plan_long_bike_weekday, plan_long_run_weekday, plan_goal, plan_notes | Single row / mirrored settings. Heart-rate and Zwift Click fields are used on macOS and Windows; plan_* restore the Plan generate form; anthropic_* optional Claude plan sketches; incline_pct is the preferred trainer grade; long_* weekdays are Mon=0…Sun=6 or null (Any) |

While a session runs, 1 Hz samples (elapsed, target, power, cadence, speed, HR) are buffered in memory. On Stop with at least 1 s elapsed they are written into a FIT activity and a Ride row — including Emulator (`SimulatedTrainer`) sessions.

## 10. Non-functional requirements and deployment

The app runs on a Mac or Windows 11 PC and is ready within a minute of start. A phone on the same network can open the UI.

| Area | Requirement |
| --- | --- |
| Hardware | Any Mac (Apple silicon or Intel) or Windows 11 PC (x64) on the same LAN as the KICKR |
| OS | macOS 13 Ventura or later; Windows 11 |
| Startup | Service ready and trainer discovered within 60 s of start |
| Latency | Target change reaches the trainer within 500 ms of the stage boundary |
| UI refresh | Live values update at 1 Hz; UI usable on a 360 px wide phone |
| Reliability | A 2-hour workout runs without manual intervention; reconnects per section 6 |
| Security | LAN only, no port forwarding; optional PIN for the UI; Garmin tokens file mode 600, password never stored |
| Privacy | No training data leaves the host except Garmin Connect calls and, when the rider configures an Anthropic API key, plan-sketch payloads to Anthropic on Generate or Claude Test. The Anthropic key is stored only in local Settings/SQLite (or env) and is **never** returned by `GET /api/settings` or committed to git. Rules generator is always available as fallback |
| Maintainability | Python 3.11+, typed, unit tests for parser, engine, FTMS, emulator; Playwright UI e2e under `e2e/` (Emulator-backed, not in distribution); `SimulatedTrainer` for desk development |
| Packaging | Current macOS DMG under `dist/latest/` (`WHAT_IS_NEW.md`); Windows portable zip via `deploy/windows/build_zip.ps1` / `.github/workflows/windows-zip.yml` → `dist/latest/steadyGrind-<version>-windows.zip`; older builds under `dist/previous-builds/<version>/`; the DMG opens as an icon-view window (drag **steadyGrind** onto **Applications**, **Read Me** below the arrow); the app bundle version matches `pyproject.toml`; **macOS and Windows dist builds must pass unit + `e2e/` tests first** |

**Running on a Mac**

| Topic | macOS behaviour |
| --- | --- |
| Install | Python 3.11+ from Homebrew (`brew install python`), then the same package in a virtualenv; `pip install steadygrind` or `git clone` |
| Disk image | Opening the DMG shows one Finder window: **steadyGrind** on the left, **Applications** on the right, arrow and “Drag to Applications” between them, **Read Me.txt** underneath. `build_dmg.sh` writes that layout (background `deploy/macos/dmg-background.png`, positions in `deploy/macos/dmg-window.applescript`) |
| Start | Double-click **steadyGrind.app** (menu-bar agent) or `./deploy/macos/run.sh` from the repo (same window, live source). A small rounded splash (app icon, name, “Looking for the trainer…”) covers the trainer search, then the main window replaces it. Packaged app enables **Open at Login** via `~/Library/LaunchAgents/com.steadygrind.trainer.plist` (toggle in the menu). Agent owns the server; Quit unloads the job for this session. Running `run.sh` again stops whatever steadyGrind is on port 8080 and opens a fresh page |
| Port | 8080 by default (ports below 1024 need root on macOS) |
| UI | Menu bar (**● SG**): Open UI, Copy phone URL, Open at Login, Quit. **Open UI** shows a steadyGrind window (system WebKit, no browser chrome) titled steadyGrind. Branded `AppIcon.icns`. `LSUIElement` keeps an Open at Login start in the menu bar until the rider opens the UI; after that the Dock icon stays until the window is closed or the rider chooses Quit. Closing the window quits the app. If the window is full screen, it leaves that desktop first so the previous desktop returns. Edit menu shortcuts (cut, copy, paste) work in the page. View → Reload loads a fresh page (empty cache) |
| UI address | `http://<mac-name>.local:8080` from the phone, or `http://localhost:8080` on the Mac |
| mDNS | Bonjour is built in; `zeroconf` discovery of the KICKR works without Avahi |
| Permissions | macOS 15+ asks to allow Local Network access for Terminal/Python on first run; this must be allowed or the KICKR is not found. Heart rate and Zwift Click need Bluetooth permission (`NSBluetoothAlwaysUsageDescription` in the app bundle) |
| Heart rate | `bleak` uses CoreBluetooth, which exposes device UUIDs instead of MAC addresses; Settings stores that id for the Garmin HRM-Pro (or any standard BLE heart-rate strap) |
| Zwift Click | Same CoreBluetooth id is stored for the Click. Quit Zwift before Connect. Press a button to wake the Click |
| Sleep | The app holds a `caffeinate`-style power assertion while a workout runs, so the Mac does not sleep mid-ride |
| Firewall | If the macOS firewall is on, allow incoming connections for Python so the phone can reach the UI |
| Docker | Not recommended on macOS: Docker Desktop does not pass mDNS through, so run natively |

**Running on Windows 11**

| Topic | Windows behaviour |
| --- | --- |
| Install | Python 3.11+ from python.org or `winget`, then `uv sync --extra ble` from a clone; or unzip the portable build from `dist/latest/` |
| Portable zip | `deploy/windows/build_zip.ps1` (run on Windows) produces `steadyGrind-<version>-windows.zip` with `steadyGrind.exe`, **Start steadyGrind.cmd**, and **Read Me.txt**. Edge WebView2 Runtime is required for the in-app window (usually preinstalled on Windows 11) |
| Start | Double-click **steadyGrind.exe** / **Start steadyGrind.cmd**, or `deploy\windows\run.ps1` from the repo. Tray icon appears; Open UI shows WebView2 (or the default browser). Packaged builds enable **Open at Login** via a Startup-folder `steadyGrind.cmd` (toggle in the tray menu). Agent owns the server. Running `run.ps1` again stops whatever steadyGrind is on port 8080 |
| Port | 8080 by default |
| UI | Tray (**● SG**): Open UI, Copy phone URL, Open at Login, Quit. Closing the WebView2 window leaves the tray running |
| UI address | `http://<pc-name>:8080` or the LAN IPv4 from **Copy phone URL**; `http://localhost:8080` on the PC |
| mDNS | `zeroconf` discovery; if mDNS is blocked, LAN TCP :36866 probe and Settings IP override still apply (no `dns-sd` helper on Windows) |
| Permissions | Windows Firewall may prompt to allow Python / steadyGrind for private networks so a phone can reach the UI. Bluetooth permission for heart-rate straps and the Zwift Click |
| Heart rate | `bleak` uses WinRT; Settings stores the BLE address/id returned for the strap |
| Zwift Click | Same WinRT address/id is stored for the Click. Quit Zwift before Connect. Press a button to wake the Click |
| Sleep | `SetThreadExecutionState` keeps the PC awake while a workout session is active |
| Firewall | Allow incoming connections on port 8080 for the phone UI |

## 11. Risks and open questions

The two biggest risks are the unofficial Garmin access and the undocumented Direct Connect framing; both are isolated behind interfaces and tested first.

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Garmin changes login or private endpoints | No workouts fetched | Cached library; pin and update `garminconnect`; intervals.icu source as fallback |
| Direct Connect framing differs from reverse-engineered docs | No Wi-Fi control | Validate in milestone 1; BLE `TrainerLink` fallback |
| Another app grabs the trainer | Control lost mid-workout | Detect via Fitness Machine Status, show alert, re-request control |
| KICKR firmware update changes behaviour | Commands rejected | Log firmware version; integration test after updates |
| 2.4 GHz interference | Dropouts | Reconnect logic; wired Direct Connect adapter as hardware option |
| Garmin write APIs for schedule/upload change | Plan sync fails | Keep plan local and playable; surface sync errors per day; Sync remains optional |
| Dual-sport athletes over-train if run load ignored | Fatigue / injury risk | Plan generator reads Garmin run activities and softens adjacent hard days |

**Open questions**

- [ ] Should cadence-target stages run in resistance mode or at a fixed ERG power?
- [x] Local FIT on Stop (download from Home); watch remains the primary recorder — no host upload to Garmin.
- [x] Physical button: official Zwift Click steps intensity ±5% (FR-42). Skip/pause stay on the ride screen.
- [x] Garmin Coach / adaptive daily bike workouts — supported via calendar + by-UUID fetch.
- [x] In-app adaptive multi-sport plan (bike ERG + run/strength guidance + selectable rest days; generate on user action only) — FR-33–35.
- [x] Optional Claude plan sketches (Anthropic API key) — FR-33, FR-37.

## 12. Milestones

1. **Trainer spike:** discover the KICKR via mDNS, open Direct Connect, set a fixed target power, read live power.
2. **Engine with a hard-coded workout:** state machine, stage timing, ramps, reconnect, tested against a simulated trainer.
3. **Garmin fetch and parser:** login, today's workout, library, stage parsing with FTP conversion.
4. **Web UI:** home, preview, ride and settings screens with the WebSocket feed.
5. **Hardening:** menu-bar agent, DMG, 2-hour soak test, logging.
6. **Could-haves:** mostly shipped (summary, macOS heart rate, saved FIT rides).
7. **Adaptive multi-sport plan:** on-host generator, Plan UI, Garmin activity history + optional calendar sync (FR-33–35).
8. **Windows 11 port:** tray agent, WebView2 window, Startup Open at Login, BLE heart rate, portable zip (FR-40).
## 13. Notes for the coding agent

- Keep hardware and cloud access behind interfaces (`TrainerLink`, `WorkoutSource`) and provide a `SimulatedTrainer` so everything except Direct Connect can be developed and tested without the KICKR.
- **Whenever behaviour ships, update this SPEC (FRs, screens, API) and `CHANGELOG.md` in the same change** — do not leave requirements stale.
- Suggested layout:

```
steadygrind/
├── pyproject.toml
├── SPEC.md
├── src/steadygrind/
│   ├── main.py            # FastAPI app, startup, settings
│   ├── api/               # REST routes + WebSocket
│   ├── engine/            # state machine, tick, stage logic
│   ├── trainer/           # TrainerLink, dircon.py, simulated.py, ftms.py
│   ├── hr/                # BLE heart-rate strap (macOS/Windows; null elsewhere)
│   ├── click/             # Zwift Click (macOS/Windows; null elsewhere)
│   ├── rides/             # FIT export + save on Stop
│   ├── garmin/            # WorkoutSource, garmin_source.py, parser.py
│   ├── plan/              # Adaptive multi-sport plan generator + Garmin sync
│   ├── storage/           # SQLite models and repository
│   └── web/               # built frontend (static files)
├── frontend/              # SPA source
├── deploy/                # macOS app/DMG; Windows tray/zip
├── tests/                 # unit/API: parser, engine, FTMS, simulated trainer
└── e2e/                   # Playwright UI e2e (dev only; excluded from dist)
```

- Encode/decode FTMS payloads in one pure module (`ftms.py`) with unit tests against known byte sequences.
- Never hard-code platform paths; use `platformdirs` for config and data directories.
- All timing uses a monotonic clock; the engine must be testable with an injectable clock.
- **Whenever UI or ride-flow behaviour changes, update `e2e/`** (see `.cursor/rules/e2e-harness.mdc`).
