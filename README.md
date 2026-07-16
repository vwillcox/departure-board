# Departure Board

A self-hosted train departure board for the [Pimoroni Cosmic Unicorn](https://shop.pimoroni.com/products/space-unicorns?variant=40842626596947)
(32×32 RGB LED matrix on a Raspberry Pi Pico W). The board runs its own
web-based control panel — no phone app, no cloud service, no account.

- **First boot:** the board broadcasts its own wifi network and serves a
  setup page so you can join it to your home wifi.
- **After that:** it serves a control panel on your network where you pick
  a station, filter by platform, and enter credentials for a live
  departures source.
- Two data sources are supported, switchable anytime from the control
  panel without losing either set of credentials:
  - [Realtime Trains (RTT.io)](https://api-portal.rtt.io) — free for
    personal non-commercial use, self-service signup.
  - [Darwin](https://raildata.org.uk) via the Rail Data Marketplace —
    the official National Rail feed, free but subject to a business
    account approval step that can take a few days.

See [docs/SETUP.md](docs/SETUP.md) for the full step-by-step guide. This
file covers the project layout and a quick-start summary.

## Hardware

- Pimoroni Cosmic Unicorn (RP2040 + Pico W, 32×32 RGB LED matrix)
- A micro USB cable
- A 2.4GHz wifi network (the RP2040's wireless chip doesn't do 5GHz)

## Quick start

1. Register for a free API token with RTT.io and/or Darwin/RDM — see
   [docs/SETUP.md](docs/SETUP.md#1-get-an-api-token) for the exact steps.
2. Flash Pimoroni's MicroPython firmware for Cosmic Unicorn onto the board.
3. Copy everything in [`src/`](src) onto the board's flash filesystem.
4. Power it on. On first boot it has no wifi credentials, so it starts an
   open access point called **DepartureBoard-Setup** — join that from your
   phone or laptop and follow the setup page to connect it to your home
   wifi.
5. Once connected, the LED matrix scrolls its address
   (`http://departure-board.local` or an IP address). Open that in a
   browser, pick a data source and paste in its token/credentials, search
   for your station, and save.

Full details, including firmware links and troubleshooting, are in
[docs/SETUP.md](docs/SETUP.md).

## Project layout

```
src/                     -- everything that gets copied onto the device
  main.py                -- boot entry point
  wifi_manager.py         -- STA-mode wifi connect + network scanning
  captive_portal.py       -- AP-mode setup portal (wifi onboarding)
  control_panel.py        -- STA-mode web app (station/platform/display config)
  rtt_client.py            -- Realtime Trains (RTT.io) API client + JSON parsing
  darwin_client.py         -- Darwin/RDM API client + JSON parsing
  display_app.py          -- Cosmic Unicorn rendering loop (picks whichever client is active)
  config_store.py         -- JSON config persistence (wifi.json, board.json)
  stations.txt              -- generated UK station name/CRS code list (streamed, not loaded whole)
  phew/                   -- vendored Pimoroni "phew" web server library (MIT)
  www/                    -- HTML/CSS/JS for the setup page and control panel
tools/
  generate_stations.py    -- regenerates src/stations.txt from open station data
  test_rtt_parse.py       -- desktop test for the RTT.io JSON parsing logic
  test_darwin_parse.py    -- desktop test for the Darwin/RDM JSON parsing logic
docs/
  SETUP.md                -- full setup and troubleshooting guide
```

## Attribution

- [phew](https://github.com/pimoroni/phew) by Pimoroni Ltd, MIT licensed,
  vendored in `src/phew/`.
- Station names and CRS codes from
  [davwheat/uk-railway-stations](https://github.com/davwheat/uk-railway-stations),
  licensed under the [Open Data Commons Open Database License (ODbL) v1.0](https://opendatacommons.org/licenses/odbl/1.0/).
- Live departure data from [Realtime Trains](https://www.realtimetrains.co.uk/about/developer/)'s
  API and/or National Rail's Darwin feed via the
  [Rail Data Marketplace](https://raildata.org.uk), each free via a
  token/credentials you register for yourself.
