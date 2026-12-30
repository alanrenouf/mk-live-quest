# mk-live-quest

Drive a **Mario Kart Live: Home Circuit** kart from a **Meta Quest 2** —
you sit in a virtual kart cockpit, see the real kart's camera in front of
you, and steer the physical kart around the room with the Quest Touch
controllers. No Nintendo Switch involved.

> Status: **working.** First VR drive achieved 29 December 2026. The cockpit
> scene is at v3.7, confirmed good on the real headset; v3.8 adds the HTTPS
> route below, which drops the adb tether. Full project log,
> including every failure along the way: [NOTES.md](NOTES.md)

![The VR cockpit at v2.3 — framed kart camera, instruments, and the steering wheel below the screen](images/quest-vr-cockpit-v23-2026-12-29.png)

## Credit

This project stands entirely on the work of others.

- **[mk-live](https://github.com/xmrius/mk-live) by
  [xmrius](https://github.com/xmrius)** — the project that drives Mario Kart
  Live karts from a browser with no Switch. The base station, the kart link,
  the video pipeline and the drive protocol are all mk-live. This repo only
  adds a WebXR cockpit on top of it.
- **The OpenKart SDK** — the reverse engineering of Nintendo's kart protocol
  (the patched hostapd, the static CCMP key, the pairing flow) that mk-live
  builds on.

If this project is useful or interesting to you, star mk-live first.

## The blog post

The full story, written up on Alan's blog:
[https://virtu-al.net/driving-a-real-mario-kart-from-inside-a-vr-headset/](https://virtu-al.net/driving-a-real-mario-kart-from-inside-a-vr-headset/)

## Watch it

An 80-second single-eye recording of the finished cockpit — entering VR and
driving the kart around the room:

**[full-drive-v37-single-eye-final-2026-12-29.mp4](images/full-drive-v37-single-eye-final-2026-12-29.mp4)**

![The first VR drive, caught mid-run — status reads driving, the kart's own nose at the bottom of the camera view](images/quest-vr-drive-2026-12-29.png)

![The stock mk-live cockpit on the Mac, which proved the kart link before VR entered the picture](images/cockpit-first-drive-2026-12-29.png)

![Desktop preview of the finished v3.7 cockpit, looking left to an item box and a coin on the grass](images/preview-v37-yaw-left-2026-12-29.png)

![Not every build worked — the v3.0 scene with its backdrop missing, showing as black boxes](images/quest-vr-cockpit-v30-blackboxes-2026-12-29.png)

## The story in brief

1. **Bench test first.** mk-live was installed, unmodified, on a PC whose
   built-in Intel Wi-Fi (AC 9560 family, iwlwifi) turned out to be the same
   radio class OpenKart's own documentation lists as kart-verified. Pairing
   took three attempts and two lessons — a kart already paired to a Switch
   ignores pairing QR codes unless it is put into pairing mode, and a kart
   with a dying battery fails in ways that look exactly like a protocol
   fault. Once paired, the kart drove from the stock browser cockpit with
   live video.
2. **Quest capability test.** A small diagnostic page (`test/`) proved the
   three things the cockpit would need — a secure context, WebCodecs H.264,
   and WebXR controller input with the `xr-standard` mapping. It also caught
   a page bug of ours (no XRWebGLLayer, so the session never presented and
   the browser withheld input).
3. **First VR drive.** The mock cockpit (v1) put the kart camera on a quad
   in VR and sent mk-live's own `{t, s, b}` drive commands over its
   WebSocket. The first run connected and steered but showed a black screen;
   the cause and the fix are in *What we learned* below. With that fixed,
   the kart drove from inside the headset.
4. **Making it a cockpit.** v2 added the mk-live instruments (battery,
   signal, latency, compass, G-force) on panels around a framed screen.
   v3 rebuilt the scene as real 3D — a Mario Circuit panorama wrapped the
   full 360°, a kart you sit in (seat, pedals, mirrors), a steering wheel
   that turns with your steering and sits *in front of* the video, plus a
   road, spinning coins and item boxes on the grass either side.
   v3.7 is the confirmed-good build.

## How it works

```
kart ──Wi-Fi (OpenKart AP)──▶ base station PC running mk-live
                                   │ cockpit on :9000, video on :9001
                                   │ mock server (serve.py) on :9002
                                   ▼ adb reverse, or direct HTTPS
                             Quest 2 browser (WebXR)
                             localhost page + same-origin video proxy
                             drive commands over ws://localhost:19000/ws
```

The base station runs stock mk-live. The Quest is only the cockpit.
`serve.py` serves the cockpit page and proxies the kart video and status
**from the same origin**, which turns out to matter (see below). Over the adb route the drive
WebSocket goes direct — WebSocket has no same-origin rule. Over HTTPS it
cannot (a secure page may only open secure sockets), so serve.py relays
it instead. mk-live's deadman switch still applies throughout: if the
browser goes quiet for 0.6 seconds, the kart stops.

## How to use it

### Prerequisites

- A base station with **mk-live installed and a kart paired** — follow the
  mk-live install guide first. This was developed and tested with a PC base
  station (Ubuntu, Intel AC 9560-family Wi-Fi); a Pi 5 base station should
  work the same way, with the usual AR9271 adapter caveat from mk-live.
- A **Meta Quest 2** with developer mode and `adb` available from the base
  station (or any machine that can reach the base station's ports).
- The kart powered on and in range.

### Two ways to connect the Quest

WebXR only runs in a secure context, so the page must reach the Quest
as either localhost or HTTPS. There are two ways to arrange that, and
both start the same way:

1. Start mk-live on the base station as usual and confirm the kart is
   connected in the stock cockpit.
2. Copy this repo's `mock/` folder to the base station.

#### Route A — adb reverse (the page counts as localhost)

3. Run the server from inside the mock folder:

   ```
   cd mock
   python3 serve.py
   ```

   It listens on port 9002, proxies the video and status from mk-live
   on the same machine, and relays the drive WebSocket.
4. Connect the Quest by USB (or use Wi-Fi adb after `adb tcpip 5555`)
   and set up the three port reverses. Port 9000 is already taken on
   the Quest itself, so the cockpit is reached on a high port:

   ```
   adb reverse tcp:19000 tcp:9000
   adb reverse tcp:9001 tcp:9001
   adb reverse tcp:19002 tcp:9002
   ```

   With Wi-Fi adb, add `-s <quest-ip>:5555` to each command.
5. In Quest Browser, open:

   ```
   http://localhost:19002/?host=localhost:19000
   ```

   `localhost` is a secure context, so WebXR is allowed even though
   the page is plain HTTP. Check the live kart picture shows on the
   2D page, then tap **Enter VR**.
6. Drive.

The cost of this route: the reverses live in the headset's adb
session, so restarting the Quest drops them and they have to be set
up again before the next drive.

#### Route B — HTTPS (no adb)

Give the base station a name with a real certificate, and the headset
needs no tether at all:

3. Point a DNS name you control at the base station's LAN address.
   (This project uses a public A record to a private address; it only
   has to resolve on your own network.)
4. Get a Let's Encrypt certificate for the name. With no inbound
   access, use the DNS challenge — acme.sh in manual DNS mode works,
   at the price of a manual renewal every few months.
5. Run the server with the certificate:

   ```
   cd mock
   MKLIVE_PORT=9443 MKLIVE_CERT=fullchain.pem MKLIVE_KEY=key.pem python3 serve.py
   ```

6. Open `https://your-name:9443/` in Quest Browser and drive.

The page derives every address from its own origin, and serve.py
relays the drive WebSocket, because a secure page may only open wss
sockets and mk-live does not speak TLS. On the project machine this
route is live and verified from the server side, and it survives
headset restarts; its only chore is the certificate renewal.

### Controls

- **Right thumbstick left/right** — steer
- **Right thumbstick up** — accelerate
- **Right thumbstick down** — reverse
- **Right trigger** — also accelerate, when the stick is centred
- **Left trigger / grip** — reverse
- **A / X button** — boost
- Exit the VR session and the kart receives a stop command. Go quiet for
  0.6 seconds and mk-live's deadman switch stops it anyway.

### Desktop preview

No headset handy? Append `?preview=1` to the cockpit URL in a desktop
browser and the identical scene renders from a fixed driver's-eye camera
(it does not send drive commands). Add `&yaw=-80` to look left. Every
build from v3.1 onward was checked this way — a headless Chrome screenshot
of the preview — before it was allowed near the headset.

### The capability test

`test/index.html` is the standalone Quest 2 diagnostic page that gated the
whole project. Open it on a Quest 2 (it needs a secure context — HTTPS or
localhost) and it checks WebCodecs H.264 support, standard gamepads, and
WebXR controller input, and shows the drive command your controllers would
send. Pass mark: WebCodecs PASS + WebXR session presenting + the drive
command goes ACTIVE on the right thumbstick or trigger.

## Repository layout

- `mock/` — the WebXR cockpit (`index.html`, v3.8) and `serve.py`, the
  same-origin page/video/status/WebSocket server with optional HTTPS,
  plus the backdrop panorama.
- `test/` — the Quest 2 capability test page.
- `NOTES.md` — the full project log, failures included. This is the source
  material for the blog post.
- `pi/` — the parked Raspberry Pi 5 route: card flash and first-boot
  scripts, plus the MikroTik helpers used while wiring the bench test.
  The Pi route is paused, not cancelled — the bench test simply happened
  on a PC first.
- `images/` — screenshots and video from the real hardware.

## What we learned

- **Cross-origin media taints your canvas.** mk-live sends no CORS headers,
  so the kart's MJPEG stream, drawn into a canvas from another origin,
  taints it — and WebGL then refuses to upload that canvas as a texture.
  Wrapped in try/catch, the screen drew black; unwrapped, the exception
  killed the frame and the screen vanished entirely. The fix is plumbing,
  not rendering: proxy the video from the same origin as the page.
- **A shader can compile fine and draw nothing.** The v3 textured-quad
  shader declared `attribute vec2 aPos` while the buffers supplied vec3
  positions. Every textured surface vanished; the solid geometry survived,
  which made the scene look haunted rather than broken. Only the headset
  showed it — a syntax check cannot catch a type mismatch like this.
- **Compose transforms in the right order.** The steering wheel was built
  translate-first, then rotated about the world origin, which swung it
  down to the pedals. Turn, tilt, *then* move. The same class of bug later
  pulled an item box's faces apart like loose cards — rotate a rigid
  body's vertices, not its faces piecemeal.
- **A texture that loads before its quads exist misses its upload.**
  Load-event-driven texture uploads are timing-sensitive; first-draw
  upload is not.
- **The kart's battery is part of the protocol.** A dying battery produced
  a textbook-looking DHCP stall under the static CCMP key. It was the
  battery.

## Status and what is next

- Kart 1 (Mario) is paired to the PC base station and drives from the
  Quest. Kart 2 is still paired to the Switch — its pairing-mode timing
  window never presented cleanly; the untried remedy is a Switch-assisted
  pairing sequence.
- The Pi 5 route is parked on a connector problem (the flashed stick is
  USB-C, the Pi's data ports are USB-A). The scripts in `pi/` are ready
  when an adapter or a microSD appears.
- Possible later work: WebCodecs video instead of MJPEG, a WebXR media
  layer instead of a textured quad, a proper latency measurement, and two
  karts on one base station.

## Disclaimer

An independent interoperability experiment. Not affiliated with or endorsed
by Nintendo or Meta. Mario Kart and Nintendo Switch are trademarks of
Nintendo. Contains no Nintendo code, keys or game data. Use at your own risk.
