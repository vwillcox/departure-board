"""Client for the Darwin Live Departure Board, via the Rail Data
Marketplace (https://raildata.org.uk -- search the catalogue for "Live
Departure Board", published by Rail Delivery Group, and subscribe).

An earlier version of this module talked directly to
lite.realtime.nationalrail.co.uk using HTTP Basic Auth, based on the
publicly-documented LDBWS API. That's wrong for RDM-issued
subscriptions: RDM proxies this product through its own API gateway at
a per-product URL, and authenticates with a static `x-apikey` header
(the subscription's Consumer Key) instead. Verified directly from the
product's own "Specification" tab (visible once subscribed) on
raildata.org.uk, which shows the exact gateway URL and a
`curl -H 'x-apikey:<apikey>' ...` example.

`api_key` here is that Consumer Key -- a single string, not a
username:password pair.

urequests is imported lazily inside get_departures() rather than at
module level, so parse_station_board() can be unit tested with a
desktop CPython interpreter (see tools/test_darwin_parse.py) without
that MicroPython-only import.
"""

API_BASE = "https://api1.raildata.org.uk/1010-live-departure-board-dep1_2/LDBWS/api/20220120"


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


def get_departures(api_key, crs, num_rows=8):
    if not api_key:
        raise DarwinError("No API key configured")
    if not crs:
        raise DarwinError("No station selected")

    import urequests

    url = "{}/GetDepartureBoard/{}?numRows={}".format(API_BASE, crs, num_rows)
    headers = {"x-apikey": api_key}

    response = urequests.get(url, headers=headers)
    try:
        if response.status_code in (401, 403):
            raise DarwinError("Rejected (%d) -- check the API key in the control panel" % response.status_code)
        if response.status_code != 200:
            raise DarwinError("HTTP %d from Darwin" % response.status_code)
        data = response.json()
    finally:
        response.close()

    return parse_station_board(data)
