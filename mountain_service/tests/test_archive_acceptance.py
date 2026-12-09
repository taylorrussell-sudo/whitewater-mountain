"""Test activation evidence against real detached synthetic archive rows."""

import hashlib
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory

from analysis.archive_expansion import fixtures
from mountain_service import archive, archive_acceptance, archive_format, sources, store

PROFILE = archive_format.PROFILE


def accepted_payload(key, retrieved_us):
    """Contract-shaped dry/cold fixtures, including the qualified HRDPS tail."""
    model = archive.SOURCES[key]
    payload = fixtures.response(key, retrieved_us // 1_000_000, 847, stress=True)
    if key == PROFILE:
        for level in sources.LEVELS:
            height = 200 + (1000 - level) * 13
            payload["hourly"][f"temperature_{level}hPa"] = [-5 if height > 1550 else None] * model.hours
            payload["hourly"][f"geopotential_height_{level}hPa"] = [height] * model.hours
        # Some upper slots are missing, while several adjacent usable levels remain.
        payload["hourly"]["temperature_500hPa"][3] = None
    else:
        for row in payload:
            for field, unit in archive_format.POINT_FIELDS.items():
                value = -3 if unit == "°C" else 0
                horizon = 40 if key == "hrdps" else 170
                row["hourly"][field] = [value] * horizon + [None] * (model.hours - horizon)
    return payload


def packet(key, retrieved_us, *, expanded=True, payload=None):
    now = archive_format.utc(retrieved_us)
    source = archive.SOURCES[key]
    if payload is None:
        payload = accepted_payload(key, retrieved_us)
    if expanded:
        return archive_format.packet(key, archive_format.request_for(key, now), payload, retrieved_us)
    return archive.envelope(source, source.url(now), source.normalize(payload, now), retrieved_us)


class RestoredCoverageTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db_path = Path(directory.name) / "archive.sqlite"
        archive.prepare(self.db_path)
        self.since = fixtures.START * 1_000_000
        self.retrieved = self.since + 1_000_000
        with archive.connect(self.db_path, write=True) as db:
            db.execute("PRAGMA user_version=2")

    def write(self, key, *, expanded=True, payload=None, retrieved=None, ingested=None):
        retrieved = self.retrieved if retrieved is None else retrieved
        ingested = retrieved + 100 if ingested is None else ingested
        with archive.connect(self.db_path, write=True) as db:
            archive.record(db, self.db_path, packet(key, retrieved, expanded=expanded, payload=payload),
                           version=2, clock=lambda: ingested * 1000)

    def write_malformed(self, key, revision):
        raw = store.encode(revision).encode()
        digest = hashlib.sha256(raw).hexdigest()
        # A deliberately invalid restored revision bypasses the writer's envelope check.
        with archive.connect(self.db_path, write=True) as db, db:
            db.execute("INSERT INTO revision VALUES (?, ?)", (digest, zlib.compress(raw)))
            db.execute("INSERT INTO sighting(source,retrieved_us,ingested_us,revision_hash) VALUES (?,?,?,?)",
                       (key, self.retrieved, self.retrieved + 100, digest))

    def report(self, stage=3, *, after_id=0, through=None):
        with archive.connect(self.db_path) as db:
            return archive_acceptance.report(db, stage, self.since, after_id,
                                             through if through is not None else self.retrieved + 10_000)

    def test_valid_tail_zeros_and_no_crossing(self):
        for key in (*archive.POINT_SOURCES, PROFILE):
            self.write(key)
        result = self.report()
        self.assertEqual(result["errors"], [])
        for point in result["sources"]["hrdps"]["coverage"].values():
            for field in ("precipitation", "rain", "snowfall_water_equivalent"):
                self.assertEqual(point["variables"][field],
                                 {"state": "returned", "unit": "mm", "support_seconds": [-3600, 0],
                                  "numeric": 40, "zero": 40, "missing": 8, "near_numeric": 24})
            self.assertEqual(point["variables"]["wet_bulb_temperature_2m"]["support_seconds"], [0, 0])
        profile = result["sources"][PROFILE]["coverage"]
        self.assertEqual(profile["hourly_states"], {"no_crossing_in_sampled_layers": 72})
        self.assertEqual(profile["near_usable"], 24)
        self.assertEqual(profile["terrain_m"], 1550)
        self.assertEqual(profile["missing_level_slots"], {500: 1})
        self.assertGreater(profile["below_terrain_slots"][1000], 0)

    def test_missing_model_and_activation_bounds(self):
        self.write("ifs", expanded=False, retrieved=self.since - 1)
        self.write("ifs", expanded=False)
        self.write("hrdps", expanded=False, ingested=self.retrieved + 20_000)
        self.assertEqual(self.report(1)["errors"],
                         ["hrdps/both_sites/capture: no eligible sighting in restored snapshot"])
        errors = self.report(1, after_id=2)["errors"]
        self.assertIn("ifs/both_sites/capture: no eligible sighting in restored snapshot", errors)

    def test_optional_omitted_all_null_and_rejected(self):
        payload = accepted_payload("ifs", self.retrieved)
        lodge, nelson = payload
        lodge["hourly"].pop("snowfall_water_equivalent")
        lodge["hourly_units"].pop("snowfall_water_equivalent")
        nelson["hourly"]["rain"] = [None] * 170
        nelson["hourly_units"]["precipitation"] = "cm"
        self.write("ifs", payload=payload)
        result = self.report()
        self.assertIn("ifs/lodge/snowfall_water_equivalent: omitted", result["errors"])
        self.assertIn("ifs/nelson/rain: all-null array", result["errors"])
        self.assertIn("ifs/nelson/precipitation: rejected", result["errors"])
        nelson = result["sources"]["ifs"]["coverage"]["nelson"]["variables"]
        self.assertEqual(nelson["rain"]["missing"], 170)
        self.assertEqual(nelson["precipitation"]["state"], "rejected")

    def test_missing_site_invalid_axis_units_and_support_are_reported(self):
        first = archive_format.unpack(packet("ifs", self.retrieved))["revision"]
        first["points"].pop("nelson")
        first["points"]["lodge"]["response"]["hourly"]["time"][1] += 10
        self.write_malformed("ifs", first)
        second = archive_format.unpack(packet("hrdps", self.retrieved))["revision"]
        second["valid_intervals"]["wet_bulb_temperature_2m"] = [-3600, 0]
        second["points"]["nelson"]["response"]["hourly_units"]["rain"] = "cm"
        self.write_malformed("hrdps", second)
        errors = self.report()["errors"]
        self.assertIn("ifs/nelson/capture: site missing", errors)
        self.assertIn("ifs/lodge/time: invalid continuous UTC hourly axis", errors)
        self.assertIn("hrdps/lodge/wet_bulb_temperature_2m: unexpected valid-time support", errors)
        self.assertIn("hrdps/nelson/rain: unexpected unit", errors)

    def test_too_little_numeric_coverage_and_latest_legacy_fallback(self):
        payload = accepted_payload("ifs", self.retrieved)
        payload[0]["hourly"]["rain"][24:] = [None] * 146
        self.write("ifs", payload=payload)
        self.assertIn("ifs/lodge/rain: numeric coverage 24/153 required slots", self.report()["errors"])
        self.write("ifs", expanded=False, retrieved=self.retrieved + 1000)
        self.assertIn("ifs/both_sites/capture: expanded point record required", self.report()["errors"])

    def test_missing_profile_array_and_all_null_profile(self):
        payload = accepted_payload(PROFILE, self.retrieved)
        for field in sources.PROFILE_FIELDS:
            payload["hourly"][field] = [None] * 72
        self.write(PROFILE, payload=payload)
        self.assertIn(f"{PROFILE}/lodge_grid/pressure_profile: 0/20 required next-day profiles "
                      "with adjacent above-terrain samples", self.report(2)["errors"])
        payload["hourly"].pop("temperature_500hPa")
        payload["hourly_units"].pop("temperature_500hPa")
        self.write(PROFILE, payload=payload)
        result = self.report(2)
        self.assertIn(f"{PROFILE}/lodge_grid/temperature_500hPa: omitted", result["errors"])
        fields = result["sources"][PROFILE]["coverage"]["variables"]
        self.assertEqual(fields["geopotential_height_500hPa"]["state"], "all_null")
