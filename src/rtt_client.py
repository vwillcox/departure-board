"""Client for the Realtime Trains (RTT.io) Next Generation API.

Verified directly against RTT's published OpenAPI spec
(https://github.com/realtimetrains/api-specification) and the live
endpoints (unauthenticated requests correctly return 401 with a JSON
error body, confirming the URLs and auth scheme below). Free for
personal, non-commercial use -- see https://api-portal.rtt.io to sign
in and request a refresh token, and
https://www.realtimetrains.co.uk/about/developer/ for the terms.

Auth is a two-step Bearer token exchange:
  1. GET /api/get_access_token with `Authorization: Bearer <refresh_token>`
     returns a short-life access token.
  2. GET /gb-nr/location?code=<crs> with `Authorization: Bearer <access_token>`
     returns the live departure board.
Step 1 is repeated on every fetch rather than caching the access token
and tracking its expiry -- simpler and more robust on a device with no
reliable clock, and cheap enough against RTT's rate limits (two
requests per refresh cycle, default every 60s, against a 750/hour
limit).

urequests is imported lazily inside get_departures() rather than at
module level, so parse_location_board() can be unit tested with a
desktop CPython interpreter (see tools/test_rtt_parse.py) without that
MicroPython-only import.
"""

API_BASE = "https://data.rtt.io"


class RttError(Exception):
    pass


def _extract_hhmm(iso_datetime):
    # RTT returns e.g. "2026-07-15T13:45:00+01:00" already in the
    # queried location's local time (see the field descriptions in the
    # OpenAPI spec), so no timezone math is needed -- just slice out
    # the HH:MM.
    if not iso_datetime or len(iso_datetime) < 16:
        return ""
    return iso_datetime[11:16]


def _extract_platform(location_metadata):
    platform = (location_metadata or {}).get("platform")
    if not platform:
        return None
    return platform.get("actual") or platform.get("planned")


def _parse_service(item):
    temporal = item.get("temporalData") or {}
    departure = temporal.get("departure") or {}

    std = _extract_hhmm(departure.get("scheduleAdvertised"))
    if departure.get("isCancelled"):
        etd = "Cancelled"
    else:
        actual_or_forecast = departure.get("realtimeActual") or departure.get("realtimeForecast")
        etd = _extract_hhmm(actual_or_forecast) if actual_or_forecast else "On time"

    destination = ""
    dest_list = item.get("destination")
    if dest_list:
        destination = ((dest_list[0].get("location") or {}).get("description")) or ""

    operator = ((item.get("scheduleMetadata") or {}).get("operator") or {}).get("name") or ""

    return {
        "std": std,
        "etd": etd,
        "platform": _extract_platform(item.get("locationMetadata")),
        "operator": operator,
        "destination": destination,
    }


def parse_location_board(data):
    """Turn a decoded /gb-nr/location JSON object into board data.
    Exposed separately from get_departures() so it can be unit tested
    without network access -- see tools/test_rtt_parse.py.
    """
    services = [_parse_service(item) for item in (data.get("services") or [])]
    location_name = ((data.get("query") or {}).get("location") or {}).get("description") or ""
    return {"location_name": location_name, "services": services}


def _get_access_token(refresh_token):
    import urequests

    headers = {"Authorization": "Bearer " + refresh_token}
    response = urequests.get(API_BASE + "/api/get_access_token", headers=headers)
    try:
        if response.status_code == 401:
            raise RttError("Refresh token rejected (401) -- check the API token in the control panel")
        if response.status_code != 200:
            raise RttError("HTTP %d getting access token" % response.status_code)
        return response.json()["token"]
    finally:
        response.close()


def get_departures(refresh_token, crs, num_rows=8):
    if not refresh_token:
        raise RttError("No API token configured")
    if not crs:
        raise RttError("No station selected")

    import urequests

    access_token = _get_access_token(refresh_token)

    url = "{}/gb-nr/location?code={}".format(API_BASE, crs)
    headers = {"Authorization": "Bearer " + access_token}
    response = urequests.get(url, headers=headers)
    try:
        if response.status_code == 401:
            raise RttError("Access token rejected (401)")
        if response.status_code != 200:
            raise RttError("HTTP %d from RTT" % response.status_code)
        data = response.json()
    finally:
        response.close()

    board = parse_location_board(data)
    # num_rows isn't a supported query param on this endpoint (RTT
    # returns a fixed time window instead), so trim client-side.
    board["services"] = board["services"][:num_rows]
    return board
