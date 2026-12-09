"""Request each proposed expanded Open-Meteo point shape once and print coverage only."""

import argparse
from datetime import datetime, timezone

from mountain_service import archive_format, sources, store
from mountain_service.collect import FetchError, fetch_json


def qualify():
    for key, source in archive_format.POINT_MODELS.items():
        start = datetime.now(timezone.utc)
        request = archive_format.request_for(key, start)
        try:
            payload = fetch_json(request)
        except FetchError as error:
            print(store.encode({"model": key, "error": error.code, "policy": error.policy}))
            # Stop on any failed response. A new invocation is a new request budget.
            return 1
        received = datetime.now(timezone.utc)
        try:
            _, points = archive_format.point_response(key, payload, received)
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
            print(store.encode({"model": key, "error": "unexpected_schema"}))
            return 1
        evidence = {}
        for name, point in zip(sources.POINTS, points):
            row = point["response"]
            axis = row["hourly"]["time"]
            columns = {}
            for field, state in point["optional_fields"].items():
                values = row["hourly"].get(field, [])
                indexes = [index + 1 for index, value in enumerate(values) if value is not None]
                columns[field] = {"state": state, "unit": row["hourly_units"].get(field),
                                  "nonnull": len(indexes), "null": len(values) - len(indexes),
                                  "first_last_valid_slots": [indexes[0], indexes[-1]] if indexes else None,
                                  "support_seconds": archive_format.POINT_SUPPORT[field]}
            evidence[name] = {"hours_requested": source.hours, "hours_returned": len(axis),
                              "hours_span": (axis[-1] - axis[0]) // 3600 + 1, "fields": columns}
        print(store.encode({"model": key, "retrieved_at": received.isoformat(), "sites": evidence}))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--one-shot", action="store_true", required=True,
                        help="issue at most two public requests, with no retries")
    parser.parse_args()
    return qualify()


if __name__ == "__main__":
    raise SystemExit(main())
