# mk-live-quest

Drive a **Mario Kart Live: Home Circuit** kart from a **Meta Quest 2** —
live camera view in the headset, Quest Touch controllers for steering —
building on [mk-live](https://github.com/xmrius/mk-live), which drives the
karts from a browser with no Nintendo Switch involved.

> Status: **experiment, step 1 of 3.** A Quest 2 capability test is built and
> waiting for a real-device run. No kart has been driven from a headset yet.
> Full project log, findings and test criteria: [NOTES.md](NOTES.md)

## How it is supposed to work

```
kart ──Wi-Fi──▶ AR9271 USB stick ──▶ Pi / Steam Deck (mk-live base station)
                                            │ cockpit + drive WebSocket
                                            ▼
                                     Quest 2 browser (WebXR)
                                     video quad + Touch controllers
```

The base station still runs stock mk-live. The Quest is only the cockpit.
Two things have to be fixed to get there (details in NOTES.md):

1. **WebCodecs needs a secure context** — serve the cockpit over HTTPS, or
   the Quest falls back to higher-latency MJPEG.
2. **Quest controllers are not standard gamepads in a 2D page** — they expose
   an `xr-standard` gamepad only inside a WebXR session, with a different
   axis/button mapping, so the cockpit needs a small WebXR input patch.

## Test it

Open [`test/index.html`](test/index.html) in Meta Quest Browser on a Quest 2
(serve it over HTTPS — WebXR and WebCodecs require a secure context).
It checks WebCodecs H.264 support, standard gamepads, and WebXR controller
input, and shows the drive command the controllers would send.

Pass = WebCodecs PASS + WebXR PASS + drive command goes ACTIVE when you move
the right thumbstick or trigger.

## Next, if the test passes

A deliberately simple mock app: a WebXR page with the kart video on a quad,
XR controller input translated to mk-live's `{throttle, steering, brake}`
WebSocket commands, and one status line. Nothing more, for v1.

## Hardware

- Mario Kart Live: Home Circuit kart (Mario or Luigi)
- Raspberry Pi 4/5 (5 preferred), Steam Deck, or Debian 13 / Ubuntu 24.04+ PC
- USB Wi-Fi stick with AP mode, Atheros AR9271
  (TP-Link TL-WN722N **v1**, ALFA AWUS036NHA)
- Meta Quest 2

## Disclaimer

An independent interoperability experiment. Not affiliated with or endorsed
by Nintendo or Meta. Mario Kart and Nintendo Switch are trademarks of
Nintendo. Contains no Nintendo code, keys or game data. Use at your own risk.
