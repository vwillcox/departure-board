#!/usr/bin/env python3
"""Desktop sanity check for src/darwin_client.py's JSON parsing.

Runs under plain CPython3 (no urequests needed -- that import is lazy
inside get_departures()) against a synthetic-but-schema-accurate
StationBoard JSON response, built from the published Darwin OpenAPI
spec at https://realtime.nationalrail.co.uk/LDBWS/static/ldbws.json
(not a copy of any real, live response body).

Run from the repo root:
    python3 tools/test_darwin_parse.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

import darwin_client  # noqa: E402

SAMPLE_RESPONSE = {
    "generatedAt": "2026-07-16T13:30:00+01:00",
    "locationName": "Leeds",
    "crs": "LDS",
    "platformAvailable": True,
    "trainServices": [
        {
            "std": "13:32",
            "etd": "On time",
            "platform": "3",
            "operator": "Northern",
            "operatorCode": "NT",
            "serviceID": "abcdef123",
            "origin": [{"locationName": "Leeds", "crs": "LDS"}],
            "destination": [{"locationName": "Sheffield", "crs": "SHF"}],
        },
        {
            "std": "13:47",
            "etd": "Delayed",
            "operator": "CrossCountry",
            "operatorCode": "XC",
            "serviceID": "ghijkl456",
            "destination": [
                {"locationName": "Edinburgh", "crs": "EDB", "via": "via York & Newcastle"},
            ],
        },
    ],
}

def check(label, condition):
    status = "ok" if condition else "FAIL"
    print(f"[{status}] {label}")
    return condition


def main():
    all_ok = True

    board = darwin_client.parse_station_board(SAMPLE_RESPONSE)
    all_ok &= check("location_name == 'Leeds'", board["location_name"] == "Leeds")
    all_ok &= check("2 services parsed", len(board["services"]) == 2)

    s1, s2 = board["services"]
    all_ok &= check("service 1 std == '13:32'", s1["std"] == "13:32")
    all_ok &= check("service 1 etd == 'On time'", s1["etd"] == "On time")
    all_ok &= check("service 1 platform == '3'", s1["platform"] == "3")
    all_ok &= check("service 1 operator == 'Northern'", s1["operator"] == "Northern")
    all_ok &= check("service 1 destination == 'Sheffield' (not origin 'Leeds')",
                     s1["destination"] == "Sheffield")

    all_ok &= check("service 2 std == '13:47'", s2["std"] == "13:47")
    all_ok &= check("service 2 etd == 'Delayed'", s2["etd"] == "Delayed")
    all_ok &= check("service 2 platform is None (not yet allocated)", s2["platform"] is None)
    all_ok &= check("service 2 destination == 'Edinburgh' (via text excluded)",
                     s2["destination"] == "Edinburgh")

    empty_board = darwin_client.parse_station_board({"locationName": "Nowhere"})
    all_ok &= check("missing trainServices -> empty list", empty_board["services"] == [])

    print()
    print("ALL PASSED" if all_ok else "SOME CHECKS FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
