"""Small JSON-file-backed config store for the departure board.

Two files live on device flash:
  wifi.json  -- {"ssid": str, "password": str}
  board.json -- station/platform/display/API-token settings

Both are optional; callers get sane defaults when a file is missing
or corrupt (e.g. interrupted write) rather than crashing boot.
"""
import json

WIFI_FILE = "wifi.json"
BOARD_FILE = "board.json"

BOARD_DEFAULTS = {
    "api_provider": "rtt",  # "rtt" or "darwin" -- which one actually fetches departures
    "rtt_token": "",  # RTT.io refresh token, from api-portal.rtt.io
    "darwin_credentials": "",  # "username:password" from a raildata.org.uk subscription
    "station_crs": "",
    "station_name": "",
    "platforms": "",       # comma separated, e.g. "1,2" -- empty means show all
    "num_services": 8,
    "refresh_seconds": 60,
    "brightness": 0.5,
    "scroll_speed": 1.0,
}


def _read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _write_json(path, data):
    import os

    tmp_path = path + ".tmp"
    with open(tmp_path, "w") as f:
        json.dump(data, f)
    try:
        os.remove(path)
    except OSError:
        pass
    os.rename(tmp_path, path)


def load_wifi():
    data = _read_json(WIFI_FILE)
    if not data or not data.get("ssid"):
        return None
    return {"ssid": data["ssid"], "password": data.get("password", "")}


def save_wifi(ssid, password):
    _write_json(WIFI_FILE, {"ssid": ssid, "password": password})


def clear_wifi():
    try:
        import os
        os.remove(WIFI_FILE)
    except OSError:
        pass


def load_board():
    data = _read_json(BOARD_FILE) or {}
    merged = dict(BOARD_DEFAULTS)
    merged.update(data)
    # Field was renamed from api_token -> rtt_token when the Darwin/RDM
    # option was added back in; carry forward anything already saved
    # under the old name so an existing RTT token isn't dropped.
    if "rtt_token" not in data and data.get("api_token"):
        merged["rtt_token"] = data["api_token"]
    return merged


def save_board(**updates):
    current = load_board()
    current.update(updates)
    _write_json(BOARD_FILE, current)
    return current
