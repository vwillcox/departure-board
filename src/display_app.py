"""Cosmic Unicorn rendering: boot messages + the departures display.

Departures are shown as a static "card" per service (time, destination,
platform, status stacked on four lines) that pages to the next service
on a timer, rather than one continuous horizontally-scrolling line --
easier to read on a 32x32 matrix than trying to track scrolling text.
"""
import gc
import time
import uasyncio

from cosmic import CosmicUnicorn
from picographics import PicoGraphics, DISPLAY_COSMIC_UNICORN

import config_store
import darwin_client
import rtt_client

PROVIDERS = {
    "rtt": ("rtt_token", rtt_client),
    "darwin": ("darwin_credentials", darwin_client),
}

WIDTH = CosmicUnicorn.WIDTH
HEIGHT = CosmicUnicorn.HEIGHT

graphics = PicoGraphics(display=DISPLAY_COSMIC_UNICORN)
cu = CosmicUnicorn()

BLACK = graphics.create_pen(0, 0, 0)
WHITE = graphics.create_pen(255, 255, 255)
RED = graphics.create_pen(255, 60, 40)
YELLOW = graphics.create_pen(255, 200, 0)
CYAN = graphics.create_pen(80, 200, 255)
GREEN = graphics.create_pen(80, 220, 100)
ORANGE = graphics.create_pen(255, 140, 0)
DIM_GREEN = graphics.create_pen(0, 70, 0)

TEXT_SCALE = 0.5
TEXT_Y = 12
ROW_Y = (1, 9, 17, 25)
ROW_SCALE = 0.3
MESSAGE_SCALE = 0.28
PAGE_SECONDS_BASE = 4.0
HEARTBEAT_POS = (WIDTH - 1, HEIGHT - 1)  # bottom-right corner pixel
HEARTBEAT_HALF_PERIOD_MS = 500  # on for this long, then off for this long
CONFIG_RELOAD_EVERY_FRAMES = 10  # ~1s at the render loop's 100ms tick
BRIGHTNESS_STEP = 0.04


def _apply_brightness(brightness):
    try:
        cu.set_brightness(brightness)
    except (AttributeError, ValueError):
        pass


def show_message(text, seconds=5, pen=None):
    """Scroll a single line of static text for a bit. Used for boot-time
    status (AP SSID, IP address, errors) before the main loop starts --
    a one-off announcement, unlike the departures display below."""
    board = config_store.load_board()
    _apply_brightness(board.get("brightness", 0.5))
    colour = pen or WHITE
    width = graphics.measure_text(text, TEXT_SCALE)
    scroll = float(-WIDTH)
    end_time = time.ticks_add(time.ticks_ms(), int(seconds * 1000))
    while time.ticks_diff(end_time, time.ticks_ms()) > 0:
        scroll += 0.6
        if scroll > width:
            scroll = float(-WIDTH)
        graphics.set_pen(BLACK)
        graphics.clear()
        graphics.set_pen(colour)
        graphics.text(text, round(0 - scroll), TEXT_Y, -1, TEXT_SCALE)
        cu.update(graphics)
        time.sleep(0.02)
    graphics.set_pen(BLACK)
    graphics.clear()
    cu.update(graphics)


def _measure_at_scale(text, scale):
    # measure_text() on this firmware ignores fractional scale (anything
    # below 2.0 reports the same width as scale=1.0) even though text()
    # itself renders fractional scale correctly -- confirmed by direct
    # testing on the real hardware. Work around it by measuring at 1.0
    # (which is accurate) and applying the scale ourselves.
    return graphics.measure_text(text, 1.0) * scale


def _fit_text(text, max_width_px, scale):
    """Truncate text (with a trailing '.') so it fits max_width_px at
    the given scale, rather than letting it run off the display."""
    if _measure_at_scale(text, scale) <= max_width_px:
        return text
    truncated = text
    while truncated and _measure_at_scale(truncated + ".", scale) > max_width_px:
        truncated = truncated[:-1]
    return (truncated + ".") if truncated else text[:1]


def _status_colour(etd_upper):
    if etd_upper == "CANCELLED":
        return RED
    if etd_upper == "ON TIME":
        return GREEN
    return ORANGE  # a specific revised time means it's running late


def _service_page(service):
    """Returns a tuple of (text, colour) pairs, one per display row."""
    platform = service["platform"] or "-"
    etd_upper = service["etd"].upper()
    return (
        (service["std"] or "--:--", WHITE),
        (_fit_text(service["destination"].upper(), WIDTH - 1, ROW_SCALE), YELLOW),
        ("PLAT " + platform, CYAN),
        (etd_upper, _status_colour(etd_upper)),
    )


def _filter_by_platform(services, platforms_csv):
    wanted = set(p.strip() for p in platforms_csv.split(",") if p.strip())
    if not wanted:
        return services
    return [s for s in services if s["platform"] is None or s["platform"] in wanted]


class DepartureBoard:
    def __init__(self):
        self.services = []
        self.placeholder = "LOADING..."
        self.error = None
        self._pending_brightness = None
        self._buttons_held = False
        self._page_index = 0
        self._page_rows = None
        self._last_page_change = time.ticks_ms()

    async def refresh_loop(self):
        while True:
            board = config_store.load_board()
            _apply_brightness(board["brightness"])
            retry_seconds = board["refresh_seconds"]
            try:
                credential_field, client = PROVIDERS.get(board["api_provider"], PROVIDERS["rtt"])
                credentials = board[credential_field]
                if not credentials or not board["station_crs"]:
                    self.services = []
                    self.placeholder = "OPEN THE CONTROL PANEL TO SET UP YOUR STATION"
                    self.error = None
                else:
                    data = client.get_departures(
                        credentials, board["station_crs"], board["num_services"]
                    )
                    self.services = _filter_by_platform(data["services"], board["platforms"])
                    self.placeholder = None if self.services else "NO DEPARTURES FOUND"
                    self.error = None
                self._page_index = 0
                self._page_rows = None
            except Exception as e:
                self.services = []
                self.error = str(e)
                self.placeholder = "ERROR: " + str(e)
                retry_seconds = min(30, retry_seconds)
            gc.collect()
            await uasyncio.sleep(max(20, retry_seconds))

    def _handle_buttons(self, brightness):
        up = cu.is_pressed(CosmicUnicorn.SWITCH_BRIGHTNESS_UP)
        down = cu.is_pressed(CosmicUnicorn.SWITCH_BRIGHTNESS_DOWN)
        if up or down:
            base = self._pending_brightness if self._pending_brightness is not None else brightness
            delta = BRIGHTNESS_STEP if up else -BRIGHTNESS_STEP
            self._pending_brightness = round(max(0.05, min(1.0, base + delta)), 2)
            _apply_brightness(self._pending_brightness)
            self._buttons_held = True
        elif self._buttons_held:
            if self._pending_brightness is not None:
                config_store.save_board(brightness=self._pending_brightness)
            self._buttons_held = False
            self._pending_brightness = None

    def _advance_page_if_needed(self, board):
        if not self.services:
            self._page_rows = None
            return
        now = time.ticks_ms()
        if self._page_rows is None:
            self._page_index = 0
            self._page_rows = _service_page(self.services[0])
            self._last_page_change = now
            return
        dwell_ms = int(max(1.5, PAGE_SECONDS_BASE / max(0.2, board["scroll_speed"])) * 1000)
        if time.ticks_diff(now, self._last_page_change) >= dwell_ms:
            self._page_index = (self._page_index + 1) % len(self.services)
            self._page_rows = _service_page(self.services[self._page_index])
            self._last_page_change = now

    def _draw_heartbeat(self):
        # A quiet blinking dot in the corner -- the rest of the display is
        # fully static now, so this is the only sign the render loop is
        # still alive and just waiting on the next refresh, not frozen.
        phase = (time.ticks_ms() // HEARTBEAT_HALF_PERIOD_MS) % 2
        graphics.set_pen(DIM_GREEN if phase == 0 else BLACK)
        graphics.pixel(*HEARTBEAT_POS)

    def _draw(self):
        graphics.set_pen(BLACK)
        graphics.clear()
        if self.services and self._page_rows:
            for y, (line, colour) in zip(ROW_Y, self._page_rows):
                graphics.set_pen(colour)
                graphics.text(line, 1, y, -1, ROW_SCALE)
        else:
            graphics.set_pen(RED if self.error else WHITE)
            graphics.text(self.placeholder or "LOADING...", 1, 1, WIDTH - 2, MESSAGE_SCALE)
        self._draw_heartbeat()
        cu.update(graphics)

    async def render_loop(self):
        board = config_store.load_board()
        frame = 0
        while True:
            if frame % CONFIG_RELOAD_EVERY_FRAMES == 0:
                board = config_store.load_board()
            frame += 1

            self._handle_buttons(board["brightness"])
            self._advance_page_if_needed(board)
            self._draw()

            await uasyncio.sleep(0.1)


def start():
    """Create the refresh + render tasks on the running event loop."""
    board_display = DepartureBoard()
    loop = uasyncio.get_event_loop()
    loop.create_task(board_display.refresh_loop())
    loop.create_task(board_display.render_loop())
    return board_display
