# mk-live-quest — project notes for a later blog post

Working title ideas:
- "I tried to drive a real Mario Kart from inside a VR headset"
- "Mario Kart Live, no Switch, in VR: driving a physical kart from a Quest 2"
- "The kart is real. The driver is in VR."

Started: 28 December 2026, evening (America/Los_Angeles)
Author: Alan Renouf, with Data (Muse)
Status: **Test A (Quest 2 capability test) built and awaiting a real-device run.
Test B (real kart) blocked on hardware confirmation. Mock app not yet started —
it is gated on Test A passing.**

---

## The idea

Alan found [mk-live](https://github.com/xmrius/mk-live) and asked a simple
question: with something like this, can we view the kart's camera stream live
and use controllers to control the karts?

Follow-up question, same evening: could we get it working on a Quest 2?

That is the whole project: put the driver *inside* the kart's camera view, in
VR, steering a physical kart around the real house with the Quest controllers.

## What mk-live is (verified from the repo, 28 Dec 2026)

- Drives **Mario Kart Live: Home Circuit** karts **without a Nintendo Switch**.
- A Raspberry Pi 4/5, Steam Deck, or Debian 13 / Ubuntu 24.04+ PC becomes the
  base station. It needs a **USB Wi-Fi stick with AP mode** — tested hardware is
  the Atheros AR9271 (e.g. TP-Link TL-WN722N **v1 only**, or ALFA AWUS036NHA).
  The built-in Wi-Fi stays free for the home network.
- It builds on the OpenKart SDK: the base station runs the access point,
  pairing and kart connection. mk-live adds video and telemetry forwarding
  (in `patches/`).
- Video path: kart → Wi-Fi → base station → UDP 19001 video / UDP 19002
  telemetry → `video_worker.py` reassembles the H.264 stream and re-encodes it
  for low-latency WebCodecs playback in the browser (MJPEG fallback, port 9001).
- Cockpit: `drive_web.py` serves a browser cockpit on port **9000** —
  ~60 ms quoted camera latency, gamepad / keyboard / touch controls, battery
  and signal status, one-click pairing, and live IMU instruments (compass,
  G-meter).
- Drive commands go over a WebSocket. There is a **deadman switch: the kart
  stops 0.6 s after the browser goes quiet**. Important safety property for
  anything we build on top — if the headset freezes or the session drops, the
  kart stops.
- Pairing is by QR code held up to the kart's camera. A kart remembers only
  **one** base station, so moving a kart between a Switch and mk-live means
  re-pairing each time.
- Project maturity, as of 28 Dec 2026: created 27 Sep 2026, 11 stars, 3 forks,
  4 commits, 1 release. Very new. Treat claims as plausible, not proven.

Kart controls in the stock cockpit (from `src/mk_live/static/hud.js`):
- One 60 Hz input loop merges gamepad, touch and keyboard into a single
  command `{t, s, b}` — throttle and steering in the range −127..127, plus a
  brake-light flag. Commands are sent at most at 30 Hz.
- Standard gamepad mapping: `axes[0]` = left stick X (steering),
  `buttons[7]` = R2 (analogue throttle, capped at 90), `buttons[6]` = L2
  (reverse), `buttons[0]` = A (boost, full 127), `buttons[5]` = R1 (brake light).
- Keyboard: arrows/WASD, Shift = boost, Space = brake. Touch: left half of the
  screen steers, right half throttles.

## The Quest 2 question — split in two

### 1. Quest 2 as the base station: no

The Quest cannot run mk-live itself. It has no USB Wi-Fi AP stick, no patched
hostapd, no Linux services, and Horizon OS offers none of those. The Pi / Deck
still has to exist. The Quest's job is only the cockpit.

### 2. Quest 2 as the cockpit: yes, plausibly — with two known problems

**Problem 1: WebCodecs needs a secure context.**
Browsers only expose WebCodecs on HTTPS or `localhost`. Open the cockpit from
another device at a plain LAN address (e.g. `http://192.168.1.50:9000`) and the
low-latency path silently disappears; mk-live falls back to MJPEG with
noticeably more delay. The stock workaround is an SSH tunnel to `localhost`,
which a Quest cannot conveniently do.
*Our fix, planned:* serve the cockpit over HTTPS from the Pi (local
certificate, or Tailscale HTTPS), so the Quest gets a secure context and the
WebCodecs path returns.

**Problem 2: Quest Touch controllers are not standard gamepads in a 2D page.**
mk-live reads `navigator.getGamepads()` and looks for `mapping === 'standard'`.
In a flat browser page, Quest Touch controllers act as pointers, not gamepads.
They only expose a proper gamepad object through the **WebXR Gamepads
Module**, inside an active XR session, as `XRInputSource.gamepad`.
And the mapping is different — `xr-standard`, not `standard`:
- `axes[2] / axes[3]` = thumbstick (not `axes[0] / axes[1]`)
- `buttons[0]` = trigger, `buttons[1]` = grip/squeeze,
  `buttons[3]` = thumbstick press, `buttons[4]` = A/X, `buttons[5]` = B/Y

*Our fix, planned:* a small patch to `hud.js`, not a rewrite. The 60 Hz merge
loop already combines input sources into one command, so we add one more
source that translates XR input into the same `{t, s, b}` shape:
right thumbstick → steering, right trigger → throttle,
left trigger/grip → reverse, A/X → boost.

**Alternative route noted, not chosen (yet):** do it natively in Virtu-Arcade.
Its OpenXR code already reads sticks and triggers, so it could send the same
WebSocket drive commands while a WebView shows the video. More work; only
worth it if the browser route fails on the real headset.

## Test plan (agreed 28 Dec 2026)

Alan's rule applies throughout: **real-device play is the proof.** Nothing
below counts as working until it has run on Alan's actual Quest 2.

### Test A — Quest 2 capabilities, no kart needed

A single diagnostic web page, built 28 Dec 2026:
`test/index.html` in this repo (6,601 bytes).

It checks, in order:
1. Secure context + WebCodecs: `VideoDecoder.isConfigSupported` for
   H.264 1280×720, hardware preferred, plus a canvas render check.
2. Standard gamepad: live `navigator.getGamepads()` readout (bonus path —
   a Bluetooth controller paired to the Quest).
3. WebXR: `immersive-vr` support, then inside a session it reads every
   `XRInputSource.gamepad` per frame, computes the mk-live drive command from
   the right controller, and displays it live.
It ends with a Copy Results button that produces a JSON summary to paste back
into chat.

**Pass criteria (all three):**
- Section 1: PASS
- Section 3: PASS (immersive-vr supported)
- Drive command shows ACTIVE (non-zero t or s) when the right thumbstick /
  trigger are used

Distribution note / failure log:
- First distribution attempt, 28 Dec 2026: uploaded the page to Muse file
  storage for an HTTPS link. The link expires 30 Dec 2026, 22:16 Pacific, and
  the file is served as a download type (`application/octet-stream`), so Quest
  Browser may download it instead of rendering it. If that happens, re-host as
  a proper web page. Record the actual outcome here after the run.
- Result: _(pending — awaiting Alan's run on the Quest 2)_

### Test B — real kart end-to-end

Hardware (updated 28 Dec 2026, 22:17 PT — Alan confirmed):
- [x] Mario Kart Live: Home Circuit karts — **Alan has 2 karts**
- [x] A Raspberry Pi — **Alan has a Pi** (model not yet stated; Pi 5 is
      preferred, a Pi 4 is close to its limit re-encoding video)
- [ ] An AR9271 USB Wi-Fi stick — **not yet confirmed; this is now the only
      missing piece for Test B**

Two karts raises a question the stock project does not document: one base
station appears to pair with one kart. Whether one Pi + one stick can run
both karts (in turn, or at once), or whether two-kart driving needs a second
Pi + stick, is an explicit Test B question — and, if it works, the best
material in the whole project: two drivers, two headsets, one living room.

Steps when hardware is confirmed:
1. Install mk-live on the base station (`install/install.sh` or
   `install/steamdeck.sh`), pair the kart via the QR wizard.
2. Confirm the stock cockpit drives the kart from a laptop/phone first —
   isolate base-station problems from Quest problems.
3. Open the cockpit on the Quest 2 (2D panel). Expect MJPEG latency.
   Try a paired Bluetooth controller for driving.
4. Apply the HTTPS fix; confirm WebCodecs returns and measure latency
   (mk-live ships `tools/latency_meter.html` for glass-to-glass measurement).
5. Apply the WebXR `hud.js` patch; drive with Touch controllers in VR.

## If Test A passes: the mock app

Deliberately small. Scope agreed in advance so it stays a mock:
- A WebXR page (vanilla JS, no framework for v1) that:
  - shows the kart video as a large quad in front of the driver
    (MJPEG first; WebCodecs once served over HTTPS),
  - reads XR controllers using the xr-standard translation above,
  - sends `{t, s, b}` over the same WebSocket protocol as `drive_web.py`,
    at the same rates, respecting the 0.6 s deadman behaviour,
  - displays one status line: connected / driving / stopped.
- No menus, no telemetry instruments, no pairing UI in v1. Those already exist
  in the stock cockpit; the mock only proves *VR driving*.

## Open questions

- Latency in VR: is MJPEG latency low enough to drive by, or is WebCodecs
  mandatory? (Test B, step 3 vs 4 answers this.)
- Comfort: a fixed video quad vs a head-locked view vs a cockpit frame —
  which causes least discomfort when the kart turns but the head does not?
- Range: how far from the AR9271 stick does the kart stay drivable in this
  house? Signal strength is in the telemetry, so this is measurable.
- One kart per base station appears to be the design. Multi-kart (two drivers,
  two headsets) is undocumented upstream — park it.

## Blog material — raw bits not to lose

- The one-line origin: a GitHub link and "do you think we can view the stream
  live and use the controllers to control the karts?"
- The deadman switch is the detail that makes this feel safe to try in a
  living room: let go / crash / headset off = kart stops in 0.6 s.
- The two-problems structure (secure context, xr-standard mapping) is the
  technical heart of the post. Both are "the browser is doing exactly what it
  is supposed to do" problems, not bugs in mk-live.
- Numbers to capture during Test B: quoted ~60 ms (localhost WebCodecs),
  measured MJPEG latency on Quest, measured WebCodecs latency on Quest after
  the HTTPS fix, drive-command rates (60 Hz merge, 30 Hz send).
- Photos/video to get: kart POV from the headset, third-person shot of Alan
  wearing the Quest steering a kart he cannot directly see, the pairing QR
  moment.
- Honesty box for the post: mk-live is an independent interoperability
  project, not affiliated with or endorsed by Nintendo; it contains no
  Nintendo code, keys or game data (per its own disclaimer).

## Log

- **2026-12-28 22:11 PT** — Alan shares xmrius/mk-live; asks whether live
  viewing + controller control is possible. Verified from the repo: yes,
  that is exactly what it does (Pi/Deck/Linux base station, browser cockpit).
- **2026-12-28 22:12 PT** — Alan: "Do you think we could get it working on a
  quest 2?" Analysis: base station no, cockpit yes with the HTTPS and WebXR
  patches above. Read the actual `hud.js` gamepad code and the WebXR
  gamepads spec to confirm the mapping mismatch.
- **2026-12-28 22:15 PT** — Alan: "Let's test it and then if it passes the
  test we can write a simple mock app." Test A page built; hardware for
  Test B asked about (awaiting answer via the options in chat).
- **2026-12-28 22:16 PT** — Alan: keep notes in a Markdown file for a later
  blog post, and create a Git repo to share the project. This file started.
  Repo creation via the GitHub connector **failed** the same evening:
  GitHub returned 403 "Resource not accessible by integration" — the Muse
  GitHub App installation cannot create repositories. The local project is
  complete and ready to push; creation needs either Alan to create an empty
  repo named `mk-live-quest` on github.com (then tell Data, who will push),
  or a browser session signed in as Alan to create it.
- **2026-12-28 22:17 PT** — Alan confirmed: **2 karts and a Pi** on hand.
  Only the AR9271 stick remains unconfirmed for Test B. Pi model still to
  confirm (4 vs 5 matters for video re-encoding).
