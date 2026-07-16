"""STA-mode web control panel: station/platform/display config + status.

Runs alongside display_app's render loop in the same uasyncio event
loop. Settings are read fresh from config_store by display_app on every
refresh cycle, so saving a change here takes effect on the next
scheduled departure fetch without needing a restart.
"""
import json
import machine
import uasyncio
from phew import get_ip_address, server

import config_store
import wifi_manager

MAX_SEARCH_RESULTS = 20
STATIONS_FILE = "stations.txt"
VALID_PROVIDERS = ("rtt", "darwin")


def _search_stations(query):
    # ~2600 stations as a flat "CRS,Name" text file, all pure ASCII.
    # This has gone through two slower designs, both confirmed on real
    # hardware:
    #   1. `from stations import STATIONS` (a Python tuple literal) --
    #      materializes the whole list as live objects on the heap just
    #      to search it, enough to exhaust RAM once the display and web
    #      server are also running.
    #   2. Reading the file as `str` and scanning with `str.find(sub,
    #      start)` at an advancing offset -- on this MicroPython build,
    #      `str.find`/slicing with a nonzero start is O(n) per call (it
    #      appears to re-walk from the start of the string each time,
    #      presumably to resolve a codepoint offset to a byte offset),
    #      making the full scan O(n^2): ~26 seconds for one search.
    # Reading as `bytes` instead avoids that codepoint-offset walk
    # entirely (byte offsets are direct), bringing a full scan down to
    # ~400-700ms, and only the handful of matched lines get decoded to
    # `str`. Safe because the dataset is confirmed pure ASCII (see
    # tools/generate_stations.py).
    query = query.strip().lower()
    if not query:
        return []
    query_bytes = query.encode("utf-8")

    with open(STATIONS_FILE, "rb") as f:
        data = f.read()

    starts_with = []
    contains = []
    start = 0
    length = len(data)
    while start < length:
        end = data.find(b"\n", start)
        if end == -1:
            end = length
        line = data[start:end]
        start = end + 1
        if not line or line[0:1] == b"#":
            continue
        comma = line.find(b",")
        if comma == -1:
            continue
        crs = line[:comma]
        name = line[comma + 1:]
        name_lower = name.lower()
        crs_lower = crs.lower()
        if crs_lower == query_bytes or name_lower.startswith(query_bytes):
            starts_with.append((crs.decode(), name.decode()))
            if len(starts_with) >= MAX_SEARCH_RESULTS:
                break
        elif len(contains) < MAX_SEARCH_RESULTS and (query_bytes in name_lower or query_bytes in crs_lower):
            contains.append((crs.decode(), name.decode()))

    results = (starts_with + contains)[:MAX_SEARCH_RESULTS]
    return [{"crs": crs, "name": name} for crs, name in results]


def _status_payload():
    board = config_store.load_board()
    return {
        "ip": get_ip_address(),
        "hostname": wifi_manager.HOSTNAME,
        "station_crs": board["station_crs"],
        "station_name": board["station_name"],
        "platforms": board["platforms"],
        "num_services": board["num_services"],
        "refresh_seconds": board["refresh_seconds"],
        "brightness": board["brightness"],
        "scroll_speed": board["scroll_speed"],
        "api_provider": board["api_provider"],
        "rtt_token_set": bool(board["rtt_token"]),
        "darwin_credentials_set": bool(board["darwin_credentials"]),
    }


def register_routes():
    @server.route("/", methods=["GET"])
    def index(request):
        return server.serve_file("www/control_panel.html")

    @server.route("/api/status", methods=["GET"])
    def status(request):
        return json.dumps(_status_payload()), 200, "application/json"

    @server.route("/api/stations/search", methods=["GET"])
    def search(request):
        results = _search_stations(request.query.get("q", ""))
        return json.dumps(results), 200, "application/json"

    @server.route("/api/config", methods=["POST"])
    def update_config(request):
        form = request.data if request.data else request.form
        updates = {}

        if "station_crs" in form:
            updates["station_crs"] = form["station_crs"].strip().upper()[:3]
        if "station_name" in form:
            updates["station_name"] = form["station_name"].strip()
        if "platforms" in form:
            updates["platforms"] = form["platforms"].strip()
        if "api_provider" in form and form["api_provider"] in VALID_PROVIDERS:
            updates["api_provider"] = form["api_provider"]
        if "rtt_token" in form and form["rtt_token"].strip():
            updates["rtt_token"] = form["rtt_token"].strip()
        if "darwin_credentials" in form and form["darwin_credentials"].strip():
            updates["darwin_credentials"] = form["darwin_credentials"].strip()

        if "num_services" in form:
            try:
                updates["num_services"] = max(1, min(15, int(form["num_services"])))
            except (ValueError, TypeError):
                pass
        if "refresh_seconds" in form:
            try:
                updates["refresh_seconds"] = max(20, min(600, int(form["refresh_seconds"])))
            except (ValueError, TypeError):
                pass
        if "brightness" in form:
            try:
                updates["brightness"] = max(0.05, min(1.0, float(form["brightness"])))
            except (ValueError, TypeError):
                pass
        if "scroll_speed" in form:
            try:
                updates["scroll_speed"] = max(0.2, min(3.0, float(form["scroll_speed"])))
            except (ValueError, TypeError):
                pass

        config_store.save_board(**updates)
        return json.dumps(_status_payload()), 200, "application/json"

    @server.route("/api/wifi/forget", methods=["POST"])
    def forget_wifi(request):
        config_store.clear_wifi()

        async def _reboot_soon():
            await uasyncio.sleep(2)
            machine.reset()

        uasyncio.get_event_loop().create_task(_reboot_soon())
        return json.dumps({"ok": True}), 200, "application/json"

    @server.catchall()
    def catchall(request):
        return "Not found", 404, "text/plain"
