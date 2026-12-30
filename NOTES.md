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
- [x] A Raspberry Pi — **Alan has a Pi 5** (confirmed 28 Dec 2026, 22:25 PT,
      when he asked which stick to buy for it; the Pi 5 handles the video
      re-encoding easily)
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

## Why the AR9271? (asked by Alan, 28 Dec 2026)

Short answer: it does not strictly have to be one — it is mk-live's *tested*
adapter. The README wording is "a USB Wi-Fi stick with AP mode (tested:
Atheros AR9271)".

The real requirements, in order:
1. The kart never joins normal Wi-Fi. The Switch creates a special local
   access point using Nintendo's LP2P protocol (SwitchBrew), and the base
   station has to impersonate that AP. OpenKart does it with a **patched
   hostapd**, so the adapter/driver must cooperate with that patched hostapd.
2. The adapter must do **AP mode under Linux via mac80211/hostapd**. Many USB
   sticks are client-only in Linux, or need out-of-tree vendor drivers that
   break on kernel updates.
3. AR9271 (driver `ath9k_htc`) is mainline Linux with open firmware, supports
   station / monitor / AP modes (AP limited to 7 stations by firmware —
   plenty for 1–2 karts), needs no driver build on Pi OS, and the detachable-
   antenna models give useful range. Predictable is the whole point.
4. A separate USB stick also leaves the Pi's built-in Wi-Fi free for the home
   network, per the install guide.

Proof it is not magic silicon: a separate two-kart prototype recipe by Seth
Robinson (Pastebin, "MKLive on Steamdeck recipe", found 28 Dec 2026) reports
**both karts paired and running together** on a Steam Deck using its built-in
**RTL8822CE** Wi-Fi — no AR9271. It also reports Bluetooth controllers caused
substantial camera loss in that setup, and recommends wired controls when
diagnosing camera problems. Status: reported by a third party, not verified
by us. It answers our two-kart question in principle — one AP *can* run both
karts, with per-kart stream state and input deadlines — and gives us a second
architecture to study for the mock app.
Local note: if Alan already owns any USB Wi-Fi stick, check its chipset and
`iw list` AP support on the Pi before buying anything.

## Prior-work research (28 Dec 2026, 23:13 PT)

Full report: `~/workspace/research_notes/mk-live-quest-vr-prior-work-20261229-0711/report.md`

- **Headline: nobody has done this.** No evidence found — across GitHub,
  Reddit, YouTube, blogs and forums — of a Mario Kart Live kart driven from
  a Quest or any other VR headset, by any method. No VR/FPV mod for the
  karts at all. mk-live itself has zero VR/Quest/WebXR mentions, no open
  issues or PRs on the topic, and OpenKart's example UI is a flat page.
  Defensible blog claim: **first Quest/WebXR cockpit for Mario Kart Live** —
  but not "first VR RC car": KOBOTIX sells exactly that experience (Real
  Racer XR, Quest 3) for a different car.
- One near-miss, unverified: a Sep 2025 Instagram reel (TheSushiDragon)
  shows karts "controlled by online viewers" with the streamer wearing an
  unidentified headset — remote viewing, not VR driving.
- **Design findings that change the mock app (from Quest FPV/teleop work):**
  1. WebXR needs a secure context. A self-signed HTTPS click-through on
     Quest reportedly *disables* WebXR — the proven route is `adb reverse`
     + localhost, or a properly trusted cert. Plain HTTP from the Pi will
     not be enough.
  2. Present video as a **WebXR media layer**, not a textured quad — Meta
     documents lower overhead and better image quality; H.264 is
     hardware-decoded on Quest (AV1 is not, on Quest 2).
  3. WebCodecs in Quest Browser demonstrably works: an existing project
     (Zoth VR Desk) streams 1080p60 H.264 through its VideoDecoder inside
     WebXR — so Test A's core assumption has a working precedent.
- Closest comparables for the blog: KOBOTIX Real Racer XR (Quest 3, native,
  ~100 ms), Jeffy FPV Robot (Quest 3, WebXR + WebRTC stereo, Jetson), a
  Tartu thesis build (Donkey Car in Quest 2, ~40 ms at 320×240), a WPI
  project that evaluated WebXR for a Pi car and chose Unity instead, and an
  IEEE paper on Quest 3 WebXR teleoperation (median ~16 ms, spikes >100 ms).

## Adapter research #2 — Pi 5 AP options and the UniFi question (28 Dec 2026, 23:22 PT)

Full report: `~/workspace/research_notes/pi5-wifi-adapters-local-ap-mk-live-20261229-0717/report.md`

- **UniFi: definitively no.** Zero reports anywhere of a UniFi/commercial AP
  or router impersonating the Switch AP. Mechanism now pinned down: the
  kart link is **not WPA at all** — Nintendo's LP2P uses a random 32-byte
  PSK installed directly as a **static CCMP key** for all data frames, with
  no 4-way handshake, plus Nintendo vendor elements (OUI 00:22:aa) in
  beacons and probe responses. OpenKart's entire hostapd patch adds one
  option, `static_ccmp_key`. No UniFi setting can reproduce any of that;
  failure is at layer 2, so SSID cloning/VLAN tricks cannot work. UniFi's
  role stays as the Pi's uplink and the cockpit's network.
- **Pairing detail (blog gold):** the QR code is only 62 bytes — a 16-byte
  pairing seed, a 32-byte pairing SSID, a channel. The real game-network
  credentials are handed to the kart afterwards over that throwaway pairing
  network and stored in its NVRAM; the kart then probes only for that SSID.
- **Non-AR9271 kart-verified adapters exist — but never on a Pi:** Intel
  AC 9560 (laptop, iwlwifi; OpenKart's own PROTOCOL.md) and the Steam Deck
  LCD's built-in RTL8822CE (rtw88; two karts at once). No kart report for
  Pi built-in Wi-Fi, mt76, rt2800usb or Realtek USB.
- **What the patch demands of a driver:** the static key is installed via
  the driver's key call with no handshake — in-kernel mac80211 drivers are
  the credible class; FullMAC (the Pi's brcmfmac) and out-of-tree Realtek
  vendor drivers are the risk class.
- **Ranked options for our Pi 5:** ① AR9271 (only kart-verified USB) →
  ② MT7612U / ALFA AWUS036ACM (Pi 5 AP-verified generally, in-kernel mt76,
  still sold new — best non-AR9271 bet, unproven with a kart) → ③ RT5370
  dongle (Pi 5-verified, 2.4 GHz only, matches the kart, cheap) →
  ④ Pi 5 built-in Wi-Fi (works as a normal AP; kart use is a free experiment
  with the FullMAC key-install risk) → ⑤ MT7921AU → ⑥ RTL8812AU.
  Non-options: RTL8188-based nano dongles (no AP mode in-kernel),
  RTL8812BU/8822BU for AP mode.
- Test B implication: when the Pi is set up, trying the built-in Wi-Fi
  first costs nothing; if the static key install fails, the AWUS036ACM is
  the evidence-backed purchase, ahead of hunting scarce AR9271 stock.

## Pi setup begins (28 Dec 2026, 23:26 PT)

- **Correction:** Alan was right — Muse *does* have SSH access to the
  Alienware over Tailscale (granted during the VCF lab work in December and
  used since; wrapper `~/workspace/home-lab-vcf/alienware-ssh.sh`, user
  `alan-renouf` at 100.81.48.19 via the tailnet proxy). Verified live
  23:26 PT: Ubuntu, kernel 7.0, 240 GB free, `dd`/`xz`/`curl` present. The
  earlier "Alienware is not paired" answer was wrong — it is not a paired
  device, but SSH is the actual route. Mac imaging plan discarded.
- Plan: prepare the card *on the Alienware*. Muse stages everything that
  needs no root (image download + checksum, first-boot config), Alan runs
  one `sudo` flash command (sudo needs his password, interactively, on the
  Alienware — Muse cannot supply it), then Muse verifies the card over
  SSH before it goes into the Pi 5.
- Image chosen: Raspberry Pi OS Lite 64-bit, Trixie, 2026-12-24 build —
  download to `~/kartpi/` on the Alienware started 23:27 PT.
- First-boot config planned: hostname `kartpi`, SSH on with Muse's key
  authorised for the Pi user (no password needed for first login; Alan sets
  his own password locally on the Alienware for the userconf file, and the
  UniFi WPA key is entered the same way — neither passes through chat).
- **Ready for the morning (prepared 23:30 PT, while Alan sleeps):** image
  downloaded on the Alienware and **checksum verified OK**
  (`2026-12-24-raspios-trixie-arm64-lite.img.xz`, 555,581,064 bytes);
  `flash-kartpi.sh` written, staged in `~/kartpi/` and syntax-checked — it
  refuses internal disks and anything under 7 GB, requires a removable USB
  target and a typed YES, writes the image, then injects: `ssh` flag,
  `userconf.txt`, hostname `kartpi`, a NetworkManager connection for the
  home UniFi Wi-Fi, US regulatory domain, Muse's SSH key, and a one-shot
  first-boot service that sets the regdom live and re-checks the key.
  mk-live, OpenKart and patched-hostapd sources cloned to `~/kartpi/src/`.
  Alan's morning steps (password + Wi-Fi entered locally on the Alienware,
  never in chat; one sudo flash command; card into Pi; "the Pi is booting")
  are in `~/kartpi/README-tomorrow.md`, mirrored at
  `workspace/mk-live-quest/pi/README-tomorrow.md`. Local project folder is
  not itself a git checkout — repo updates to be pushed later.
- **29 Dec 2026, 11:56 PT — flash attempt 1 blocked by hardware, script
  simplified.** Alan plugged a USB key in and said "do it for me". Checks:
  no new block device on the Alienware; kernel log shows the key failed to
  enumerate at 11:54 on hub port 1-4.4 (descriptor read error -110, "unable
  to enumerate") — the hub the Reachy Mini hangs off. He needs to re-seat
  it in a port on the laptop itself. Also, his README homework
  (userconf.txt / wifi.txt) was never done, so the flash script was
  rewritten to need **no inputs at all**: it reads SSID + PSK from the
  Alienware's own active NetworkManager Wi-Fi connection (as root, PSK
  never printed), and creates the Pi user directly on the card — key-only
  login (Muse's key), locked password, passwordless sudo, with the
  first-boot service as a safety net that recreates the user if missing.
  Alan can set a Pi password later with `sudo passwd alan`. Updated
  scripts re-staged to `~/kartpi/` and syntax-checked 29 Dec. His one
  irreducible action remains: run `sudo ~/kartpi/flash-kartpi.sh` himself
  (sudo password + device name + YES) — Muse's SSH is key-only BatchMode
  and cannot answer a sudo prompt.
- **29 Dec 2026, 12:01 PT — USB key visible.** Re-seated directly in the
  laptop: /dev/sdb, SanDisk 3.2Gen1, 460.3 GB, removable USB. Contents
  checked before any erase: only SanDisk factory software (1.9 MB) —
  effectively blank, safe to overwrite. Alan told the target is `sdb`;
  awaiting his run of the flash command.
- **29 Dec 2026, 12:09 PT — card flashed.** Alan ran the script ("done").
  Verified from the Alienware over SSH: /dev/sdb now carries the correct
  Pi OS layout — sdb1 vfat labelled `bootfs`, sdb2 ext4 labelled `rootfs`,
  device timestamps 12:05. File-level verification from Muse's SSH login
  is not possible (card device nodes are root:disk 660 and the login is
  not in the disk group; udisks mount refused without a polkit agent) —
  but the script runs under `set -euo pipefail`, so reaching its DONE line
  means every configuration write succeeded. The decisive test is the
  boot itself: next step is Alan putting the stick in the Pi 5 and
  powering on, then Muse finds `kartpi` on the LAN from the Alienware
  and SSHes in with the pre-loaded key.
- **29 Dec 2026, 12:14–12:25 PT — Pi plan paused by hardware; Alienware
  bench test instead.** The flashed stick is USB-C; the Pi 5's USB-C port
  is power-only and its data ports are USB-A, so the stick cannot be used
  in the Pi without a C-to-A adapter or a microSD re-flash. Alan chose
  the Alienware-as-bench-test route and wired it into the MikroTik CRS304.
  Diagnosis (voice call): ethernet link up at 1 Gb, but no DHCP — only a
  link-local address. MikroTik bridge host table (checked live via the
  Alienware, creds via credlib) shows the Alienware's ethernet MAC
  (E4:B9:7A:E7:8E:AA) on **ether4, VID 1** — ether4 ("esx4-trunk-spare")
  is already pvid=1, i.e. already an untagged home-LAN port; **no switch
  change was needed or made**. The actual fault is on the Alienware: its
  netplan ethernet profile `netplan-enp111s0` has `ipv4.method:
  link-local`, so it never asks for DHCP. Muse's SSH login cannot change
  NM profiles (polkit: Insufficient privileges — verified). One sudo
  command for Alan: `sudo nmcli con mod netplan-enp111s0 ipv4.method auto
  && sudo nmcli con up netplan-enp111s0`. Helper scripts:
  `pi/mtik_kart_remote.py` (runs on the Alienware as ~/mtik_kart.py) and
  `pi/mtik_kart_run.py`. The flashed USB stick stays ready for the Pi
  whenever an adapter/microSD appears.
- **29 Dec 2026, 12:27–12:33 PT — Alienware wired and ready.** Alan ran
  the DHCP fix: ethernet now holds **192.168.0.44/16** (method auto,
  persisted). Two netplan/NM quirks followed: (1) the wired DHCP lease
  carries DNS (192.168.4.18, .4.2, 8.8.8.8) but **no gateway**, and
  `ipv4.gateway` cannot be set on a DHCP profile ("gateway cannot be set
  if there are no addresses configured"); (2) `ipv4.routes
  "0.0.0.0/0 192.168.4.1"` + route-metric 50 saved into the profile but
  NM/netplan did not apply them, and the table had no on-link subnet
  route for the ethernet at all (first `ip route add` failed with
  "Nexthop has invalid gateway"). Session fix applied by Alan:
  `ip route add 192.168.0.0/16 dev enp111s0` then `ip route add default
  via 192.168.4.1 dev enp111s0 metric 50`. Verified: default route now
  prefers the wire (metric 50 vs Wi-Fi 600), ARP for the gateway is
  REACHABLE on the wire with the same MAC as via Wi-Fi, NAS ping via
  ethernet 0.6 ms, unbound internet ping succeeds. Quirk noted, not
  chased: ICMP bound to enp111s0 toward the gateway/8.8.8.8 gets no
  replies although ARP and real traffic pass — treated as an ICMP
  artifact, data path proven by the other tests.
- **Why the route mattered (installer logic, read 29 Dec):**
  mk-live's `pick_wifi_iface` (install/common.sh) chooses an AP-capable
  Wi-Fi adapter that does **not** carry the default route, USB sticks
  first; it would have died with "No free Wi-Fi adapter" while the
  default route sat on Wi-Fi. With the default on ethernet, the built-in
  radio is free to be picked. The installer renames the chosen adapter
  to `kartap0` by MAC (udev rule), marks it unmanaged in NetworkManager,
  and the machine's Wi-Fi client role ends until uninstall.
- **Alienware radio verified kart-class:** Intel Wireless-AC 9x6x
  ("Thunder Peak", AC 9560 family, iwlwifi) — the same family OpenKart's
  PROTOCOL.md lists as kart-verified — and `iw phy` shows AP and AP/VLAN
  modes supported. OS is Ubuntu 26.04.1 LTS (newer than mk-live's
  documented Ubuntu 24.04+; installer outcome will confirm). Next step:
  Alan runs `cd ~/kartpi/src/mk-live && sudo bash install/install.sh`
  (5–15 min, builds the patched hostapd), then Muse verifies the three
  services and we pair a kart.
- **29 Dec 2026, 12:35–12:37 PT — mk-live INSTALLED on the Alienware,
  unmodified.** Alan asked first whether the script needed altering for
  a PC/built-in adapter: it does not — the installer targets all
  Debian-based systems, has no Pi-specific steps, builds hostapd
  generically over nl80211, and auto-picks the adapter. Alan ran it; it
  completed in about a minute (fast x86 build, packages largely
  present). Verified live by Muse over SSH: all three services active
  (openkart since 12:35:47), `kartap0` UP in AP mode broadcasting the
  pairing SSID `openkart_/68jr50B0uWLBNZd` on channel 6 (2.4 GHz),
  address 169.254.98.65/26, cockpit answering HTTP 200 on port 9000,
  video on 9001, and the openkart API being polled successfully
  (GET /v1/devices 200 every 2 s). The Intel AC 9560-family radio
  accepted the patched hostapd configuration. Next: Alan opens
  http://192.168.0.44:9000 in Chrome on the Mac, powers a kart, clicks
  "Pair kart" and shows the QR code to the kart's camera.
- **29 Dec 2026, 12:40–12:55 PT — pairing fails; evidence gathered.**
  Session 1 (12:42:04): kart e0:f6:b5:a2:e8:0a authenticated and
  associated to the pairing AP; udhcpd sent repeated OFFERs to
  169.254.98.84 with no REQUEST/ACK ever logged; at 12:42:07 the kart
  re-authenticated and re-associated once, then left. No handshake
  (port 5201) contact, no device stored. Daemon timed out to DOWN at
  12:43:10, cycled RUNNING (game SSID), and a second Pair click at
  12:43:20 opened session 2 (SSID openkart-pair_A2SeSVQMlvUe31Cv,
  channel 1). Sessions 2 and its re-display produced **zero**
  association attempts across two 50-second live log watches, even
  after a kart power-cycle. Ruled out by direct verification: the QR
  itself — Muse fetched /api/pairing/qr.png from the web service and
  decoded it (zxing): exactly 62 bytes, seed 63258cab… matches live
  state, SSID matches the live AP, channel 1 matches the live AP, tail
  zeroed. (A channel-race theory — drive_web.py reads the channel from
  the live AP when the QR is fetched — was considered and is not the
  cause for the current code.) Also corrected mid-diagnosis: clicking
  "Pair kart" while already in PAIRING does NOT regenerate the session
  (seed/SSID unchanged, verified). Working theory: association
  (unencrypted management frames) succeeds but the encrypted data path
  under the static CCMP key fails on this iwlwifi/kernel 7.0
  combination, so the kart never receives DHCP offers; later silence
  may be kart-side state or the second kart. Next test: pair the OTHER
  kart alone (first kart off) while Muse watches the log — association
  followed by another DHCP stall would confirm the data-plane theory.
- **29 Dec 2026, 12:54 PT — confound identified: the kart's battery ran
  out.** Alan reported the power ran out on the kart and he is charging
  both karts. A dying battery is a plausible single cause for the later
  sessions' total silence (no scan, no association) and may also have
  contributed to session 1's drop-and-give-up; the data-plane theory is
  therefore **not** confirmed and must be retested with a charged kart.
  The pairing session will lapse while they charge; start a completely
  fresh Pair session for the retest, one kart at a time, Muse watching
  the log live.
- **29 Dec 2026, 13:21–13:26 PT — the missing step found in OpenKart's
  own PROTOCOL.md.** Retest with the second kart (charged ~25 min,
  fresh session 3: seed 66178f92…, SSID openkart-pair_8KfPpxavfQeo7+Ol,
  channel 6) again produced zero association attempts in a 40-second
  watch, and the session-3 QR was again decoded and verified byte-exact
  against live state. PROTOCOL.md (staged clone, docs/PROTOCOL.md,
  "Pairing") states: **a kart already paired with a console ignores
  pairing QR codes unless put into pairing mode** — Nintendo's
  procedure: (1) press the ignition button briefly; (2) wait until the
  red brake light turns off while the blue power light is still
  blinking; (3) press the ignition button again; (4) point the camera
  at the QR code. "Without this, the kart beeps when it sees a QR code
  but keeps looking for its old network." Both of Alan's karts are
  paired to his Switch, which explains the silence of sessions 2–3.
  The same document leaves open whether mk-live's 30-character
  `openkart-pair_…` SSID works (their verified pairing used a
  23-character 'P…' SSID); our session-1 association to the 30-char
  SSID is evidence it is at least accepted for association. Their
  verified host, for reference: Intel Wireless-AC 9560, kernel 6.19 —
  near-identical to the Alienware (AC 9x6x, kernel 7.0). Session 1's
  DHCP stall is still unexplained; the pairing-mode retest will show
  whether it recurs when the kart is properly in pairing mode.
- **29 Dec 2026, 13:35–13:42 PT — monitor capture settles what the kart
  is doing.** The OPENKART_HOSTAPD_LOG route failed: mk-live's bundled
  openkartd does not implement that variable (verified in lp2p.py — it
  launches hostapd with the config path only); the variable belongs to
  the standalone SDK daemon. The line Alan added to mk-live.env is
  inert. Instead Alan ran a 90-second monitor-mode capture (mon0 on
  phy0 + tcpdump → /tmp/kart.pcap, 463 frames). Result: kart 2
  (e8:da:20:92:39:c0, a different MAC from session 1's kart) sent **438
  probe requests, every one for its stored Switch network
  `Go6dUHr-ZrX_6B6A910100d`** — 23 characters starting with 'G', exactly
  as PROTOCOL.md describes — at −44 to −51 dBm (same room, strong).
  Zero frames mentioned openkart; no authentication or association was
  attempted. Conclusion: the kart is healthy and transmitting, but it
  **never accepted the QR code** — it is still bound to its old
  network. Nintendo's official different-console procedure (support
  answer 53121) confirms the timing that matters: brief press to power
  on; **wait until the red brake light turns OFF while the blue light
  is still blinking**; only then press ignition a second time; then aim
  at the code. Alan's observation that the red light "doesn't stop
  flashing until I push the button" suggests his second press came
  before the red light went out, i.e. outside the window. Next attempt:
  fresh Pair session, QR shown fullscreen alone
  (http://192.168.0.44:9000/api/pairing/qr.png) to remove the
  rendering-size variable, strict wait-for-red-off timing, and a second
  monitor capture running to catch the pairing probes appearing.
- **29 Dec 2026, 13:44–13:51 PT — KART 1 PAIRED. The bench test
  passes.** Kart 2 failed a second capture identically (57 probes, all
  for its old network). We switched to kart 1 (charged ~55 min; fresh
  Pair session; QR tab reloaded after the click — the qr.png endpoint
  renders at fetch time, so a stale tab shows a dead session's code;
  capture to /tmp/kart3.pcap). Alan reported "it worked this time" and
  every instrument agrees: daemon state RUNNING; device registered —
  Fuji kart, serial XQW10000314540, MAC e0:f6:b5:a2:e8:0a (the same
  kart as session 1), address 169.254.98.85, character 1 (Mario),
  system firmware 2.4, **battery 4 bars**, signal −46 dBm; station
  associated to the game AP on channel 6 at 54 Mbit/s. The capture
  shows the textbook flow: probes for its own old network
  (`GqzK-Khw0Ra_57A08A01005` — note kart 2's was different,
  `Go6dUHr-…`: the stored SSID is per-console), then 14 probes for the
  pairing SSID, then probes for the game SSID. Conclusions now
  supported: (1) mk-live on a PC with the Intel AC 9560-family radio
  pairs and holds a kart — the static-CCMP data path works on kernel
  7.0, so session 1's DHCP stall is best explained by that kart's
  dying battery (it is the same kart, now at 4 bars, completing
  cleanly); (2) mk-live's 30-character `openkart-pair_…` SSID format
  works for real pairing, answering the SDK's open question;
  (3) kart 2 remains unpaired — its red brake light never presents the
  documented "turns off" window, so the different-console sequence
  never engages; the untried remedy is the Switch-assisted sequence
  (start the game on the Switch so the kart hears its console, then
  second press, then aim at our QR). Next: drive kart 1 from the Mac
  Chrome cockpit at http://192.168.0.44:9000.
- **29 Dec 2026, 13:51–13:54 PT — BENCH TEST PASSED: kart driven with
  live video from the Mac.** Alan reported controls working
  immediately; the camera feed was initially black in the cockpit.
  Server-side checks showed the pipeline healthy throughout: video
  worker decoded 2,988 frames with zero drops, decoder synced,
  latest.jpg returned a live 36 KB JPEG, and the MJPEG proxy stream
  delivered 3.4 MB in 3 s. The fault was the browser tab (loaded
  before pairing completed; the WebCodecs path is unavailable over a
  plain HTTP LAN address in any case). **A refresh fixed it** — video
  live in the cockpit. Worker-side pipeline latency measured at
  171 ms median (MJPEG path). Verdict: a PC base station with the
  Intel AC 9560-family radio pairs a kart, drives it, and streams its
  camera to a browser. The two remaining bench items are kart 2
  (Switch-assisted pairing) and the localhost/SSH-tunnel route for the
  low-latency WebCodecs stream; the Quest 2 Test A page is still the
  gate for the mock WebXR app.
- **Blog asset (29 Dec 2026):** Alan's screenshot of the working
  cockpit — kart camera view of the floor and French doors, HUD all
  green (AP ON, LINK MARIO, DRIVE, VIDEO 30 FPS, battery full, RSSI
  −41 dBm, compass 218°, keyboard input) — saved as
  `images/cockpit-first-drive-2026-12-29.png`. Note for the caption:
  the CABLE indicator is lit; the kart was still on its charging cable
  when the shot was taken.
- **Blog asset (29 Dec 2026):** Alan's 21-second screen recording of
  the first real drive, saved as
  `images/first-drive-cockpit-2026-12-29.mp4` (26.6 MB): throttle to
  100, steering through the room, passing the parked Luigi kart, the
  desk chair and the Arcade1Up cabinet, compass and G-force live
  throughout. This is the proof-of-drive clip for the post.
- **29 Dec 2026, 13:57 PT — Test A is live over HTTPS.** GitHub Pages
  enabled on alanrenouf/mk-live-quest (branch main, root; the first
  attempt in Alan's Mac Chrome was blocked by another extension
  interfering with the page, so it was completed in the cloud
  browser). Test page verified rendering at
  **https://alanrenouf.github.io/mk-live-quest/test/** (HTTP 200,
  text/html). Its checks FAIL in a desktop browser as expected —
  they are Quest Browser questions. Awaiting Alan's real-device run
  and the pasted results JSON.
- **29 Dec 2026, 14:05–14:12 PT — Test A run: two passes, one open
  question; A2 published.** Alan's Quest recording (saved as
  `images/quest-test-a-run-2026-12-29.mp4`) shows Section 1 PASS
  (VideoDecoder H.264 1280×720, hardware preferred, secure context
  true; OculusBrowser 158) and immersive-vr supported with a session
  started — but the drive readout never left `t=0 s=0`, and Alan
  confirmed the controllers stayed at 0 in WebXR. The original page's
  input logic re-reads correctly; its flaw was diagnostic: no record
  of which input sources the session saw, and no feedback perceivable
  while immersed (the end of his recording shows hand tracking, whose
  sources carry no gamepad and would produce exactly this result).
  **Test A2** replaces it at the same URL (commit dae7b95, verified
  live): it censuses every input source (handedness, gamepad, axes,
  buttons) into the results JSON, records peak throttle/steering,
  pulses the right controller on first ACTIVE, and implements the
  left-controller reverse the first page only described. Retest
  instruction: controllers in both hands, woken with a trigger
  squeeze, before tapping Enter.
- **29 Dec 2026, 14:31 PT — TEST A: FULL PASS.** Alan's A3 results
  JSON: `xrDriveActive: true`, **xrPeakT 90** (the full capped
  right-trigger throttle), **xrPeakS −127** (full steering
  deflection); census shows both Touch controllers as
  tracked-pointer sources, profiles oculus-touch-v3, mapping
  xr-standard, left 4 axes/8 buttons, right 4 axes/7 buttons;
  events clean (session-started-with-layer, +2 sources, ended).
  Combined with Section 1 (WebCodecs H.264 hardware, secure context)
  all three agreed criteria are met on the real Quest 2. **The mock
  WebXR app is unblocked** under the scope agreed on 28 Dec (see
  "If Test A passes: the mock app"). Serving design settled by the
  day's evidence: the page is hosted on GitHub Pages (HTTPS, a real
  secure context) and reaches the base station via
  `adb reverse tcp:9000 tcp:9000` on the Alienware with the Quest
  cabled to it — from an HTTPS page, `ws://localhost` and the MJPEG
  on `http://localhost:9000` are treated as trustworthy, so no
  certificate work is needed. The drive protocol could hardly be
  simpler (verified in drive_web.py): WebSocket `/ws`, send JSON
  `{"t","s","b"}`; the server stops the kart on socket close, and
  its drive loop enforces the 0.6 s deadman.
- **29 Dec 2026, 14:32 PT — Mock WebXR cockpit v1 published.**
  Commit 2bc65a8; live and verified at
  https://alanrenouf.github.io/mk-live-quest/mock/ — MJPEG quad
  (canvas texture, status line drawn into the frame's top strip),
  A3's controller translation, drive WebSocket to
  `ws://localhost:9000/ws` at 30 Hz, stop on session end. Alan has
  the first-drive running order: install adb on the Alienware, cable
  the Quest to it, accept the USB-debugging prompt, `adb reverse
  tcp:9000 tcp:9000`, open the mock URL. Kart 1 remains paired, so
  the drive needs no pairing step.
- **29 Dec 2026, 14:36–14:45 PT — adb reverse: port 9000 is taken on
  the Quest itself.** Alan installed adb, cabled the Quest
  (1WMHH815TN0371) and authorised the Alienware. `adb reverse
  tcp:9000 tcp:9000` failed with "cannot bind listener: Permission
  denied" — reproduced from Muse's SSH session, so not a local
  terminal issue; `adb reverse --list` was empty, so the holder is
  something on the headset, not adb. Workaround verified working:
  **`adb reverse tcp:19000 tcp:9000`** (plus tcp:9001→9001), set by
  Muse over SSH. The mock therefore runs at
  `…/mock/?host=localhost:19000`. The Quest shell has neither curl
  nor wget, so the path cannot be probed from inside the headset;
  the page's own status line is the test. Lesson for the write-up:
  on a Quest, expect port collisions and reverse to a high port.
- **29 Dec 2026, 14:46–14:49 PT — first mock run: connected, but the
  video quad is black.** Alan: the page said connected (and
  /drive/status confirms one WebSocket client, target the kart), the
  VR view rendered (blue room), but the screen in it was black. The
  WebSocket reached localhost fine from the HTTPS page, but the
  MJPEG `<img>` from `http://localhost:19000` is the suspect —
  a public HTTPS page pulling an http subresource is exactly what
  Chrome's private-network-access rules restrict, WebSocket or not.
  Fix applied: serve the page itself from localhost too. The mock is
  copied to `~/mklive-mock/` on the Alienware, served by
  `python3 -m http.server 9002` (verified 200, 9,638 bytes), with
  `adb reverse tcp:19002 tcp:9002` added. New address:
  **http://localhost:19002/?host=localhost:19000** — localhost is a
  secure context (WebXR allowed) and every subresource is then
  local-to-local. (Operational note: a `pkill -f "http.server 9002"`
  in the same SSH command line killed the command itself by
  self-matching; the server was restarted with setsid and verified.)
- **29 Dec 2026, 14:54–15:00 PT — root cause found: cross-origin
  canvas taint.** The diagnostic build (v1.1) split the fault
  cleanly. Alan's readouts: the 2D preview showed the kart picture;
  both page images reported the stream live at 1280×720; 50 non-zero
  drive commands were sent in-session; in VR the room turned green
  on steering and held green on the trigger — but there was **no
  quad at all**. Diffing v1 (quad visible, black) against v1.1 (no
  quad) against the code gave it: the MJPEG `<img>` is cross-origin
  (page on :19002 or github.io, video on :19000) and mk-live sends
  no CORS header (verified), so `drawImage` **taints** the 2D
  canvas and WebGL `texImage2D` throws a SecurityError. In v1 the
  call was wrapped in try/catch, so the quad drew with an empty
  (black) texture; in v1.1 the unwrapped throw killed the frame
  before `drawArrays`, so no quad rendered at all. Fix (v1.2): a
  small Python server (`mock/serve.py`) serves the page and
  **proxies /video.mjpg same-origin** from 127.0.0.1:9000 — verified
  streaming (98 KB in 3 s, proper multipart frames). The WebSocket
  needs no proxy; WebSocket has no same-origin rule. v1.2 also
  re-wraps texImage2D and counts texture-upload errors in the debug
  panel. Blog-worthy lesson: in WebXR, video origin plumbing matters
  as much as the render loop, and an unwrapped GL call can make a
  whole object vanish.
- **29 Dec 2026, ~15:01 PT — FIRST VR DRIVE. IT WORKS.** Alan, in
  the Quest 2, with the video quad live in front of him: "Yeah,
  it's working good now." He drove kart 1 from the headset — the
  full chain (Quest Browser WebXR → adb-reverse localhost →
  Alienware mk-live → OpenKart AP → kart, and the camera back the
  same way) proven on real hardware, which was the project's test
  criterion from the start. Per the 28 Dec research, this appears
  to be the first time a Mario Kart Live kart has been driven from
  a VR headset.
- **29 Dec 2026, 15:01–15:04 PT — v1.3, from Alan's first-drive
  feedback.** Two changes, both his: (1) the VR video was upside
  down (the 2D preview was fine) — the v1.1 rewrite had dropped
  v1's flipped V coordinates; restored (bottom verts v=1).
  (2) He asked for stick driving: right thumbstick up =
  accelerate, down = reverse (axes[3], deadzone 0.12, ±90), with
  left/right steering unchanged, the trigger still working when
  the stick is centred, and A/X boost kept. Deployed to the
  Alienware server and verified served; awaiting his confirmation
  run.
- **29 Dec 2026, ~15:03 PT — v1.3 confirmed by Alan: "Yes, working
  great."** He asked for the mk-live web cockpit's instrumentation
  in the VR view, and for a screenshot (the Quest-button + trigger
  method did not work for him; `adb exec-out screencap -p` did —
  3664×1920 both-eyes PNG saved as
  `images/quest-vr-drive-2026-12-29.png`. It caught him mid-drive:
  status strip "driving t=45 s=110", the kart's own nose at the
  bottom of the camera view, video correctly oriented.)
- **29 Dec 2026, 15:03–15:07 PT — v2.0: the instruments build.**
  Data sources verified in the installed source first: the drive
  WebSocket pushes `{"telem": {...}}` IMU snapshots (heading,
  yaw_rate, g_lat, g_long, pitch, roll, ok); `/api/status` carries
  the kart block (character, battery bars, cable, signal dBm) and
  video pipeline latency. The VR HUD is drawn on the same texture
  canvas, now with the video full-frame: top bar = status +
  character + battery icon (bars, CHG while cabled) + signal +
  latency; bottom left = compass heading/cardinal with pitch,
  roll, yaw rate; bottom centre = throttle/steering bars; bottom
  right = G-force dot plot with numeric g. `/api/status` is
  fetched same-origin through a new `/status` route in serve.py
  (a cross-origin fetch would hit the same CORS wall as the
  video). Deployed and verified: page 200 (16,564 bytes), /status
  returning live kart JSON. Awaiting Alan's in-headset check.
- **29 Dec 2026, ~15:11 PT — v2.0 in-headset check + ADB capture
  #2** (`images/quest-vr-cockpit-v2-2026-12-29.png`): the layout
  read well; one defect confirmed in the capture — the top panel's
  full status text ("connected — kart link up") overran the kart
  character name ("Mario").
- **29 Dec 2026, 15:12–15:16 PT — v2.1/v2.2: scene and cockpit.**
  Alan's direction: the video should sit in a Mario Kart-ish frame
  with the instruments around it (v2.1, separate GL quads per
  panel), then two refinements — a Mario Kart picture instead of
  the plain blue background, and a cockpit below the screen so it
  feels like sitting in the kart. v2.2 combines all of it: a
  generated Mario Circuit panorama (2288×1088, saved in `images/`
  and served same-origin as `mock/backdrop.webp`) wrapped on a
  five-segment arc behind the cockpit plus a dark floor; a
  canvas-drawn kart cockpit under the screen — red bodywork, black
  dash band with the THR/STR bars and coloured buttons, and a
  steering wheel with a gold-star hub that turns with the steering
  command; the frame widened (2.72 m) with the checkered bands
  moved to its outer edges; and the top panel now shows a short
  status word (DRIVING / CONNECTED / STOPPED) so it can no longer
  collide with the character name. Deployed and verified (page
  200 at 24,661 bytes, /backdrop 200 image/webp). Awaiting Alan's
  in-headset check and the next ADB blog capture.
- **29 Dec 2026, ~15:17 PT — v2.2 verified in the headset; ADB
  capture #3** (`images/quest-vr-cockpit-v22-2026-12-29.png`):
  the Circuit panorama wraps the scene, the top panel reads
  CONNECTED with "Mario" clear (battery 4, −45 dBm, 139 ms), the
  checkered frame bands show above and below the video, compass
  272° W, and the cockpit's red bodywork, dash buttons and
  gold-star steering wheel sit below the screen. One nit visible
  in the capture: the wheel sits low — only its top arc is in
  frame — so it may want raising slightly.
- **29 Dec 2026, ~15:19 PT — v2.3: wheel up, world all around.**
  Alan's direction: raise the wheel to just below the bottom of
  the screen, centre-aligned, looking like part of the car; and
  make the background surround us — the five-segment arc still
  read as a flat picture in front. Changes: the backdrop is now
  twelve slices wrapped the full 360° on the same radius-9
  cylinder (9 m tall, sky-blue clear colour above it); the cockpit
  artwork was re-laid-out with the wheel centre raised (canvas
  y 520) and the whole quad raised to y −1.15, and the cockpit now
  draws *before* the frame and video, so its dash top tucks
  behind the screen and the wheel's top sits just under the
  frame's bottom edge. Deployed and verified (page 200, 24,978
  bytes). Awaiting his in-headset verdict and the next capture.
- **29 Dec 2026, ~15:20 PT — v2.3 ADB capture #4**
  (`images/quest-vr-cockpit-v23-2026-12-29.png`): the wheel is
  now fully in view, centred under the screen, with the dash band
  tucked behind the frame's checkered bottom edge — it reads as
  sitting in the kart. The Circuit scene fills the whole forward
  view edge to edge (sky above, track and question blocks at the
  sides). Top panel clean: CONNECTED, Mario, battery 4, −42 dBm,
  139 ms; compass 272° W.
- **29 Dec 2026, ~15:24–15:27 PT — v3.0: a real 3D scene, and
  untethered.** Alan's direction: the panorama looked stretched,
  the video frame clipped the top of the wheel (he wants the video
  *behind* the wheel), and he asked for proper 3D — Mario Kart
  scenery around us and the rest of the kart drawn: seat, pedals,
  mirrors. v3.0: (1) a new seamless 360° equirectangular Circuit
  panorama (2:1, generated for wrapping) on a 16-slice cylinder;
  (2) real lit WebGL geometry — a torus steering wheel with spokes
  and a gold hub that rotates with the steering, drawn in front of
  the video; kart bodywork as geometry: floor pan, red side pods
  with gold trim, seat base/back/headrest behind the driver,
  pedals with red/green pads, steering column, mirror stalks and
  housings with reflective faces; (3) scenery: a textured road
  with kerbs running under the kart, grass ground, six spinning
  gold coins and three rotating, bobbing item boxes. The canvas
  dash (THR/STR, buttons) remains, now wheel-free. Deployed and
  verified (page 200, 40,395 bytes; backdrop 899,692 bytes).
  **Untethered:** adb switched to Wi-Fi (`adb tcpip 5555`, Quest
  at 192.168.0.182:5555) and all three reverses re-established on
  the Wi-Fi transport — the USB cable can come out; it is needed
  again only after a Quest reboot or if the Wi-Fi adb link drops.
  Awaiting Alan's in-headset verdict on v3.0.
- **29 Dec 2026, ~15:28 PT — v3.0 first run: all textured surfaces
  missing.** Alan reported the screen had moved way off to his
  left. ADB capture #5
  (`images/quest-vr-cockpit-v30-offcentre-2026-12-29.png`) showed
  the fuller truth: no textured quad rendered at all — clear-blue
  void with only the solid geometry visible (wheel, pods, pedals,
  mirror housings, floating coins). Cause: in the v3 rewrite the
  textured vertex shader declared `attribute vec2 aPos` while the
  quad buffers supply vec3 positions, so every textured quad was
  projected from garbage. One-word fix (`vec2` → `vec3`), deployed
  and verified in the served page at ~15:30 PT. Lesson, again:
  the headset is the only real test — a syntax check cannot catch
  a shader that compiles fine and draws nothing.
- **29 Dec 2026, ~15:29–15:37 PT — v3.1–v3.4: preview-first
  workflow, two more fixes, tidier entry page.** Alan's process
  direction: mock it in a web browser before handing him another
  version. v3.1 added a `?preview=1` desktop mode that renders the
  identical scene (same draw code) from a fixed driver's-eye
  camera; verification is a headless Chrome screenshot on the
  Alienware (SwiftShader WebGL), pulled and eyeballed before any
  headset run. His headset report on the shader-fixed build —
  backdrop replaced by black boxes, wheel down by the pedals —
  showed up identically in the v3.1 preview
  (`images/preview-v31-desktop-2026-12-29.png`), and both causes
  were plain: (1) the backdrop's 16 slices share one canvas but
  each has its own texture, and the first slice's upload cleared
  the shared dirty flag — the rest never uploaded, and the
  image-arrival re-upload was flagged on one slice only; fixed
  with per-quad upload state and force-upload on all slices.
  (2) `buildWheel` composed its transforms in the wrong order —
  it translated first, then rotated about the world origin, which
  swung the wheel down to pedal height; fixed to turn, tilt, then
  move. v3.3 also raised the backdrop cylinder (11 m) and dropped
  the green driving flash for a constant sky blue. The v3.3
  preview (`images/preview-v33-desktop-2026-12-29.png`) verifies
  all of it: panorama wrapped and lit, wheel mounted in front of
  the screen and turned with the steering, dash and road in place.
  v3.4 tidied the 2D entry page at Alan's request: Mario Kart
  styling (checker strip, red-and-gold title pill, sky-to-grass
  gradient, big pill Enter VR button), one line of controls, and
  the debug output folded into a collapsed Debug section
  (`images/entry-page-v34-2026-12-29.png`). Awaiting his headset
  verdict on v3.4.
- **29 Dec 2026, ~15:38–15:43 PT — v3.5: 2D preview fixed, scenery
  moved to the sides, page wording.** Alan reported the 2D page
  image had stopped showing (he guessed the unplug; the adb Wi-Fi
  link, all three reverses and the video proxy all tested healthy,
  so the timing was coincidence). Real cause: the flat page's
  preview element had become a `<video>` during the v2/v3
  rewrites, and browsers will not play a multipart MJPEG stream in
  a `<video>` element — it was an `<img>` in v1.1 when it worked.
  Back to `<img>`; the entry-page screenshot verifies the live kart
  feed is back (`images/entry-page-v35-2026-12-29.png`). Also at
  his direction: the controls line now leads with the stick
  (up = accelerate, down = reverse), the tagline says "the Quest"
  not "the Quest 2", the item boxes moved to the grass at his left
  and right (plus one behind-left) so a head turn finds them, and
  the coins moved off the road onto the grass either side, where
  the video screen cannot hide them. A `&yaw=` parameter on the
  preview let me verify the left-side view before deploying
  (`images/preview-v35-yaw-left-2026-12-29.png`: box and coin on
  the grass, circuit behind). One open fault: on the v3.4 load his
  left eye rendered all blue while the right eye was correct —
  new with the v3.2 texture-upload changes, not reproducible in
  the single-view preview. v3.5 adds attrib-state hygiene between
  the two shader programs as a defensive fix; if it persists, the
  next step is an ADB capture taken while the fault is on screen.
- **29 Dec 2026, ~15:44–15:48 PT — blue-eye capture and the v3.6
  bisect.** Capture #9, taken in-headset at Alan's request
  (`images/quest-vr-cockpit-v35-blueeye-2026-12-29.png`), is
  conclusive: the left half of the stereo pair is uniform clear
  colour, the right half is the complete scene — so the left
  eye's draw pass clears and then draws nothing visible, every
  frame. The v3.5 attrib hygiene did not cure it. v3.6 therefore
  restores, together, the two frame-loop traits of the v3.0 build
  whose stereo capture was correct: the original texture-upload
  semantics (shared per-canvas dirty flag, cleared on upload; the
  backdrop keeps its force-upload-on-all-slices fix, and the
  second mirror quad is force-flagged since the mirrors share a
  canvas) and a single frame-level clear before the views loop
  instead of a clear inside each view's draw. If the blue eye
  survives v3.6, the remaining suspect is the v3.1
  renderFrame/drawScene refactor itself. Same build, at Alan's
  request: the entry page's controls moved into a card on the
  right of the live picture
  (`images/entry-page-v36-2026-12-29.png`).
- **29 Dec 2026, ~15:49–15:52 PT — v3.7: backdrop timing fix and
  rigid item cubes.** Alan confirmed the left eye is fixed in
  v3.6. Two faults remained. (1) The backdrop was black again in
  the headset (capture #10,
  `images/quest-vr-cockpit-v36-items-2026-12-29.png`): under the
  restored shared-dirty upload scheme, the panorama image
  finishes loading while Alan is still on the 2D page — before
  Enter VR creates the backdrop quads — so the load handler's
  force-upload flags land on an empty quad list, and afterwards
  only the first slice ever uploads. Fix: backdrop slices also
  upload on their own first draw (per-quad hasTex), which is
  timing-proof; the desktop preview could never catch this
  because it creates its quads immediately at page load. (2) The
  item boxes did not rotate as a rigid body. A 12-second
  screenrecord from the headset
  (`images/item-spin-v36-2026-12-29.mp4`; frames at
  `images/item-frame-2.png` and `item-frame-6.png`) shows the
  faces separated with a gap at 2 s and overlapping like loose
  cards at 6 s. Cause in buildItems: the front and back face
  centres were never rotated (only their orientations were), and
  the right face's centre carried a sign error (a stray `* -1`).
  Rebuilt properly: faces are assembled in local space and every
  vertex is rotated about Y and translated as one cube.
  Preview-verified at yaw −80°
  (`images/preview-v37-yaw-left-2026-12-29.png`: closed cube on
  the grass, backdrop lit). Awaiting Alan's headset verdict and
  a confirming recording.
- **29 Dec 2026, ~15:53–15:58 PT — full start-to-finish
  recording, trimmed at Alan's direction.** A 141.6-second
  headset screenrecord (340 MB) captured the whole flow.
  Reviewed via contact sheets: the first VR entry, made on the
  stale pre-refresh page, shows the scene with a black centre
  (the old backdrop fault); Alan exited, refreshed the page,
  and re-entered — from there everything is correct: circuit
  backdrop lit all around, full cockpit, item boxes and coins
  on the grass either side, and a long drive with the compass
  sweeping (336° down through 65°) as the kart crosses the
  room. At Alan's instruction the video is trimmed to start
  at the refresh (27 s in) and end as he exits (128 s):
  101 seconds, full-quality copy at /tmp/mk-drive-v37-trim.mp4
  on the Alienware; the compressed blog copy (1832 px wide,
  21.4 MB) is saved as
  `images/full-drive-v37-2026-12-29.mp4` and was shown to Alan
  in chat. A single-eye (left, 1832×1920, 37.7 MB) crop
  followed at his request:
  `images/full-drive-v37-single-eye-2026-12-29.mp4`. The
  single-eye cut was then trimmed at the end to 80 s (ending on
  the clean cockpit view, before the exit menu and the look
  down at the wheel): `full-drive-v37-single-eye-final-2026-12-29.mp4`
  (1080 px wide, faststart, 10.3 MB) is the blog copy.
- **29 Dec 2026, ~16:22–16:27 PT — blog post drafted on
  virtu-al.net.** "Driving a real Mario Kart from inside a VR
  headset", draft post 5323, via the WordPress MCP connector
  (Cloudflare blocked this host intermittently, as on 28 Dec;
  spaced retries got through). Media uploaded: Mac cockpit
  still (5317), first VR drive capture (5318), v2.3 cockpit
  capture as featured image (5319), black-boxes capture (5320),
  v3.7 preview (5321), and the final 80 s single-eye video
  (5322). The post opens with the Christmas holiday project
  framing (Alan's direction), credits xmrius and mk-live (on
  the OpenKart SDK) in the second paragraph and again at the
  end, and links the project repo. Categories: Virtual
  Reality, Robotics. Status: DRAFT, awaiting Alan's review
  and publish instruction. A repo-update pass (latest code,
  new README with screenshots, video and the blog link) was
  prepared the same afternoon; its push waits on Alan's
  go-ahead after a safety check stopped work inside the fresh
  clone, and the MikroTik helper script's LAN address and the
  Alienware's ethernet MAC should be scrubbed before the pi/
  scripts go public.
  v3.7 is Alan's confirmed good build: "Now everything looks
  good."
- **29 Dec 2026, 14:51 PT — second mock run (localhost page): same
  failure, plus no controller response.** Alan reported the same
  result as the first run — blue background with a black square in
  the middle — and that the controllers produced no response. So
  serving the page from localhost did not fix the black video quad,
  and controller input is also not reaching the kart in the mock
  (contrast Test A3, where XR input passed on the same headset).
  Cause not yet established.
- **29 Dec 2026, 14:14 PT — A2 result: the session saw NO input
  sources at all.** Alan's A2 recording (saved as
  `images/quest-test-a2-run-2026-12-29.mp4`) shows the summary
  legibly: xrPeakT 0, xrPeakS 0, xrDriveActive false, **xrCensus
  EMPTY**, xrEvents only session-started/session-ended — no
  inputsourceschange ever fired. So during the whole session,
  `session.inputSources` was empty: no controllers, not even hands.
  Two candidate causes remain: (1) the test page never installs an
  XRWebGLLayer, so the session may never truly present and the
  browser may withhold input; (2) the headset/browser offered the
  page no input for an environmental reason. Discriminator: the
  canonical WebXR input sample
  (immersive-web.github.io/webxr-samples/input-tracking.html) on the
  same headset — if it shows controllers, the page is at fault and
  A3 gets a real GL layer; if it also shows nothing, the fault is in
  the headset's state. Awaiting Alan's sample run.
- **29 Dec 2026, 14:27–14:29 PT — sample verdict: the page was at
  fault; A3 published.** Alan reported the input-tracking sample did
  not work for him, but the **input selection demo on the same site
  worked** — controllers demonstrably reach WebXR on his headset, so
  the A2 session's missing rendering layer is the established cause.
  Test A3 (commit 05fa5dc, verified live at the same URL) adds an
  XRWebGLLayer with a real render loop: the view clears dark blue
  when idle and green while a drive command is active, keeping the
  census, peaks and haptic pulse. Awaiting Alan's A3 run: green view
  on stick/trigger = Test A's third criterion met.
- Note: a pre-existing 3.8 GB USB stick sits at /dev/sdb on the Alienware —
  not ours to touch; Alan's card will be identified by size before any
  write, and the flash script must refuse the internal disks explicitly.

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
- **2026-12-28 22:21 PT** — Repo created: Alan approved the GitHub Mobile
  sign-in request (number 70) on his iPhone, and
  **github.com/alanrenouf/mk-live-quest** was created public and empty via
  the browser route.
- **2026-12-28 22:22 PT** — First push verified: README.md, NOTES.md and
  test/index.html, commit `6906e4b` on `main` (read back via the GitHub API).
- **2026-12-28 22:22 PT** — Alan asked why it needs to be an AR9271. Answer
  and the Seth Robinson two-kart recipe are recorded in the section above.
- **2026-12-28 22:25 PT** — Alan confirmed the Pi is a **Pi 5** and asked
  which stick to buy. Recommendation given: **ALFA AWUS036NHA** (genuine
  AR9271, 5 dBi detachable antenna, one of the two adapters named in
  mk-live's install guide). Guide price $29–$35 US (Rokland / Newegg via
  Rokland; Amazon ASIN B004YD7UBQ). Warnings logged: counterfeit ALFAs are
  common — buy from Rokland or ALFA's storefront, avoid sub-$25 listings;
  TP-Link TL-WN722N is only AR9271 in v1 and most listings are v2/v3
  (Realtek). Pi 5 fitting tip: use a **USB 2.0 port** (USB 3 ports radiate
  2.4 GHz noise) and a short USB extension lead so the antenna sits clear of
  the Pi. Purchase not yet made / not yet confirmed.
- **2026-12-28 22:28–22:32 PT** — Adapter hunt, three wrong turns in a row:
  (1) Alan found the **AWUS036ACHM** (MT7610U) on Amazon — wrong chipset.
  (2) The correct AWUS036NHA Amazon listing (ASIN B004YD7UBQ) is **out of
  stock** — the model is end-of-life and scarce. (3) Alan's next Amazon link
  was the **AWUS036ACH** (AC1200, Realtek RTL8812AU) — also wrong. Amazon's
  ALFA naming is a minefield: NHA is the only AR9271 of the three.
  Fallbacks given: **ThinkPenguin TPE-N150USB** (chipset guaranteed AR9271,
  spec page explicitly lists Master/AP mode with hostapd; ~$50–$64, internal
  antenna only) and a **Newegg generic AR9271 + 5 dBi antenna, $25.45, US
  seller TAURKENAM, 30-day returns** — verify USB ID `0cf3:9271` with
  `lsusb` on arrival and return it if the chipset is wrong. Awaiting Alan's
  choice / purchase confirmation.
- **2026-12-28 22:33–22:37 PT** — Amazon route closed for good: at Alan's
  request the search was retried through the Muse for Chrome extension on
  his Mac, and Amazon served its AI-agent refusal page there too. Alan then
  asked about "the browser MCP on my Mac": checked — no browser MCP is
  registered with Muse, his Claude app config defines no MCP servers, and
  his Cursor config holds only work servers. No route found.
- **2026-12-28 22:37 PT** — eBay live search (verified on the listing pages):
  the pick is a **brand-new AWUS036NHA, $39.99 + $10 delivery, seller
  himes2569 (99.6%, 3,040 feedback), free 30-day returns** —
  ebay.com/itm/198873493013, delivery est. 2–9 Jan. Backups: TL-WN722N V1.1
  used at $34.99 from a 1,239-feedback seller (no returns), and a $19.99
  unbranded AR9271 from Tucson (antenna not confirmed in listing text).
  Awaiting Alan's decision; nothing bought.
- **2026-12-28 22:39 PT** — Alan's decision: **check what he already has at
  home first, then buy if needed.** Purchase deferred, not cancelled. The
  eBay NHA listing above is the fallback if the home inventory has no
  AR9271. Identification method given: photo of the labels, or `lsusb` on
  the Pi looking for `0cf3:9271`.

- **2026-12-29 ~17:11 PT** — Hero image for the blog draft: generated a wide
  cinematic cockpit hero, uploaded as media 5324 and set as the draft's
  featured image; the dual-eye v2.3 capture (media 5319) moved into the body
  of the post in its place. Draft 5323 still unpublished.
- **2026-12-29 ~17:28 PT** — Social promo finished at v4: eyepiece push-in
  opening (the inside lenses, not the front tracking cameras), real drive
  footage, fade-in end card, Helio narration. Nothing posted anywhere.
- **2026-12-29 ~20:30 PT** — Alan restarted the Quest; the mk-live services
  and the page server had kept running, but the three adb reverse forwards
  had dropped with the restart. Re-established them over Wi-Fi adb (the
  Quest came back at the same address, 192.168.0.182) and verified the kart
  link still RUNNING.
- **2026-12-29 ~20:43–20:56 PT** — Alan recorded a better-quality run on the
  Quest itself (1280×720, 76 s; saved as
  `images/quest-drive-2026-12-29-evening.mp4`). At his direction the promo
  was rebuilt as v5 using t=46–62 of it, with none of its audio. He then
  asked for the same video in the blog post: transcoded to H.264 with the
  audio stripped (`blog/quest-drive-evening-web.mp4`), uploaded as media
  5326, and added to draft 5323 in "The result", straight after the first
  video. The post is still a draft.

- **2026-12-29 ~22:21 PT** — Repo update pushed. Alan approved working in the
  cloned repo; three commits went up (cockpit v3.7 + serve.py + test page +
  Pi scripts + these notes; the new README with screenshots and the drive
  video; a scrub commit). Before pushing, the MikroTik address and the
  Alienware's ethernet MAC were replaced with placeholders in
  `pi/mtik_kart_remote.py`, and a second appearance of the MAC in these
  notes was scrubbed the same way. The karts' own MAC addresses remain in
  the pairing log — Alan was offered a scrub and chose to leave them.
  The README's blog link points at the post's permalink, which goes live
  when the draft is published. Push route: `gh auth login` device flow,
  approved by Alan, then a plain HTTPS push (remote now at b7acd1a).
  Verified afterwards: repo page 200, README images and the video resolve,
  and GitHub Pages now serves the v3.7 cockpit (it was still v1 before).
  The superseded `pi/README-tomorrow.md` staging note was not included.

- **2026-12-30 ~08:05–08:14 PT** — No-adb route built: local HTTPS name.
  Alan asked whether the cockpit could work without adb; adb was only
  ever there to fake a secure context (localhost) for WebXR. Chosen
  route: a real name with a publicly trusted certificate, resolved
  locally. `kart.virtu-al.net` now has a public A record to the
  Alienware's LAN address (192.168.0.44) at GoDaddy (saving it needed an
  SMS identity check, Alan supplied the code). Certificate: Let's
  Encrypt via acme.sh in manual DNS mode on the Alienware (ZeroSSL is
  acme.sh's default now and demands an account email, so the CA was set
  to Let's Encrypt explicitly); the TXT proof record was added in the
  same GoDaddy session. Cert and key installed to
  `~/mklive-mock/certs/` on the Alienware. **Renewal is manual** — the
  certificate expires around 30 Mar 2027 and renewal means the same
  dance with a fresh TXT value; full automation would need a GoDaddy
  API key.
  Code changes (cockpit v3.8): `serve.py` gained a `/ws` relay to
  mk-live (an HTTPS page may only open wss:// sockets, and mk-live does
  not speak TLS, so the page server is now the wss endpoint) plus
  optional TLS via MKLIVE_CERT/MKLIVE_KEY and a MKLIVE_PORT setting.
  `index.html` now derives every URL's scheme from the page's own, and
  the drive WebSocket defaults to the page's own host (the relay),
  keeping the `?host=` override for the adb flow. The HTTPS instance
  runs on port 9443 alongside the HTTP one on 9002, which still serves
  the adb flow.
  Verified from the Alienware: the name resolves, curl validates the
  certificate, page/status/backdrop/video all serve over HTTPS, the
  WebSocket handshake through the relay returns 101 and behaves
  identically to a direct connection (no telemetry frames either way
  with the kart idle), and a headless Chrome screenshot of the entry
  page over the HTTPS name shows v3.8 with the live kart picture and
  the preview scene rendering. Still unproven: the Quest itself —
  Alan's headset test is the decider, as always.
