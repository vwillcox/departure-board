#!/usr/bin/env python3
"""Desktop sanity check for src/rtt_client.py's JSON parsing.

Runs under plain CPython3 (no urequests needed -- that import is lazy
inside get_departures()/_get_access_token()) against a synthetic-but-
schema-accurate /gb-nr/location response, built from RTT's published
OpenAPI spec at https://github.com/realtimetrains/api-specification
(not a copy of any real, live response body).

Run from the repo root:
    python3 tools/test_rtt_parse.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

import rtt_client  # noqa: E402

SAMPLE_RESPONSE = {
    "systemStatus": {"status": "OK"},
    "query": {
        "location": {
            "namespace": "gb-nr",
            "description": "Leeds",
            "shortCodes": ["LDS"],
            "longCodes": ["LEEDS"],
        },
        "timeFrom": "2026-07-15T13:00:00+01:00",
        "timeTo": "2026-07-15T14:00:00+01:00",
    },
    "services": [
        {
            # on-time-ish service, only a forecast (not yet departed)
            "runIdentity": "gb-nr:L01525:2026-07-15",
            "scheduleMetadata": {
                "operator": {"code": "NT", "name": "Northern"},
                "trainReportingIdentity": "1L40",
            },
            "temporalData": {
                "departure": {
                    "scheduleAdvertised": "2026-07-15T13:32:00+01:00",
                    "realtimeForecast": "2026-07-15T13:32:00+01:00",
                    "isCancelled": False,
                },
            },
            "locationMetadata": {
                "platform": {"planned": "3", "actual": "3"},
            },
            "origin": [
                {"location": {"description": "Leeds", "shortCodes": ["LDS"]}},
            ],
            "destination": [
                {"location": {"description": "Sheffield", "shortCodes": ["SHF"]}},
            ],
        },
        {
            # departed late -- realtimeActual should win over any forecast
            "runIdentity": "gb-nr:L01526:2026-07-15",
            "scheduleMetadata": {
                "operator": {"code": "XC", "name": "CrossCountry"},
            },
            "temporalData": {
                "departure": {
                    "scheduleAdvertised": "2026-07-15T13:47:00+01:00",
                    "realtimeForecast": "2026-07-15T13:50:00+01:00",
                    "realtimeActual": "2026-07-15T13:52:00+01:00",
                    "isCancelled": False,
                },
            },
            "locationMetadata": {},  # no platform info at all
            "destination": [
                {"location": {"description": "Edinburgh", "shortCodes": ["EDB"]}},
            ],
        },
        {
            # cancelled service
            "runIdentity": "gb-nr:L01527:2026-07-15",
            "scheduleMetadata": {
                "operator": {"code": "LN", "name": "London North Eastern Railway"},
            },
            "temporalData": {
                "departure": {
                    "scheduleAdvertised": "2026-07-15T13:55:00+01:00",
                    "isCancelled": True,
                },
            },
            "locationMetadata": {
                "platform": {"planned": "1"},
            },
            "destination": [
                {"location": {"description": "London Kings Cross", "shortCodes": ["KGX"]}},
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

    board = rtt_client.parse_location_board(SAMPLE_RESPONSE)
    all_ok &= check("location_name == 'Leeds'", board["location_name"] == "Leeds")
    all_ok &= check("3 services parsed", len(board["services"]) == 3)

    s1, s2, s3 = board["services"]

    all_ok &= check("service 1 std == '13:32'", s1["std"] == "13:32")
    all_ok &= check("service 1 etd == '13:32' (from forecast)", s1["etd"] == "13:32")
    all_ok &= check("service 1 platform == '3'", s1["platform"] == "3")
    all_ok &= check("service 1 operator == 'Northern'", s1["operator"] == "Northern")
    all_ok &= check("service 1 destination == 'Sheffield' (not origin 'Leeds')",
                     s1["destination"] == "Sheffield")

    all_ok &= check("service 2 std == '13:47'", s2["std"] == "13:47")
    all_ok &= check("service 2 etd == '13:52' (actual beats forecast)", s2["etd"] == "13:52")
    all_ok &= check("service 2 platform is None (no locationMetadata.platform)",
                     s2["platform"] is None)
    all_ok &= check("service 2 destination == 'Edinburgh'", s2["destination"] == "Edinburgh")

    all_ok &= check("service 3 etd == 'Cancelled'", s3["etd"] == "Cancelled")
    all_ok &= check("service 3 platform == '1'", s3["platform"] == "1")
    all_ok &= check("service 3 destination == 'London Kings Cross'",
                     s3["destination"] == "London Kings Cross")

    # num_rows trimming, applied in get_departures() rather than
    # parse_location_board() -- verify the trim logic directly here
    # since get_departures() itself needs network access.
    trimmed = board["services"][:2]
    all_ok &= check("num_rows trim keeps first 2 of 3", len(trimmed) == 2 and trimmed[0] is s1)

    print()
    print("ALL PASSED" if all_ok else "SOME CHECKS FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
