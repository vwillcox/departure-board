"""Client for National Rail's Live Departure Board web service (LDBWS).

As of 2026 this is a plain JSON REST API (formerly a SOAP/XML service),
reached via a subscription on the Rail Data Marketplace
(https://raildata.org.uk -- search the catalogue for "Live Departure
Board", published by Rail Delivery Group). Verified directly against
the live OpenAPI spec at
https://realtime.nationalrail.co.uk/LDBWS/static/ldbws.json and the
endpoint itself (a GET with no/invalid credentials correctly returns
401, confirming the URL and auth scheme below).

Authentication is plain HTTP Basic Auth: an `Authorization: Basic
<base64(username:password)>` header. The exact username/password your
marketplace subscription issues aren't documented publicly -- they show
up on your own subscription's "Specification" tab once approved -- so
this module just takes a single `credentials` string in "user:pass"
form (whatever raildata.org.uk gives you, pasted as-is) and encodes it.

urequests and binascii are imported lazily inside get_departures()
rather than at module level, so parse_station_board() can be unit
tested with a desktop CPython interpreter (see
tools/test_darwin_parse.py) without those MicroPython-only imports.
"""

API_BASE = "https://lite.realtime.nationalrail.co.uk/LDBWS/api/20220120"


class DarwinError(Exception):
    pass


def _parse_service_item(item):
    destination = ""
    dest_list = item.get("destination")
    if dest_list:
        destination = dest_list[0].get("locationName") or ""

    return {
        "std": item.get("std") or "",
        "etd": item.get("etd") or "On time",
        "platform": item.get("platform"),  # None means not yet allocated
        "operator": item.get("operator") or "",
        "destination": destination,
    }


def parse_station_board(data):
    """Turn a decoded StationBoard JSON object into board data. Exposed
    separately from get_departures() so it can be unit tested without
    network access -- see tools/test_darwin_parse.py.
    """
    services = [_parse_service_item(item) for item in (data.get("trainServices") or [])]
    return {"location_name": data.get("locationName") or "", "services": services}


def get_departures(credentials, crs, num_rows=8):
    if not credentials:
        raise DarwinError("No API credentials configured")
    if not crs:
        raise DarwinError("No station selected")

    import binascii
    import urequests

    url = "{}/GetDepartureBoard/{}?numRows={}".format(API_BASE, crs, num_rows)
    auth = binascii.b2a_base64(credentials.encode("utf-8")).decode("utf-8").strip()
    headers = {"Authorization": "Basic " + auth}

    response = urequests.get(url, headers=headers)
    try:
        if response.status_code == 401:
            raise DarwinError("Rejected (401) -- check the API credentials in the control panel")
        if response.status_code != 200:
            raise DarwinError("HTTP %d from Darwin" % response.status_code)
        data = response.json()
    finally:
        response.close()

    return parse_station_board(data)
