"""Offline regressions. Use only synthetic state and the named local Git objects."""
import json
import random
import socket
import subprocess
import time
import sys
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import qualify as q
from mountain_service import archive, archive_format as fmt, archive_writer, collect, sources, store

V1 = "6f99edd726585a3a8de4254bbc2ab0b97497cb21"
MONTHLY = "82dcf89bac7e6c28c7849d3cb317243f9271de23"
RELEASE = "481401899a6d2604eb058b3e0f75baf20e6358a5"  # repository v0.7.0 merge, not a host assertion


class Qualification(unittest.TestCase):
    def test_shape_and_cost(self):
        for key in ("ifs", "hrdps"):
            rows = q.point_rows(key, q.START, 31, True)
            for n in (3, 5, 7, 9):
                url, body, raw, wire = q.point_packet(key, q.START, rows, n)
                self.assertLessEqual(len(wire), 65536)
                self.assertLessEqual(len(raw), 131072)
                self.assertEqual(q.weighted(n, len(body), archive.SOURCES[key].hours), 2)
                if n in (5, 9):
                    with self.assertRaises(ValueError):
                        fmt.unpack(wire)
                else:
                    self.assertEqual(fmt.unpack(wire)["revision"]["request"], url)
        self.assertEqual(q.weighted(34, 1, 72), 3.4)
        for manual, expected in [(0, 20), (6, 38)]:
            events = list(q.schedule(manual))
            self.assertEqual(len(events), q.DAYS*expected)
            self.assertAlmostEqual(sum(3.4 if k == q.PROFILE else 2 for _, k in events)/q.DAYS,
                                   90 if manual else 45.6)

    def test_wire_limits(self):
        # Distinguish framing bound from zlib expansion limit, including exact equality.
        exact = b"x"*fmt.MAX_JSON
        self.assertEqual(fmt.decode_zlib(zlib.compress(exact)), exact)
        for raw in (zlib.compress(exact+b"x"), zlib.compress(exact)+zlib.compress(b"x"),
                    zlib.compress(exact)[:-1]):
            with self.assertRaises(ValueError):
                fmt.decode_zlib(raw)
        with self.assertRaisesRegex(ValueError, "Oversized"):
            fmt.unpack(b"x"*(archive.MAX_ENVELOPE+1))
        with patch.object(fmt, "revision", return_value={"data": random.Random(1).randbytes(60000).hex()}):
            with self.assertRaisesRegex(fmt.Oversized, "compressed"):
                fmt.packet("ifs", "", None, q.START*q.US)

    def test_thresholds_are_not_study_coverage(self):
        self.assertTrue(q.support(24, 1, 36)["gate"])
        self.assertFalse(q.support(24, 1, 35)["gate"])
        self.assertEqual(q.support(24, 1, 40, hole=True),
                         dict(gate=True, common=23, expected=17, snow="ok", water=False))
        self.assertTrue(q.support(36, 3, 40)["water"])
        self.assertEqual(q.support(36, 4, 40)["snow"], "missing tail")
        self.assertFalse(q.support(48, 1, 48)["water"])
        self.assertEqual(q.support(24, 7, 40)["snow"], "stale capture")
        self.assertEqual(q.support(24, 0, 40)["snow"], "ingestion clock")

    def test_mass_conflict_is_retained_but_unsuitable(self):
        stamp = q.START*q.US
        payload = q.accepted_payload("ifs", stamp)
        payload[0]["hourly"][q.SOLID][2] = 2  # total is still zero
        revision = fmt.unpack(q.packet("ifs", stamp, payload=payload))["revision"]
        errors = []
        q.gates.point_evidence("ifs", revision, stamp, True, errors)
        self.assertEqual(errors, [])
        self.assertEqual(revision["points"]["lodge"]["response"]["hourly"][q.SOLID][2], 2)
        # This intentionally conflicts with forecast-1 mass validation.
        with patch.object(q.match, "select", side_effect=AssertionError("unexpected selection")):
            validate = q.match.validate

            def inconsistent(plan):
                plan["forecasts"][0]["hours"][2]["solid_mm"] = 2
                validate(plan)

            with patch.object(q.match, "validate", inconsistent):
                with self.assertRaisesRegex(ValueError, "solid water exceeds total"):
                    q.support(24, 1, 40)

    def test_readiness_can_change_during_request(self):
        # Actual collector + synthetic fetch. Status passes before fetch, fails at offer.
        with TemporaryDirectory() as tmp:
            cache = Path(tmp)/"cache.sqlite"
            store.prepare(cache)
            address = Path(tmp)/"ingest.sock"
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as rx:
                rx.bind(str(address))
                address.chmod(0o600)
                info = address.stat()
                sender = archive_writer.Sender(address, expanded_points=True, pin=q.fixtures.PIN_V2,
                                               identifier="00000000-0000-4000-8000-000000000001")
                status = dict(report_at=store.iso(time.time()), status="ready",
                              compatibility=sender.required, socket=[info.st_dev, info.st_ino])
                archive.atomic_json(address.with_name("status.json"), status)
                self.assertTrue(sender.expanded_ready(sources.IFS))
                self.check_fetch(sender, address, cache)

    def check_fetch(self, sender, address, cache):
        calls = []

        def fetch(url):
            calls.append(url)
            address.unlink()  # Simulate the receiver disappearing during fetch.
            return q.accepted_payload("ifs", q.START*q.US)

        with patch.object(sender, "_offer") as send:
            collect.Collector(cache, [sources.IFS], clock=lambda: q.START,
                              fetch=fetch, archive_sender=sender).cycle()
            self.assertEqual(calls, [fmt.request_for("ifs", None)])
            send.assert_not_called()
            self.assertEqual(sender.drops["ifs", "incompatible_writer"], 1)
            with store.connect(cache) as db:
                self.assertIsNone(store.state(db, "ifs")["error"])

    def test_local_stages_preserve_history_and_fail_closed(self):
        # Exercise data gates on detached copies only, no configuration or receipt simulation.
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed = root/"legacy.sqlite"
            archive.prepare(seed)
            t = q.START*q.US
            with archive.connect(seed, write=True) as db:
                for key in archive.POINT_SOURCES:
                    archive.record(db, seed, q.packet(key, t, expanded=False), clock=lambda: t*1000)
            previous = q.migration.audit(seed)
            stage = root/"candidate"
            stage.mkdir(mode=0o700)
            q.migration.prepare_monthly(seed, stage, clock=lambda: t*1000)
            path = stage/q.segments.LAYOUT/q.segments.CATALOG
            active = path.parent/q.segments.load(path)["active"]["name"]
            for step in range(5):
                after = previous["last_sighting_id"]
                t += 6*3600*q.US
                if step:
                    with archive.connect(active, write=True) as db:
                        archive.configure_writer(db, version=2)
                        for key in archive.SOURCES if step >= 2 else archive.POINT_SOURCES:
                            frame = q.packet(key, t, expanded=(key == q.PROFILE or step >= 3))
                            archive.record(db, active, frame, version=2, after_id=2,
                                           clock=lambda: (t+1)*1000)
                        if step == 4:
                            # Legacy reversion with equal retrieval, higher ID.
                            frame = q.packet("hrdps", t, expanded=False)
                            archive.record(db, active, frame, version=2, after_id=2,
                                           clock=lambda: (t+2)*1000)
                scratch = root/str(step)
                scratch.mkdir(mode=0o700)
                q.recover(scratch, path, True, 2)
                restored = scratch/"restore"/q.segments.CATALOG
                audit = q.migration.audit(restored, prefix_id=after)
                self.assertEqual(audit["prefix_sha256"], previous["history_sha256"])
                self.assertEqual(audit["archive_uuid"], previous["archive_uuid"])
                previous = audit
                if step:
                    with q.segments.Reader(restored) as reader:
                        report = q.gates.report(None, min(step, 3), t-1, after, t+3, reader=reader)
                        if step <= 3:
                            self.assertEqual(report["errors"], [])
                            self.assertTrue(q.gates.report(None, step, t-1, after, t, reader=reader)["errors"])
                        else:
                            self.assertIn("expanded point record required", str(report["errors"]))
                            self.assertEqual(reader.select("hrdps", t)[0], after+4)
            # Corrupt just the detached legacy segment without changing length.
            damaged = restored.parent/q.segments.name(0)
            with damaged.open("r+b") as file:
                byte = file.read(1)[0]
                file.seek(0)
                file.write(bytes([byte ^ 1]))
            with self.assertRaisesRegex(ValueError, "checksum"):
                q.backup.verify(restored.parent, layout="monthly", **q.MODE)
            self.assertEqual(q.migration.audit(seed)["last_sighting_id"], 2)

    def test_pinned_interoperability(self):
        # Load pure Python from immutable local objects only. The test never fetches.
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for pin in (V1, RELEASE, MONTHLY):
                subprocess.run(["git", "--no-replace-objects", "archive", "--format=zip",
                                "--output", str(root/pin), pin, "--", "mountain_service", "poc"],
                               cwd=q.HERE.parents[1], check=True)

            def run(pin, script, data=None):
                bootstrap = ("import json, sys, pathlib, os; os.umask(0o077); "
                             "sys.path.insert(0, sys.argv[1]); root=pathlib.Path.cwd()\n")
                return subprocess.check_output([sys.executable, "-IB", "-c", bootstrap+script, str(root/pin)],
                                               cwd=root, input=data)

            for pin, version in [(V1, "0.5.1"), (RELEASE, "0.7.0"), (MONTHLY, "0.5.3")]:
                report = json.loads(run(pin, """
import runpy
sys.argv = ['forecast_archive', 'compatibility']
runpy.run_module('mountain_service.forecast_archive', run_name='__main__')
"""))
                self.assertEqual(report["runtime_version"], version)
                self.assertEqual((report["schema_version"], report["handoff_contract"],
                                  report["application_id"]), (1, 1, archive.APP_ID))
                if pin != V1:
                    self.assertEqual(report["expansion"], archive_writer.expanded_compatibility())
                    self.assertEqual(report["monthly_catalog"], 1)
                    self.assertEqual(report["staged_acceptance"], 1)
                else:
                    self.assertNotIn("expansion", report)
            stamp = q.START*q.US
            rows = {k: q.accepted_payload(k, stamp) for k in archive.SOURCES}
            frames = run(RELEASE, """
from mountain_service import archive, archive_format as f
t, rows = json.load(sys.stdin)
now = f.utc(t)
for k, row in rows.items():
    src = archive.SOURCES[k]
    if k != f.PROFILE:
        print(archive.envelope(src, src.url(now), src.normalize(row, now), t).hex())
for k, row in rows.items():
    print(f.packet(k, f.request_for(k, now), row, t).hex())
""", json.dumps([stamp, rows]).encode()).splitlines()
            self.assertEqual(len(frames), 5)
            run(V1, """
from mountain_service import archive
p = root/'points.sqlite'
archive.prepare(p)
with archive.connect(p, write=True) as db:
    archive.configure_writer(db)
    for frame in sys.stdin:
        archive.record(db, p, bytes.fromhex(frame))
""", b"\n".join(frames[:2]))
            result = json.loads(run(MONTHLY, """
from mountain_service import archive, archive_segments as s, archive_migration as m
p = root/'points.sqlite'
stage = root/'scratch'
stage.mkdir(mode=0o700)
proof = m.prepare_monthly(p, stage, prefix_id=2)
catalog = stage/s.LAYOUT/s.CATALOG
file = catalog.parent/s.load(catalog)['active']['name']
with archive.connect(file, write=True) as db:
    archive.configure_writer(db, version=2)
    for frame in sys.stdin:
        archive.record(db, file, bytes.fromhex(frame), version=2, after_id=2)
with archive.connect(file, write=True) as db:
    db.execute('PRAGMA journal_mode=DELETE')
audit = m.audit(catalog, prefix_id=2)
print(json.dumps([proof['audit']['history_sha256']==audit['prefix_sha256'], audit['contracts']]))
""", b"\n".join(frames[2:]+frames[:2])))
            self.assertEqual(result, [True, {"1": 4, "2": 3}])


if __name__ == "__main__":
    unittest.main()
