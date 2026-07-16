# Setup guide

## 1. Get an RTT.io API token

Live departures come from [Realtime Trains](https://www.realtimetrains.co.uk/about/developer/)'s
API. It's free for personal, non-commercial use, but you need your own
token:

1. Go to <https://api-portal.rtt.io> and sign in (you'll need a free RTT
   account — create one at realtimetrains.co.uk if you don't have one).
2. Request an API token from the portal. This should be self-service —
   no business/organisation approval queue, unlike some other UK rail
   data platforms.
3. You'll get a **refresh token**. Keep it handy — you'll paste it into
   the control panel later, not into any file in this repo. The board
   exchanges it for short-life access tokens itself on every fetch, so
   you only ever need to paste in the refresh token once.

Commercial use, or heavier usage than the default rate limits allow,
requires contacting RTT directly (see their developer page above).

## 2. Flash MicroPython onto the Cosmic Unicorn

The Cosmic Unicorn needs Pimoroni's MicroPython build, which includes the
`cosmic` and `picographics` modules used by this project (plain
upstream MicroPython doesn't have these).

1. Download the latest `cosmic_unicorn`-labelled `.uf2` firmware from
   Pimoroni's firmware releases:
   - <https://github.com/pimoroni/pimoroni-pico/releases>, or
   - <https://github.com/pimoroni/unicorn/releases> (their newer
     dedicated Galactic/Cosmic Unicorn firmware repo)
   Grab whichever one is current and built for Cosmic Unicorn / Pico W.
2. Hold the **BOOTSEL** button on the Cosmic Unicorn's Pico W while
   plugging it into USB. It should mount as a drive called `RPI-RP2`.
3. Drag the `.uf2` file onto that drive. The board reboots automatically
   running MicroPython.

Prefer a build from mid-2024 or later if you can — earlier MicroPython
builds for the Pico W had a broken mDNS responder, which affects whether
`http://departure-board.local` resolves (see the mDNS note below; there's
a fallback either way).

## 3. Copy the project files onto the board

Everything in this repo's `src/` directory needs to end up at the root of
the board's flash filesystem (so `main.py` is at `/main.py`, not
`/src/main.py`).

**Using [mpremote](https://docs.micropython.org/en/latest/reference/mpremote.html)**
(`pip install mpremote`):

```sh
mpremote connect auto cp -r src/. :
```

If your version of `mpremote` doesn't support recursive directory copies,
copy the pieces individually:

```sh
mpremote connect auto fs mkdir :phew
mpremote connect auto fs mkdir :www
mpremote connect auto cp src/phew/*.py :phew/
mpremote connect auto cp src/www/*.html :www/
mpremote connect auto cp src/*.py :
```

**Using Thonny:** open Thonny, select the Cosmic Unicorn as the
interpreter (Tools → Options → Interpreter → MicroPython (RP2040)), then
use the Files panel to create `phew` and `www` folders on the device and
drag the matching files into each.

## 4. First boot: connect it to your wifi

The board has no wifi credentials yet, so it starts in **setup mode**:

1. It broadcasts an open wifi network called **`DepartureBoard-Setup`**.
   The LED matrix scrolls a reminder of this.
2. On your phone or laptop, join that network. Most devices will pop up a
   "sign in to network" / captive portal prompt automatically; if not,
   open a browser and go to `http://192.168.4.1`.
3. Pick your home wifi network from the scanned list (or type it in),
   enter its password, and submit.
4. The board saves the credentials and restarts, this time joining your
   home wifi. If it can't connect within 20 seconds (wrong password, out
   of range, etc.) it falls back to setup mode again automatically — no
   need to hold a button or re-flash anything.

## 5. Open the control panel

Once connected, the LED matrix scrolls its address for a few seconds:
`http://departure-board.local` and its IP address. Open either in a
browser on the same network.

In the control panel:

1. Paste in your RTT.io refresh token.
2. Search for your station by name or 3-letter CRS code and select it.
3. Optionally restrict to specific platforms (comma-separated, e.g. `1,2`)
   — services with no platform allocated yet are always shown regardless.
4. Adjust number of services, refresh interval, brightness, and scroll
   speed if you like.
5. Save. The board picks up the new settings on its next scheduled
   refresh (no reboot needed).

### If `.local` doesn't resolve

mDNS support on the Pico W's MicroPython port has historically been
unreliable depending on firmware version and OS. If
`departure-board.local` doesn't load:

- Use the IP address shown on the LED matrix at boot instead.
- Check your router's DHCP client list for a device named
  `departure-board`.

## Regenerating the station list

`src/stations.txt` is generated from an open dataset. To refresh it:

```sh
curl -o tools/data/uk-railway-stations.csv \
  https://raw.githubusercontent.com/davwheat/uk-railway-stations/main/stations.csv
python3 tools/generate_stations.py
```

## Testing the RTT.io JSON parsing without hardware

`rtt_client.py`'s response parsing is pure JSON/dict logic with no
MicroPython-only dependencies (the `urequests` import is deferred until
the actual network calls), so you can sanity check it on a desktop
machine:

```sh
python3 tools/test_rtt_parse.py
```

This runs the parser against a schema-accurate sample response and checks
field extraction, origin/destination disambiguation, cancelled services,
and missing-platform handling — useful after editing `rtt_client.py`,
before flashing to real hardware.

## Troubleshooting

- **Board stuck in setup mode after entering correct wifi details** — the
  RP2040's wireless chip is 2.4GHz-only; make sure you're not only
  broadcasting a 5GHz network.
- **"ERROR FETCHING DEPARTURES" on the display** — usually an invalid or
  revoked RTT.io refresh token, or an invalid station CRS code. Check the
  control panel's status line for whether a token is set. The error text
  distinguishes a rejected refresh token (401 on the token exchange step)
  from a rejected access token or other HTTP error.
- **Want to reconfigure wifi from scratch** — use the "Forget wifi &
  restart" button in the control panel, or delete `wifi.json` from the
  device's filesystem and reboot.
