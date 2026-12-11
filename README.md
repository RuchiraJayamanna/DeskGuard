# DeskGuard

A tiny always-on-top webcam preview for Windows 11. Mount a USB webcam on your
cubicle partition and see who's approaching without turning around.

- 256×144 (16:9) floating preview, top-right by default. Drag to move, drag the edges to resize.
- Wide view: captures 640×360 by default, which uses the full sensor width (4:3 modes cut the sides off).
- Rear-view-mirror image by default (flip left–right), plus flip upside-down / rotate 180° for any mounting.
- Digital zoom and pan (Ctrl + wheel, Ctrl + drag), and the camera driver's own settings dialog (zoom, focus, exposure…).
- It never takes keyboard focus, never shows in the taskbar, and makes no sounds or popups.
- Optional motion detection (off by default) shows a red **MOTION** border.
  **Ignore zones** let you draw over yourself so only the background (people approaching) triggers it.
- **Watch my back** (optional): DeskGuard learns your face, ignores you automatically, and shows a silent
  notification – *"Someone is watching you"* – when another person stays behind you for 5 seconds.
- **Body outlines:** you and anyone behind you are traced as real body shapes, not rectangles.
- **Gestures** (optional): hand gestures (open palm, thumbs up, peace sign, fist) and head gestures (nod,
  shake, look away) control DeskGuard – only *your* hand and face count.
- **Background mode:** hide the preview and DeskGuard keeps watching from the tray (camera stays on).
- **CCTV privacy mode** (optional): a light, click-through masking layer over all your screens that makes
  them harder to read in recordings from a camera behind you. **Ctrl+Alt+P** turns it on and off.
- A Windows 11-style **Settings** window (dark/light, follows Windows), plus a short right-click menu for quick actions.
- **Check for updates** (manual): finds a newer version on GitHub and installs it, then reopens DeskGuard.
- Everything stays private: no recording, no screenshots, no audio, and no network use except when you press
  *Check for updates*. Frames exist only in memory;
  your face is stored only as numbers (never a photo) and can be deleted at any time.

---

## 1. Run from source

Requires **Python 3.12 or newer (64-bit)** on Windows 11.

```bat
cd DeskGuard
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

After that, `run.bat` starts it without a console window.

Command-line options:

| Option | Effect |
|---|---|
| `--diag` | Logs RAM and CPU every minute (use for measurements) |
| `--reset` | Restores default settings |
| `--check-updates` | Checks GitHub for a newer version, writes the result to the log and exits |
| `--update` | Downloads, verifies and installs a newer version (built exe only), then reopens DeskGuard – handy for IT scripts |

## 2. Build the .exe

```bat
build.bat
```

This creates `.venv`, installs pinned dependencies, checks the bundled face models
(`tools\fetch_models.py` downloads them only if they're missing, verified by SHA-256), runs
the tests and builds `dist\DeskGuard\DeskGuard.exe` plus the installer.

**Install:** copy the whole `dist\DeskGuard` folder anywhere (for example
`%LOCALAPPDATA%\Programs\DeskGuard`) and run `DeskGuard.exe`. No admin rights
are needed. Use **Settings → Window & app → Start with Windows** to launch it at sign-in.

It's a one-folder build on purpose. A one-file exe unpacks itself to a temp
folder on every launch, which means a slower start, an extra process and more
antivirus false positives.

## 3. Using it

| Action | How |
|---|---|
| Move | Drag anywhere on the preview |
| Resize | Drag an edge or corner (minimum 160×100) |
| Hide / show | Hover → **–** button, or left-click the tray icon |
| Exit | Hover → **✕** button, or tray/right-click → Exit |
| Settings | Double-click the preview, or right-click → **Settings…** |
| Quick actions | Right-click the preview or the tray icon |
| Zoom in / out | **Ctrl + mouse wheel** over the preview (zooms at the cursor, 1×–4×) |
| Pan while zoomed | **Ctrl + drag** |
| Ignore yourself | Turn on **Watch my back** (it finds you automatically), or right-click → **Edit ignore zones…**, drag rectangles over where you sit, then **Done**. Right-click a zone to delete it. |

**Status dot** (top-left of the preview, also on the tray icon):

| Colour | Meaning |
|---|---|
| Green | Camera live |
| Amber | Starting or reconnecting |
| Grey | Paused (camera off) |
| Red | Error (the message explains why) |

### Watch my back

1. Right-click the preview → **Watch my back** (or Settings → Watch my back → switch on).
2. The first time, DeskGuard opens **face setup**: sit as usual and look at the camera. It takes about
   5 seconds and asks you to turn your head slightly. Only numbers that describe your face are saved.
3. That's it. The preview shows your body shape in green (**You**) and anyone else's in red. If someone stays behind you for the set time (default **5 s**), a notification
   slides in at the bottom-right: **"Someone is watching you"**, with **Show preview** and **Dismiss**.
   It is silent, never takes your keyboard, and closes about 6 s after they leave.

How it decides:
- **Faces:** every face is compared with yours. A face that isn't yours counts as "someone behind you".
- **People without a visible face** (optional, on by default): any other person's body outline also
  counts – so someone looking away is still noticed.
- **You:** your body outline is the person shape that touches your recognised face (a torso that shows up
  separately just below your face is yours too). It stays when you look down or turn away, so your own
  movement never triggers an alert or the MOTION border. Anything above your head – someone standing
  right behind you – is split off and counts as another person.
- **Body outline** can be switched off (Settings → Watch my back) to save about 35 MB of memory; DeskGuard
  then uses a rectangle around you and a background-difference check, as in version 1.3.
- People walking past are ignored: the person must stay for the whole delay (short gaps are tolerated).
  After an alert, the next one waits for the cooldown (default 1 minute).
- Watch my back keeps working while the preview is hidden. Until your face is set up, the person
  closest to the camera is treated as you.

### CCTV privacy mode

For offices with CCTV: a camera mounted high up behind your desk can record your screens. This mode
lays a light masking layer (a faint tint plus a fine texture) over **every screen**. You keep reading and
working normally at arm's length; a distant, lower-resolution, compressed recording resolves the dimmer,
textured text worse.

**Please read the limits.** A camera records the same light you see, so no software can show a clean
screen to you and a hidden one to a camera. This mode *reduces* readability in recordings; it does **not**
guarantee privacy. How much it helps depends on:

| Factor | Effect on the camera's view |
|---|---|
| Resolution and distance | A close or 4K camera resolves more; a distant 1080p camera much less |
| Lens / optical zoom | Zoom defeats the masking |
| Compression (bitrate) | Low-bitrate recordings lose low-contrast detail first – this helps the masking |
| Shutter speed vs. screen refresh | Can add banding, but this is not something to rely on |
| Exposure, WDR, IR night mode | Can raise or lower the contrast the camera sees |
| Angle | A steep angle from above already makes screens harder to read |

For full protection use hardware: a **4-way privacy filter** on the monitor (blocks steep angles such as a
ceiling camera), or **HP Sure View** if your laptop has it (an eye icon on F1/F2). DeskGuard never
interacts with CCTV devices, their network or their recordings.

How to use it:
- **Turn on / off:** **Ctrl+Alt+P** (works in any app; changeable), right-click → *CCTV privacy mode*, a
  hand gesture (Settings → Gestures), or Settings → **CCTV privacy**. Turning it off is instant.
- **While on:** a small "CCTV privacy on · Ctrl+Alt+P" badge appears at the top of each screen and shrinks
  to a dot after 3 s; the tray icon gets a blue eye badge; the preview shows a blue chip.
- **Look:** presets *Light* (plain veil, 20 %), *Balanced* (grain, 28 %, recommended) and *Strong* (grain,
  40 %), or *Custom*: masking effect (veil, fine mesh, scanlines, grain, diagonal hatch), opacity 5–60 %,
  pattern strength 0–100 %, pattern size 1–4 px, tint (grey, dark, warm, cool).
- **Preview:** the Settings page shows a sample document as you see it next to a simulated distant camera.
- Clicks, typing and scrolling go straight through the layer; it never takes the keyboard focus. Your own
  screenshots and Teams/Zoom screen sharing show the clean screen (the layer is excluded from capture,
  Windows 10 2004+). Every monitor is covered, including ones plugged in later. Quitting DeskGuard always
  restores the normal screen.

**Simulation** (`python tools\privacy_check.py`): a sample document, then a simulated sharp ceiling camera
(0.35× screen resolution, slight defocus, sensor noise, JPEG quality 30). "Camera drop" is how much the
text signal falls compared with no overlay (higher = harder to read); "you" is the same measure for you at
the desk, where pattern texture counts as noise (the plain veil only dims the text):

| Setting | You (dB) | Camera (dB) | Camera drop |
|---|---|---|---|
| No overlay | clean | 14.9 | 0.0 |
| Light (veil 20 %) | 41.9 | 13.2 | 1.7 |
| Balanced (grain 28 %) | 6.9 | 9.0 | 5.9 |
| Strong (grain 40 %) | 0.9 | 4.2 | 10.7 |

Even without the overlay, the simulated camera could not read the small body text, only the bold
heading; the overlay mainly washes out larger, high-contrast text. Treat these as relative numbers from a
simple model, not as a promise about your camera.

### Updates

Right-click the preview or tray icon → **Check for updates…**, or Settings → Window & app → **Check for
updates**. DeskGuard looks at the latest release of
[github.com/RuchiraJayamanna/DeskGuard](https://github.com/RuchiraJayamanna/DeskGuard/releases):

- **Up to date:** it says so.
- **New version:** it shows what's new, with **Update now** / **Later** / **View on GitHub**. *Update now*
  downloads the installer, checks its SHA-256 checksum, closes DeskGuard, installs the new version silently
  **into the folder DeskGuard runs from**, and reopens it. Settings and your face profile are kept (they live
  in `%APPDATA%` / `%LOCALAPPDATA%`, not in the program folder).
- **Problems** (offline, GitHub rate limit, damaged download) are explained, and nothing is installed.

Privacy and safety:
- DeskGuard **only goes online when you press the button** – never on its own. The request asks GitHub for
  the latest release; it sends a generic `User-Agent` and nothing about you or your PC.
- Downloads come only from GitHub addresses over HTTPS and must match the published SHA-256 checksum. This
  protects against corrupted or tampered downloads; it can't protect against a compromised GitHub account
  (the installer isn't code-signed).
- Running from source (`python main.py`) the check works, but updating is done with `git pull`.
- Versions before 1.6.0 have no updater: install 1.6.0 by hand once; later versions update themselves.

**Publishing a new version** (for whoever maintains DeskGuard):
1. Raise the version in `deskguard/__init__.py` (e.g. `1.6.1`) and run `build.bat`. It builds
   `dist\DeskGuard-Setup-1.6.1.exe` and, through `tools\make_release.py`, its
   `DeskGuard-Setup-1.6.1.exe.sha256` and a `release-notes-1.6.1.md` template.
2. On GitHub: *Releases → Draft a new release*, tag **`v1.6.1`**, title `DeskGuard 1.6.1`, paste the notes,
   attach **both** files, leave *pre-release* unticked, **Publish**.
   Or set a `GITHUB_TOKEN` environment variable and run `python tools\make_release.py --publish`.
3. Every DeskGuard 1.6.0+ that presses *Check for updates* is offered the new version.

### Background mode

Right-click → **Run in background (hide preview)**, or left-click the tray icon. The camera stays on
(its light too), and Watch my back, gestures and alerts keep working; the tray icon turns red during an
alert. Settings → Window & app → **Start in background** starts DeskGuard this way every time.

### Gestures

Settings → **Gestures**. All off by default. Only *your* hand (near your body) and *your* recognised face
count, so people behind you can't trigger anything. A small silent pill at the bottom-right confirms each
gesture, and the preview shows a ring while you hold a hand gesture.

| Gesture | How | Default action (changeable) |
|---|---|---|
| ✋ Open palm | Hold towards the camera ~1 s | Hide / show the preview |
| 👍 Thumbs up | Hold ~1 s | Dismiss the alert |
| ✌ Peace sign | Hold ~1 s | Snooze alerts for 10 minutes |
| ✊ Fist | Hold ~1.5 s | Pause / resume Watch my back |
| Nod | While an alert is showing | Dismiss the alert |
| Shake your head | While an alert is showing | Snooze alerts for 10 minutes |
| Look away | Turn your head away for 1/2/3 s (opt-in) | Show the desktop (Win+D), lock the PC, or hide the preview |

Looking down at the keyboard doesn't count as looking away. Each gesture fires once; hold it again (after
a short pause) to repeat. Nod and shake do nothing unless an alert is on screen.

### Settings window

| Page | Options |
|---|---|
| CCTV privacy | On/off · Preset (Light / Balanced / Strong / Custom) · Masking effect · Opacity · Pattern strength · Pattern size · Tint · Live preview (you vs. simulated camera) · Keyboard shortcut · "Privacy on" badge |
| Watch my back | On/off · Your face (set up, set up again, forget) · Alert after 3/5/10/15 s · Also detect people whose face isn't visible · Body outline · Face matching relaxed/normal/strict · Don't repeat alerts within 30 s–5 min · Test alert |
| Gestures | Hand gestures on/off and the action for each gesture · Nod and shake · Look away for privacy (delay, action) · Try it (shows what DeskGuard sees) |
| Motion | Motion detection · Sensitivity · Wait between alerts · Ignore zones (edit on preview, clear) · Keep monitoring while hidden · Show the preview on motion |
| Camera | Camera (by name; listing never opens a camera) · Resolution 640×360 (recommended) / 848×480 / 1280×720 / 1920×1080 / 640×480 · Frame rate 10/15 fps · Camera settings… (driver dialog) · Forget saved camera settings · Pause camera · Turn the camera off when hidden |
| View | Mirror (on by default) · Flip upside-down · Rotate 180° · Digital zoom 1–4× · Fill the window |
| Window & app | Start in background · Always on top · Opacity · Theme (Windows setting / dark / light) · Start with Windows · Reset preview position · Log folder · About & updates (version, last check, Check for updates) |
| Privacy | What is stored and where · Delete my face data |

The Settings window is created when you open it and destroyed when you close it, so it uses no memory
the rest of the time.

**Right-click menu (quick actions):** status · Run in background / Show preview · Pause camera ·
Watch my back · Snooze alerts for 10 min (or Resume alerts) · Hand gestures · Motion detection ·
Edit ignore zones… · Mirror image · CCTV privacy mode (Ctrl+Alt+P) · Settings… · Check for updates… · Exit.

**While hidden:**
- *Monitoring off (default):* the camera stays open but no frames are read (≈0.3 % CPU).
- *Turn camera off when hidden (opt-in):* after 1 minute hidden the camera is released (light off, 0 % CPU) and reopened (<1 s) when you show the preview. Off by default because each reopen leaks ≈6 MB inside Windows DirectShow (see *Known limitations*).
- *Monitoring on:* motion detection runs at 5 fps. Motion turns the tray icon red for 5 s.
- *Show preview on motion:* the preview also pops up without taking focus, then hides again after 10 s unless you touch it.

**Wide view.** Most webcams cut the sides off the sensor in 4:3 modes such as
640×480. The 16:9 modes keep the full width; 640×360 costs about the same CPU as
640×480. If your camera doesn't offer a mode, DeskGuard says so and uses the
nearest one it gets. Digital zoom never makes the view wider than 1×; if your
camera has optical zoom, set it to the widest in *Camera settings…*.

**Ignore zones** are stored relative to the camera frame, so they stay on the
same spot in the room when you flip, zoom or pan the preview. Motion inside a
zone is ignored, and the sensitivity applies to the remaining area only. The
zones show as faint dashed outlines while motion detection is on.

**Camera settings…** opens the driver's own property sheet (DirectShow
cameras). For 2 minutes afterwards DeskGuard notes which values you changed
and re-applies them every time the camera opens. Focus, exposure and white
balance are only saved while they are in manual mode, so automatic adjustment
is never frozen into a fixed value.

### Files

| File | Location |
|---|---|
| Settings | `%APPDATA%\DeskGuard\config.json` |
| Face profile | `%APPDATA%\DeskGuard\face.json` – 6 lists of 128 numbers, no image. Delete it (or use Settings → Privacy) to forget your face. |
| Log | `%LOCALAPPDATA%\DeskGuard\deskguard.log` (rotating, max ~1.5 MB) |

If the settings file is corrupt, it's renamed to `config.bad.json` and defaults are used.

---

## 4. How it works

```
Camera worker thread                         GUI thread
  VideoCapture (one instance, DirectShow)      PreviewWindow.paintEvent
                                                 QImage(BGR888) → drawImage
   ├ grab() every camera frame (no decode)       (no colour conversion, no scaling)
   ├ retrieve() only at 10/15 fps
   ├ motion: 160×120 grey diff (if enabled; your body area masked out)
   ├ Watch my back, 3×/s (if enabled): YuNet faces → SFace "is it me?" →
   │   PP-HumanSeg person mask → your outline + other people → alert after the delay
   ├ hand gestures, 6×/s (if enabled): palm detector (only while no hand is
   │   followed, 2.5×/s) → 21 hand points → pose → held long enough? → action
   ├ head gestures, 10×/s (if enabled): YuNet on a small crop around your face
   │   → yaw/pitch → nod / shake / look away
   ├ zoom/pan = slice of the frame (no copy), resize to the window's pixel size, flip
   └ ──► latest-frame slot (max 1 frame) ──► frame_ready
```

There are two threads in total. The models (`resources/models`, ~24 MB in
total, see `LICENSES.md` there) are each loaded only while the feature that
needs them is on, and unloaded when it's turned off. Recognition runs only for a new face
and then every 3 s per face, not on every frame. If the GUI is busy, frames are replaced, never queued.
OpenCV and OpenBLAS are limited to one thread each (`main.py`), and OpenCL is off.
When the requested size is the camera's default, no format property is
changed, so DirectShow builds its capture graph only once. Other sizes (such
as 640×360) change it exactly once per open. Saved hardware settings go
through IAMVideoProcAmp/IAMCameraControl and don't rebuild the graph.

| Module | Responsibility |
|---|---|
| `main.py` | Logging, single-instance lock, error dialogs, OpenCV/OpenBLAS thread and environment settings |
| `deskguard/app.py` | Wiring: window ↔ worker ↔ tray ↔ menu ↔ Settings window ↔ toast; show/hide; stall watchdog |
| `deskguard/faces.py` | Face engine (YuNet + SFace, lazy load/unload), your face profile, guided enrolment |
| `deskguard/presence.py` | Watch my back logic: face tracks, your outline vs. other people, alert timing |
| `deskguard/segmentation.py` | Person outlines (PP-HumanSeg), mask → outline helpers |
| `deskguard/privacy_mode.py` | CCTV privacy mode: one click-through overlay per screen, presets, badge, topmost upkeep |
| `deskguard/privacy_sim.py` | Masking tile renderer (shared by the overlay) and the simple CCTV camera simulation |
| `deskguard/hotkey.py` | System-wide shortcut (RegisterHotKey + native event filter) |
| `deskguard/updater.py` | Manual update check (GitHub Releases), verified download, silent install over the running folder |
| `deskguard/update_worker.py`, `deskguard/ui/update_dialog.py` | Update check/download off the GUI thread; the Updates window |
| `deskguard/gestures.py` | Hand models (palm + landmarks), hand pose classifier, hold/debounce, head gestures |
| `deskguard/ui/` | Fluent theme, widgets (toggle switch, cards, progress ring), Settings window, face setup, toast |
| `deskguard/preview_window.py` | Frameless no-focus window, painting, manual drag/resize, hover buttons, zone editing, Ctrl+wheel zoom / Ctrl+drag pan |
| `deskguard/view.py` | Pure geometry: zoom/pan/crop/flip, preview ↔ camera-frame mapping |
| `deskguard/camera_worker.py` | Capture loop, frame pacing, reconnect with backoff, black-image check |
| `deskguard/camera.py` | Opening a camera with backend fallback; camera list; hardware property read/apply, driver dialog |
| `deskguard/motion.py` | Motion detector with ignore-zone mask (pure OpenCV/NumPy, no Qt) |
| `deskguard/config.py` | Settings dataclass, validation, atomic JSON save |
| `deskguard/win32.py` | ctypes/winreg helpers: DirectShow camera names, rounded corners, topmost, autostart, memory stats |
| `deskguard/icons.py` | App and tray icons drawn in code |

**Motion false-positive handling:**
- A running-average background absorbs slow lighting drift.
- Blur plus a per-pixel threshold ignores sensor noise.
- Motion must last 2–3 consecutive frames.
- A whole-scene change (lights switched on, auto-exposure) resets the background instead of alerting.
- A cooldown stops repeat alerts for the same event.

---

## 5. Testing

### Automated tests (no webcam needed)

```bat
python -m pytest -q
```

There are 198 tests across fifteen files:

| File | What it covers |
|---|---|
| `test_config.py` | Defaults, round-trip, invalid values, corrupt file, 1.1 → 1.2 migration (wide defaults, your own choices kept) |
| `test_view.py` | Zoom/pan/crop/flip geometry, preview ↔ camera-frame round trips, zoom-at-cursor, pan direction |
| `test_motion.py` | Noise, entering person, lights switched, slow drift, single-frame glitch, cooldown, sensitivity, ignore zones |
| `test_camera.py` | A fake camera at 30 fps: 10/15 fps pacing, decoding only needed frames, bounded hand-off, hidden idle, opt-in camera release and monitoring modes, DirectShow property changes kept to a minimum, unplug/replug recovery, retry backoff, pause/resume, resolution fallback message, clean release on stop, driver exceptions, mirror/zoom in the published frame, settings dialog (saved changes, auto-focus drift ignored, re-applied on reopen) |
| `test_presence.py` | Stranger alerts once after the delay, your face never alerts, passers-by ignored, flicker tolerated, cooldown, body area kept when your face disappears, still person without a face, person inside your area ignored, lighting change, no-profile fallback |
| `test_faces.py` | Face profile save/load/forget (numbers only), match thresholds, enrolment rules and timeout, real models load → detect → unload |
| `test_toast.py` | No-focus flags, live seconds, auto-close after the person leaves, buttons |
| `test_segmentation.py` | Your outline is a body shape (not a box), kept when your face disappears, torso split from the head is still yours, someone right behind you is split off, other people alert, zones respected, MOTION ignores your exact shape, real model runs |
| `test_privacy_mode.py` | Overlay is click-through and never focused, on/off instant, shutdown restores the desktop, screens added/removed, pattern painted, mean opacity per effect, 1-px tiles at DPR 1 and 2, grain identical every repaint, tints and presets, simulation (camera readability falls with strength, light veil keeps your view clean), app: hotkey → on, tray/menu/preview indicators, gesture toggle, custom sliders, shortcut already in use |
| `test_updater.py` | Against a local fake GitHub API: version parsing, newer / same / older, draft and pre-release ignored, missing assets, 404 / 403 / 500, malformed answer, offline, allow-listed HTTPS hosts only, download with progress, checksum OK / mismatch (file deleted), invalid checksum file, cancel, size limit, installer arguments (silent, same folder, relaunch), cleanup of old downloads |
| `test_update_dialog.py` | Up to date, error + retry, update available → download → install hand-over (mutex released, installer started, DeskGuard quits), failed download installs nothing, source mode offers `git pull`, installer start failure keeps DeskGuard running, menu item and Settings card |
| `test_hotkey.py` | Shortcut parsing and validation, error for invalid/used shortcuts, unregistered on exit, a real WM_HOTKEY message reaches the app |
| `test_gestures.py` | Palm / fist / thumbs up / peace / pointing from 21 points (also mirrored and scaled), hold time, flicker, refractory, only the user's hand counts, nod and shake only when armed, look away after the delay but not looking down, real hand models run |
| `test_settings_window.py` | Every page paints, controls save settings, outside changes show up, theme switch, window destroyed on close, first-time face setup, alert → toast, short quick menu |
| `test_preview.py` | No-focus window flags, painting, drag/resize/minimum size, buttons, full app start → menu → hide/show → settings saved, drawing/deleting ignore zones (with mirror), Ctrl+wheel zoom, Ctrl+drag pan |

### Real-camera measurement

```bat
python tools\measure.py            :: ~5 min: startup, visible, hidden, motion, opt-in release
python tools\measure.py --long 30  :: adds a 30-minute visible soak
```

Runs the real app with your webcam (and a throw-away config) and prints CPU
(% of the whole machine, Task Manager scale) and RAM for each phase.

### Synthetic benchmark (separates DeskGuard's cost from your camera driver's)

```bat
python tools\bench_synthetic.py --seconds 60
python tools\bench_synthetic.py --seconds 60 --motion --fps 15
python tools\bench_synthetic.py --seconds 30 --hidden
```

### Manual checklist on your PC (record the results)

Start with `python main.py --diag` or `DeskGuard.exe --diag`. Resource lines are
written to the log 10 s after start and then every minute. Task Manager's
**Memory** column corresponds to the `private` value.

| Check | How | Result |
|---|---|---|
| RAM after start | Log line at ~10 s | |
| RAM after 30 min | Log line at ~30 min | |
| CPU, preview visible | Average of log lines | |
| CPU, preview hidden | Hide it, wait 3 min | |
| Disconnect recovery | Unplug USB cam → amber "reconnecting" → replug → green within ~10 s | |
| Keyboard focus | Type in Notepad while clicking, dragging and resizing the preview: typing must continue in Notepad | |
| Stays on top | Open or maximise Chrome, VS Code, Outlook | |
| Camera in use | Open the Windows Camera app first, then DeskGuard → clear error message, no crash | |
| Multi-monitor | Move the preview to a second screen, quit, undock, restart → appears on a visible screen | |

---

## 6. Measured performance

**Version 1.5.0 – CCTV privacy mode** – synthetic camera, both of this PC's screens, 20 s
per phase, running from source:

| Phase | CPU | Private | Working set |
|---|---|---|---|
| Privacy mode off | 0.32 % | 46.4 MB | 76.0 MB |
| On, Balanced, idle (includes the fade-in) | 0.52 % | 61.7 MB | 111.8 MB |
| On, Strong, idle | 0.35 % | 61.7 MB | 111.9 MB |
| Toggled on/off twice a second (39 toggles, no errors) | 1.17 % | 56.0 MB | 92.9 MB |
| Off again (overlays freed) | 0.31 % | 56.0 MB | 92.9 MB |

The layer is drawn once and composited by Windows on the GPU, so it adds no measurable CPU while idle.
Each overlay window holds a full-screen buffer (≈8 MB per 1080p screen) while on; they are freed when
the mode is turned off (≈10 MB of Qt/allocator caches stays until DeskGuard restarts).

**Version 1.4.0** – synthetic 30 fps camera (so the camera driver's own cost, ≈0.3–0.5 %, is not included),
a simulated face for "you" (so the face models' cost, measured in 1.3 as ≈+0.4 % CPU and +16 MB, is not
included either), real outline and hand models, 20 s per phase, running from source:

| Phase | CPU | Private | Working set |
|---|---|---|---|
| Everything off | 0.53 % | 60.6 MB | 92.2 MB |
| Watch my back with body outline | 1.47 % | 97.0 MB | 133.8 MB |
| Watch my back, body outline off | 0.63 % | 62.5 MB | 100.6 MB |
| + hand gestures (searching for a hand: worst case) | 2.75 % | 116.0 MB | 153.8 MB |
| + face gestures and look away | 2.70 % | 116.0 MB | 153.9 MB |
| Everything on, preview hidden (background mode) | 1.88 % | 115.9 MB | 153.9 MB |
| Everything off again (models unloaded) | 0.64 % | 62.8 MB | 101.1 MB |

Per check on this CPU (one thread): body outline ≈29 ms (3×/s), palm detector ≈45 ms (2.5×/s, only
while no hand is followed), hand points ≈21 ms (6×/s while a hand is followed), face detection ≈20 ms.
Not yet measured: a real person in front of the camera, and a 30-minute run with everything on.

**Version 1.3.0** – HP Wide Vision HD Camera, 640×360, 10 fps, preview visible, running from source
(scripted run on this PC, 15–30 s per phase; CPU is % of the whole machine):

| Phase | CPU | Private | Working set |
|---|---|---|---|
| Watch my back off | 0.85 % | 60.9 MB | 100.7 MB |
| Watch my back on (models loaded, 3 checks/s) | 1.25–1.35 % | 77.1 MB | 119.9 MB |
| Turned off again (models unloaded) | 0.87 % | 63.7 MB | 104.0 MB |
| Built `DeskGuard.exe`, Watch my back on, 10 s after start | 1.85 % | 69.5 MB | 113.6 MB |

Face detection takes about 20 ms per check on this CPU, and a recognition about 55 ms, run only for
new faces and then every 3 s per face. Nobody was in front of the camera during this run, so the
recognition cost isn't included; a 30-minute run with Watch my back on is still to be done.

**Earlier versions:**

Measured on version 1.1.0 (Windows 11 Pro, Intel 12th gen, HP Wide Vision HD
Camera, 640×480, 10 fps) with `tools\measure.py`; not yet re-measured for 1.2.0
at 640×360. *Private* is Task Manager's **Memory** column.

| Phase | CPU | Private | Working set |
|---|---|---|---|
| Startup (first 15 s) | 1.1 % | 58.5 MB | 92.9 MB |
| Preview visible, 10 fps | 0.9 % | 58.4 MB | 92.8 MB |
| Visible + motion detection | 1.0 % | 58.3 MB | 94.1 MB |
| Hidden (camera open, default) | 0.34 % | 58.1 MB | 92.7 MB |
| Hidden, camera released (opt-in) | 0.00 % | 54.3 MB | 90.6 MB |
| After 30 min visible (+ one camera reopen beforehand) | 1.0 % | 69.0 MB | 100.4 MB |
| Built `DeskGuard.exe`, 20 s after start | — | 53.6 MB | 89.6 MB |

The 30-minute row ran in the same process right after the opt-in
camera-off test, so it includes one camera reopen (≈6 MB, see *Known
limitations*). The remaining ≈5 MB growth over 30 minutes is allocator and
driver noise; a longer soak is needed to rule out a slow leak.

Version 1.0.0 on the same machine used **435 MB** private memory: OpenBLAS and
OpenCV each started a thread per CPU core with its own buffers. Version 1.1.0
limits them to one thread, which cuts private memory by about 87 %. The camera
also opens in under 1 s (previously 2.5–3.5 s), and keyboard focus stayed with
the foreground app (checked with `GetForegroundWindow`). The one-folder build
shrank from 184 MB to 152 MB.

## 7. Known limitations

- **CCTV privacy mode** reduces how readable your screens are in recordings; it can't hide them from a
  camera while showing them to you (see *CCTV privacy mode* above). Stronger settings also make the screen
  less pleasant for you – use the lowest one that works. Exclusive-fullscreen apps (some games, PowerPoint
  slideshows) can cover the layer, and other always-on-top windows may briefly appear above it until
  DeskGuard re-asserts its position (every 4 s). A "frosted" Windows-blur effect was considered and left
  out: its strength can't be adjusted and would make the screen hard to read for you too.

- **Gestures** need your hand clearly in view, in reasonable light, held still for about a second. Hand
  gestures are the heaviest feature (see *Measured performance*), so they are off by default.
- **Look away** can't tell "turned to talk to someone" from "turned to look at another monitor" – that's
  why it is opt-in with an adjustable delay.
- **Body outlines** cover people only: a large object moved behind you is no longer reported (with the
  outline switched off, the older background check may report it until it fades in about a minute).
- If someone stands directly behind you and their body merges with yours below your head line, that
  part is treated as you; their face (or anything above your head) still gets them noticed.

- **Watch my back** needs reasonable light and a mostly frontal face to recognise faces. Someone
  standing in profile is caught only by the "person without a visible face" check.
- Your body outline follows your face. If you leave and someone else sits in your seat with their face
  hidden, they are treated as you until a face is seen.
- If someone stands directly behind you, most of them is inside your body area; their face (usually
  above yours) is what gets them noticed.

- **RAM:** about 55–60 MB private and 90–95 MB working set. That's inside the
  30–60 MB target for Task Manager's Memory column, but the working set
  includes shared Qt, OpenCV and driver DLL pages, which can't go much lower
  with Python + Qt + OpenCV.
- **DirectShow leak:** every time a camera is opened or reconfigured,
  DirectShow/OpenCV leaks about 6 MB that is never freed (measured with plain
  OpenCV, no DeskGuard code involved). DeskGuard keeps the camera open,
  configures it once, and never sets FPS. Reopens still happen on pause/resume,
  camera or resolution changes, reconnects, and the opt-in camera-off-when-hidden
  option. Restarting DeskGuard returns the memory.
- **Media Foundation:** the `opencv-python-headless` wheel doesn't ship its
  MSMF plugin, so DirectShow is the only backend in practice.
- **Always on top:** exclusive-fullscreen apps (some games, PowerPoint slideshow),
  the Start menu and admin-elevated windows can still appear above DeskGuard.
  That's a Windows rule.
- **Camera in use:** many webcams allow only one app at a time through
  DirectShow. If Teams or Zoom is using the camera, DeskGuard shows an error
  and retries.
- **Rounded corners** need Windows 11. On Windows 10 the preview is square.
- **Menus:** an open right-click menu takes the keyboard until it closes. That's
  the only time DeskGuard has focus.

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| "Can't open …" | Close other camera apps. Then check *Settings › Privacy & security › Camera*: **Camera access** and **Let desktop apps access your camera** must both be on. |
| Black image | Lens cover or privacy shutter closed, or another app is holding the camera. |
| Wrong camera | Settings → Camera → pick it. The choice is remembered by name. |
| 1080p is choppy | Use 640×360. The preview is tiny, so higher resolutions only cost CPU and USB bandwidth. |
| Image is mirrored the wrong way | Right-click → Mirror image (toggle). |
| Motion alerts when I move | Turn on Watch my back, or right-click → Edit ignore zones… and draw over yourself. |
| "Couldn't check for updates" | Offline, behind a proxy that blocks GitHub, or GitHub's hourly limit was reached – try again later or download from the releases page. |
| Update didn't reopen DeskGuard | Start it from the Start menu; the installer's log is in `%LOCALAPPDATA%\DeskGuard\updates\install.log`. |
| Ctrl+Alt+P does nothing | Another app already uses it: Settings → CCTV privacy → *Keyboard shortcut* shows this; click it and press another combination. |
| Screen looks grainy / dim | That's CCTV privacy mode: press your shortcut, or choose the *Light* preset or a lower opacity. |
| A gesture isn't recognised | Settings → Gestures → *Try it* shows what DeskGuard sees. Face the palm to the camera, keep the hand near your body, and hold still for a second. |
| Gestures fire by accident | Change that gesture's action to *Do nothing*, or turn hand gestures off. |
| Alerts about me | Settings → Watch my back → Your face → **Set up again** in your usual light, or set Face matching to *Relaxed*. |
| No alert when someone stands behind me | Check the delay (Settings → Watch my back), that their face is lit, and that "Also detect people whose face isn't visible" is on. |
| Face setup says "Only one face" | Make sure nobody else is in view while you set it up. |
| "This camera has no settings dialog" | The camera isn't using DirectShow, or its driver has no property sheet. |
| Preview lost off-screen | Right-click the tray icon → Settings… → Window & app → Reset, or start with `--reset`. |
| "Already running" | Look for the DeskGuard icon in the tray (it may be in the ^ overflow area). |
