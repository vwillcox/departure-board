"""STA-mode wifi connection helpers, on top of phew's connect_to_wifi."""
import time

import network
from phew import connect_to_wifi

HOSTNAME = "departure-board"
CONNECT_ATTEMPTS = 3


def _set_hostname(hostname):
    # The hostname API has moved around across MicroPython versions/ports,
    # so try the known variants and ignore whichever don't exist.
    try:
        network.hostname(hostname)
    except (AttributeError, TypeError):
        pass
    try:
        network.WLAN(network.STA_IF).config(hostname=hostname)
    except (AttributeError, ValueError, OSError):
        pass


def connect(ssid, password, timeout_seconds=20):
    """Try to join a saved network, retrying a few times before giving up.

    The RP2040's wifi chip occasionally fails to associate on the first
    attempt right after a reset (a known cyw43 quirk) even with correct
    credentials in range, so a single failed attempt isn't treated as
    "wrong password" -- the STA interface is power-cycled and retried a
    couple of times before falling back to setup mode.
    """
    _set_hostname(HOSTNAME)
    wlan = network.WLAN(network.STA_IF)
    for attempt in range(CONNECT_ATTEMPTS):
        ip = connect_to_wifi(ssid, password, timeout_seconds=timeout_seconds)
        if ip:
            return ip
        if attempt < CONNECT_ATTEMPTS - 1:
            wlan.active(False)
            time.sleep(1)
            wlan.active(True)
    return None


def scan_networks():
    """Return nearby access points as a list of dicts, strongest signal first."""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    seen = set()
    results = []
    for entry in wlan.scan():
        ssid_bytes, _bssid, _channel, rssi, security, _hidden = entry
        ssid = ssid_bytes.decode("utf-8", "ignore")
        if not ssid or ssid in seen:
            continue
        seen.add(ssid)
        results.append({"ssid": ssid, "rssi": rssi, "open": security == 0})
    results.sort(key=lambda n: -n["rssi"])
    return results
