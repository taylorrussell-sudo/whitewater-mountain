"""Offline cost experiment. Run one process per layout and volume. No input files."""
import json
import os
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

from mountain_service import archive as a, archive_backup as b, archive_segments as s
from mountain_service import archive_migration as m

BASE = "e553207b3b7eb48605aac194374d732154bb76dc"
RESEARCH = "e801e873d617c9d3ebf93087c5e2f745b62ca421"
REPO = Path(__file__).resolve().parents[2]
q = ModuleType("ww09")
q.__file__ = str(REPO / "research/ww-09a-archive/qualify.py")
source = subprocess.check_output(["git", "--no-replace-objects", "show",
                                  RESEARCH + ":research/ww-09a-archive/qualify.py"], cwd=REPO)
exec(compile(source, q.__file__, "exec"), vars(q))
q.DAYS = 180
US = 10**6
now = time.perf_counter


def frame(k, t, seed, high, expanded):
    if k == q.PROFILE:
        return q.packet(k, t*US, payload=q.fixtures.response(k, t, seed, stress=high))
    return q.point_packet(k, t, q.point_rows(k, t, seed, high), 7 if expanded else 3)[-1]


def size(root):
    return sum(f.stat().st_size for f in root.rglob("*") if f.is_file())


def cpu(children=False):
    r = resource.getrusage(resource.RUSAGE_CHILDREN if children else resource.RUSAGE_SELF)
    return r.ru_utime + r.ru_stime


def run(root, layout, high):
    monthly = layout == "monthly"
    version = 1 if layout == "v1" else 2
    opts = {} if version == 1 else dict(version=2, runtime_commit=BASE)
    mode = dict(opts, layout="monthly") if monthly else opts
    repository = root / "repository"
    started = now()
    metrics = dict(layout=layout, stress=high, writer_cpu_s=0, peak_db_wal=0,
                   wal=0, roll_s=[], writes=0, max_stage=0, max_stage_s=0, max_upload_s=0)
    binary = shutil.which("restic")
    env = dict(RESTIC_PASSWORD="temporary-fixture", GOMAXPROCS="2", HOME=str(root))

    def restic(*args, cwd=root):
        return subprocess.check_output([binary, "--no-cache", "-r", repository, *args],
                                       env=env, cwd=cwd, timeout=300)

    restic("init", "--repository-version", "2")
    seed = root / "seed"
    a.prepare(seed)
    with a.connect(seed, write=True) as db:
        for i in range(214):
            t = q.START - (214-i)*10800 + 10
            for key in a.POINT_SOURCES:
                a.record(db, seed, frame(key, t, -i-1, False, False), clock=lambda: t*10**9+100000)
    working = root / "work"
    working.mkdir(mode=0o700)
    cat = None
    if monthly:
        m.prepare_monthly(seed, working, clock=lambda: q.START*10**9)
        path = working/s.LAYOUT/s.CATALOG
        cat = s.load(path)
    elif version == 2:
        # Comparison only. Independent disposable fixture, never fed to monthly.
        m.prepare(seed, working)
        path = working/"expanded.sqlite"
    else:
        path = seed
    prior = m.audit(path)
    initial = sum(f.stat().st_size for f in s.inventory(path, cat)) if monthly else path.stat().st_size
    metrics["initial"] = initial
    previous = prior["sources"].copy()
    ids = set()
    for day in range(1, 181):
        when = q.START + (day-1)*86400
        if monthly and s.month(when*US) != cat["active"]["month"]:
            start = now()
            cat = s.rollover(path, cat, when*US)
            metrics["roll_s"].append(round(now()-start, 4))
            s.summary(previous, cat["sealed"][-1]["sources"])
        file = path.parent/cat["active"]["name"] if monthly else path
        with a.connect(file, write=True) as db:
            a.configure_writer(db, version=version)
            for seed_id, (t, key) in enumerate(q.schedule(6 if high else 0)):
                if t < when:
                    continue
                if t >= when + 86400:
                    break
                if version == 1 and key == q.PROFILE:
                    continue
                message = frame(key, t, seed_id, high, version == 2)
                start = cpu()
                a.record(db, file, message, version=version, clock=lambda: t*10**9+100000,
                         after_id=cat["active"]["after_id"] if monthly else 0,
                         previous_retrieved=previous if monthly else None)
                metrics["writer_cpu_s"] += cpu()-start
                metrics["writes"] += 1
                metrics["peak_db_wal"] = max(metrics["peak_db_wal"], a.size(file))
                metrics["wal"] = max(metrics["wal"], a.wal_size(file))
        with TemporaryDirectory(dir=root, prefix=".system-archive-") as temp, TemporaryDirectory(dir=root) as base:
            stage = Path(temp)
            category = "raspberry-pi-system"
            (Path(base)/category).mkdir()
            (Path(base)/category/"marker").write_text("synthetic")
            start = now()
            manifest = b.snapshot(path, stage, **opts)
            b.verify(stage, expected=manifest, sealed_root=path.parent if monthly else None, **mode)
            stage_s = now()-start
            stage_size = size(stage)
            metrics["max_stage"] = max(metrics["max_stage"], stage_size)
            metrics["max_stage_s"] = max(metrics["max_stage_s"], stage_s)
            files = sorted(stage.iterdir()) + [path.parent/e["name"] for e in manifest.get("sealed", [])]
            start = now()
            result = restic("backup", "--json", "--host", "fixture", "--tag", category, category,
                            *files, cwd=base)
            upload_s = now()-start
            metrics["max_upload_s"] = max(metrics["max_upload_s"], upload_s)
            identity = json.loads(result.splitlines()[-1])["snapshot_id"]
            assert identity not in ids
            ids.add(identity)
            if day not in (30, 90, 120, 180):
                continue
            full = json.loads(restic("snapshots", "--json", identity))
            assert len(full) == 1 and full[0]["id"].startswith(identity)
            with TemporaryDirectory(dir=root) as dest:
                start = now()
                restic("restore", full[0]["id"]+":"+str(root), "--target", dest, "--verify",
                       *["--include=/"+str(f.relative_to(root)) for f in files])
                restore_s = now()-start
                recovered = Path(dest)/stage.name
                for f in files:
                    if f.parent != stage:
                        (Path(dest)/f.relative_to(root)).rename(recovered/f.name)
                start = now()
                b.verify(recovered, expected=manifest, **mode)
                check_s = now()-start
                start = now()
                audit = m.audit(recovered/(s.CATALOG if monthly else b.DATABASE),
                                prefix_id=prior["last_sighting_id"])
                audit_s = now()-start
                assert audit["prefix_sha256"] == prior["history_sha256"]
                assert audit["archive_uuid"] == prior["archive_uuid"]
                assert audit["last_sighting_id"] == metrics["writes"] + 428
                assert audit["sources"] == manifest["source_watermarks"]
                prior = audit
                db_bytes = sum(f.stat().st_size for f in files if f.suffix == ".sqlite")
                row = dict(metrics, days=day, db_bytes=db_bytes, growth=db_bytes-initial,
                           bundle=size(recovered), stage=stage_size, repo=size(repository),
                           stage_s=stage_s, upload_s=upload_s, restore_s=restore_s, verify_s=check_s,
                           audit_s=audit_s, history=audit["history_sha256"], wall_s=now()-started,
                           cpu_s=cpu(), child_cpu_s=cpu(True),
                           peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                           child_peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
                print(json.dumps({k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()}),
                      flush=True)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1] in ("v1", "single", "monthly") and sys.argv[2] in ("normal", "stress")
    os.umask(0o077)
    with TemporaryDirectory() as private:
        run(Path(private), sys.argv[1], sys.argv[2] == "stress")
