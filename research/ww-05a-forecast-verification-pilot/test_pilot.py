"""Synthetic offline checks. No private data or services."""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from synthetic import BASE, THROUGH, fixture, forecast, observations, digest, sources
from diagnose import Stop, archive, backup, run, inventory, store
from study import (Capture, Timeline, H, U, agreements, flags, accumulation, evolution,
                   null_counts, day, report)
from pilot import board, nelson, thresholds, independent_split

PIN = "6f99edd726585a3a8de4254bbc2ab0b97497cb21"


def record(offset=0, delay=2, key="hrdps", change=0):
    t = BASE + offset
    return key, t, delay, forecast(archive.POINT_SOURCES[key], t, change=change)


class TestSnapshot(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()

    def build(self, records=None, writer=archive):
        self.dir = fixture(self.root, records, writer)
        self.db = self.dir/backup.DATABASE
        self.meta = self.dir/backup.MANIFEST
        self.sha = digest(self.dir)

    def rejected(self, code):
        with self.assertRaises(Stop) as error:
            run(self.dir,self.sha)
        self.assertEqual(error.exception.args, (code,))

    def mutate(self, sql, params=()):
        # Deliberately break a disposable fixture, reseal only the outer checksum.
        with sqlite3.connect(self.db) as db:
            db.execute(sql,params)
        db.close()
        manifest = json.loads(self.meta.read_text())
        manifest["sha256"] = sha256(self.db.read_bytes()).hexdigest()
        self.meta.write_text(store.encode(manifest)+"\n")
        self.sha = digest(self.dir)

    def test_complete_cli(self):
        self.build()
        before = [(p.read_bytes(), p.stat().st_mtime_ns) for p in [self.db,self.meta]]
        cmd = [sys.executable,"-ISB",str(HERE/"diagnose.py"),"--detached",str(self.dir)]
        result = subprocess.run(cmd,input=self.sha+"\n",capture_output=True,text=True,
                                env=dict(os.environ,HOME=str(self.root)),timeout=90)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertFalse(result.stderr)
        data = json.loads(result.stdout)
        for key,v in data["models"].items():
            self.assertEqual((v["n"],v["distinct"],v["writer_flags"]),(195,192,0))
            self.assertGreater(v["changes"][5],0)
            self.assertGreater(v["changes"][1],0)
            self.assertIsNone(v["cycles"])
        self.assertEqual(data["overnight"]["both"],23)
        self.assertEqual(data["verification"],"unscored")
        for secret in (str(self.root),self.sha,"latitude","https",json.loads(self.meta.read_text())["archive_uuid"]):
            self.assertNotIn(secret,result.stdout)
        self.assertEqual(before,[(p.read_bytes(),p.stat().st_mtime_ns) for p in [self.db,self.meta]])
        self.assertEqual(set(os.listdir(self.dir)),set(backup.ARTIFACTS))

    def test_actual_pinned_writer(self):
        # Git object only, no fetch. Persistence module uses compatible d114 source contracts.
        src = subprocess.check_output(["git","show",PIN+":mountain_service/archive.py"],cwd=HERE,
                                      env=dict(os.environ,GIT_NO_LAZY_FETCH="1"))
        path = self.root/"pinned.py"
        path.write_bytes(src)
        spec = importlib.util.spec_from_file_location("mountain_service.pinned",path)
        writer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(writer)
        self.build([record(),record(60),record(60,3,change=1),record(60,4),
                    record(7*H),record(3*H,5*H)],writer)
        m = run(self.dir,self.sha)["models"]["hrdps"]
        self.assertEqual((m["n"],m["distinct"],m["out_of_order"],m["writer_flags"],m["gaps6"]),
                         (6,4,1,1,0))
        self.assertEqual(m["lag_gt60"],1)
        with archive.connect(self.db) as db:
            line = inventory(db,THROUGH*U)["hrdps"]
        line.order()
        c,_ = line.select(BASE+60,strict=False)
        self.assertEqual(c.i,4)
        self.assertEqual(c.digest,writer.as_of(self.db,"hrdps",(BASE+60)*U)["revision_sha256"])
        self.assertEqual(line.select(BASE+60)[1],"clock_or_late")
        self.assertEqual(line.select(BASE+64)[0].i,4)
        self.assertEqual(line.select(BASE-1)[1],"absent")

    def test_interrupted_and_idle(self):
        self.build([record(),record(5*H),record(11*H)])
        v = run(self.dir,self.sha)["models"]["hrdps"]
        self.assertEqual((v["writer_flags"],v["gaps6"]),(1,1))
        self.assertGreater(v["idle_h"],500)
        self.assertEqual(v["suspect_slots"],2)
        self.assertGreater(v["idle_slots"],150)

    def test_unflagged_missed_opportunity(self):
        self.build([record(),record(6*H-1)])
        v = run(self.dir,self.sha)["models"]["hrdps"]
        self.assertEqual(v["writer_flags"],0)
        self.assertGreater(v["interval_h"][2],5.9)
        self.assertEqual(v["suspect_slots"],1)

    def test_same_axis_mask_only(self):
        a, b = record(), record(60)
        b[3]["points"]["lodge"]["values"]["snowfall"][20] = None
        self.build([a,b])
        v = run(self.dir,self.sha)["models"]["hrdps"]
        self.assertEqual(v["changes"],[0,0,1,0,0,0,0])

    def test_late_and_missing_do_not_backfill(self):
        a, b = record(), record(60)
        b[3]["points"]["nelson"]["values"]["temperature_2m"][7] = None
        self.build([a,b])
        with archive.connect(self.db) as db:
            lines = inventory(db,THROUGH*U)
        at = BASE+7*H
        result = nelson(lines,{},at,at+H)
        self.assertEqual(result[6]["coverage"]["hrdps.unavailable"],1)

    def test_hourly_and_single_model(self):
        self.build([record(0,1,"ifs")])
        details = run(self.dir,self.sha,detailed=True)
        self.assertEqual(details["at09"]["12"]["coverage"]["lodge.snowfall"],[1,0,0])
        self.assertEqual(details["day24"]["12"]["only"],[1,0])
        self.assertEqual(details["day24"]["12"]["both"],0)

    def test_clock_reversal(self):
        self.build([record(0,-5)])
        v = run(self.dir,self.sha)["models"]["hrdps"]
        self.assertEqual(v["negative_lag"],1)
        self.assertEqual(v["grid_n_ok_lodge24_late"][1:], [0,0,3])

    def test_manifest_watermarks(self):
        self.build([record()])
        meta = json.loads(self.meta.read_bytes())
        meta["source_watermarks"]["hrdps"]["captures"] = 2
        self.meta.write_text(store.encode(meta)+chr(10))
        self.sha = digest(self.dir)
        self.rejected(4)

    def test_resource_bound(self):
        self.build([])
        self.meta.write_bytes(b" " * 16385)
        self.rejected(6)

    def test_legacy_wal_header(self):
        self.build([])
        with self.db.open("r+b") as f:
            f.seek(18)
            f.write(bytes([2,2]))
        self.rejected(3)

    def test_unsupported_units(self):
        row = record()
        row[3]["units"] = dict(row[3]["units"],snowfall="mm")
        self.build([row])
        self.rejected(5)

    def test_empty(self):
        self.build([])
        self.assertEqual(run(self.dir,self.sha)["models"]["ifs"]["n"],0)

    def test_mixed_40(self):
        row = record()
        s = row[3]["points"]["lodge"]["values"]["snowfall"]
        s[0],s[9],s[40],s[41] = None,None,0,0
        self.build([row])
        stats = run(self.dir,self.sha, detailed=True)["models"]["hrdps"]["fields"]["lodge.snowfall"]
        self.assertEqual([stats[k] for k in ("40of48","tail8_only","leading","inside","tail")],
                         [1,0,1,1,6])

    def test_unsafe(self):
        self.build([record()])
        self.db.chmod(0o644)
        self.rejected(3)
        self.db.chmod(0o600)
        os.link(self.db,self.root/"extra")
        self.rejected(3)

    def test_symlink(self):
        self.build([])
        self.meta.rename(self.root/"meta")
        self.meta.symlink_to(self.root/"meta")
        self.rejected(3)

    def test_sidecar(self):
        self.build([])
        Path(str(self.db)+"-wal").touch(mode=0o600)
        self.rejected(3)

    def test_live_name(self):
        r = subprocess.run([sys.executable,"-ISB",str(HERE/"diagnose.py"),"--detached",
                            "/var/lib/whitewater-forecast-archive/archive.sqlite"],
                           capture_output=True)
        self.assertEqual((r.returncode,r.stdout,r.stderr),(3,b"",b"WW05A unsafe_or_incomplete_input\n"))

    def test_missing_manifest(self):
        self.build([])
        self.meta.unlink()
        self.rejected(3)

    def test_receipt(self):
        self.build([])
        self.sha = "0"*64
        self.rejected(4)

    def test_bad_database_hash(self):
        self.build([record()])
        with self.db.open("ab") as f:
            f.write(b"x")
        self.rejected(4)

    def test_identity(self):
        self.build([])
        self.mutate("UPDATE archive_identity SET uuid='00000000-0000-4000-8000-000000000001'")
        self.rejected(4)

    def test_schema(self):
        self.build([])
        self.mutate("CREATE TABLE extra (x)")
        self.rejected(4)

    def test_version(self):
        self.build([])
        self.mutate("PRAGMA user_version=2")
        self.rejected(4)

    def test_compression(self):
        self.build([record()])
        for blob in [zlib.compress(b"x"*300000),zlib.compress(b"{}")+b"x",
                     zlib.compress(b"{}")[:-1],zlib.compress(b"{}")]:
            self.mutate("UPDATE revision SET payload=?",(blob,))
            self.rejected(5)

    def test_bad_point_with_valid_digest(self):
        r = record()
        r[3]["points"]["nelson"]["requested_point"] = dict(sources.LODGE)
        self.build([r])
        self.rejected(5)

    def test_nelson(self):
        self.build([record(0,0,k) for k in ("ifs","hrdps")])
        with archive.connect(self.db) as db:
            lines = inventory(db,THROUGH*U)
        start = BASE+6*H
        obs = observations(self.root/"test.json",start,start+6*H)
        out = nelson(lines,obs,start,start+6*H)
        self.assertEqual(out[6]["paired"]["equal"]["n"],4)
        self.assertEqual(out[12]["paired"]["equal"]["n"],0)
        self.assertEqual(out[6]["ranking"],"withheld")
        self.assertEqual(nelson(lines,obs,start,start+6*H,age=3)[6]["paired"]["ifs"]["n"],3)


class TestScience(unittest.TestCase):
    def series(self, data):
        return Capture(0,1,0,"",{"lodge":dict(times=[j*H for j in range(len(data))],
                                              values=dict(snowfall=data))})

    def test_nulls(self):
        self.assertEqual(null_counts([None,1,None,0,None]),[2,5,1,1,1,0])
        self.assertEqual(null_counts([None]*3),[0,3,0,0,0,3])

    def test_exact_support(self):
        sample = self.series([50,0,None,1])
        self.assertEqual(accumulation(sample,0,H),(0,None))
        self.assertIsNone(accumulation(sample,0,2*H))
        self.assertIsNone(accumulation(sample,2*H,4*H))
        self.assertIsNone(accumulation(sample,H//2,H))
        self.assertEqual(accumulation(self.series([99,4]+[.1]*10),0,11*H)[0],5)
        self.assertEqual(str(day((BASE+6*H)*U)),"2026-12-03")

    def test_timing_and_flips(self):
        x = accumulation(self.series([0,14,0,0,0]),0,4*H)
        y = accumulation(self.series([0,0,0,0,15]),0,4*H)
        result = evolution([[x,y]],[[y,y]])
        self.assertEqual(result["ifs"]["moved3"],1)
        self.assertEqual(result["ifs"]["up_down"][3],[1,0])
        self.assertEqual(result["spread"],[1,-1,1,0])

    def test_agreement(self):
        r = agreements([[(0,None),None],[(15,3),(14,2)],[None,None]])
        self.assertEqual((r["n"],r["both"],r["only"],r["split"][3]),(3,1,[1,0],1))
        self.assertEqual(r["all_available"][0][0],1)

    def test_board(self):
        row = dict(site="lodge",clock="confirmed",quantity="board_cm",qc="measured",
                   start=0,end=24*H,cm=0)
        self.assertEqual(board(row,"lodge",0,24*H),0)
        for patch in (dict(site="summit"),dict(qc="missing"),dict(qc="trace"),
                      dict(clock="unknown"),dict(start=1800),dict(quantity="depth_cm")):
            self.assertIsNone(board({**row,**patch},"lodge",0,24*H))

    def test_contingency(self):
        t = thresholds([(15,15),(0,15),(15,0),(0,0)])
        self.assertEqual([t[15][k] for k in ("pod","far","csi","frequency_bias")],[.5,.5,1/3,1])
        self.assertIsNone(t[40]["pod"])

    def test_dependent_cases(self):
        # Same storm and same 24-hour support repeated. Never turn these into event counts.
        self.assertFalse(independent_split([1]*100,[1]*10))
        self.assertFalse(independent_split(list(range(30)), list(range(10))))
        self.assertTrue(independent_split(list(range(30)), list(range(20,30))))
        p = [(16,5),(14,6)]
        self.assertEqual(agreements([p]*100)["split"][3],100)
        self.assertEqual(evolution([p]*100,[p]*100)["ifs"]["abs_cm"],0)
        self.assertEqual(report(dict(ifs=Timeline(),hrdps=Timeline()),THROUGH*U,True)["verification"],
                         "unscored")


if __name__ == "__main__":
    unittest.main()
