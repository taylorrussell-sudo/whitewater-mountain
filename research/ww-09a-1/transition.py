"""One disposable end-to-end chain. Run from the repo root with PYTHONPATH=.:deploy/pi."""
import json
import os
import pwd
import resource
import shutil
import subprocess
import time
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from deploy.pi.tests import test_archive_adapter as lab
import archive_migrate as tool
from season import BASE, REPO, a, b, cpu, frame, m, now, q, s, size
from mountain_service import archive_writer as w

CURRENT = "55bc4b5ce914e42fd554a6e4f5c9a230eef8bb65"
ROLLBACK = "9d991908c9292e72c94ab619a7cc8f55209aff40"
V1 = tool.V1_PIN
upgrade = lab.upgrade
MODULE = "mountain_service.forecast_archive"
RESTIC = shutil.which("restic")
PYTHON = "/usr/bin/python3"

# Drive the real collector from each Git tree. No external fetch is possible.
COLLECT = """
import json, sys, os, time
from pathlib import Path
from mountain_service import archive, archive_writer, archive_format, collect, store
root, stage, pin, identifier = sys.argv[1:]
stage = int(stage)
root = Path(root)
sender = archive_writer.Sender(root/'ingest.sock', expanded_profile=stage>=2, expanded_points=stage>=3,
                               pin=pin, identifier=identifier)
payloads = json.load(sys.stdin)
cache = root/'synthetic-cache'
store.prepare(cache)
called = []
def fetch(url):
    called.append(url)
    return payloads[url]
collect.Collector(cache, list(archive.SOURCES.values()), fetch=fetch, archive_sender=sender).cycle()
assert sorted(called) == sorted(payloads) and not sender.drops, (len(called),sender.drops)
"""


def prepare(root, pin, version, relocate=None):
    upgrade.GitRelease(REPO).stage(pin, version, root)
    if relocate:
        module = root/"mountain_service/archive_install.py"
        module.write_text(module.read_text().replace("/opt/whitewater-mountain/archive-releases",
                                                     str(relocate)))


def produce(tree, directory, stage, uuid):
    stamp = time.time_ns()//1000
    payloads = {}
    for k, model in a.SOURCES.items():
        url = (q.fmt.request_for(k, None) if stage == 3 or k == q.PROFILE else model.url(None))
        payload = q.accepted_payload(k, stamp)
        if k != q.PROFILE and stage < 3:
            payload = [q.fmt.project(site, q.sources.FORECAST_FIELDS) for site in payload]
        payloads[url] = payload
    with TemporaryDirectory(dir=directory) as work:
        # Cache is disposable for every simulated due set.
        code = COLLECT.replace("root/'synthetic-cache'", "Path(sys.argv[5])/'cache'").replace(
            "sys.argv[1:]", "sys.argv[1:5]")
        subprocess.run([PYTHON, "-EsB", "-c", code, directory, str(stage), BASE, uuid, work],
                       cwd=tree, check=True, input=json.dumps(payloads).encode(), timeout=30)


def limited():
    resource.setrlimit(resource.RLIMIT_FSIZE, (512 << 20,)*2)
    resource.setrlimit(resource.RLIMIT_AS, (64 << 20,)*2)


class Service:
    process = None

    def __init__(self, evidence):
        self.evidence = evidence

    def start(self, pin, path):
        assert not self.process
        monthly = path.name == s.CATALOG
        directory = path.parent.parent if monthly else path.parent
        self.status = directory/"status.json"
        self.status.unlink(missing_ok=True)
        start = now()
        args = tool.flags(pin.name) if monthly else ()
        self.process = subprocess.Popen([PYTHON, "-EsB", "-m", MODULE, "writer", path, *args],
                                        cwd=pin, preexec_fn=limited)
        while now()-start < 12:
            assert self.process.poll() is None
            if self.status.exists() and json.loads(self.status.read_text())["status"] == "ready":
                self.startup = now()-start
                return
            time.sleep(.025)
        raise TimeoutError("writer readiness")

    def stop(self, *unused):
        if self.process and self.process.returncode is None:
            start = now()
            self.process.terminate()
            _, status, usage = os.wait4(self.process.pid, 0)
            self.process.returncode = os.waitstatus_to_exitcode(status)
            self.process = None
            report = json.loads(self.status.read_text())
            assert status == 0 and report["status"] == "stopped" and not report["writer_drops_since_start"]
            self.evidence.append(dict(start_s=self.startup, stop_s=now()-start, rss_kib=usage.ru_maxrss,
                                      cpu_s=usage.ru_utime+usage.ru_stime))
            assert now()-start < 10


def wait_id(path, target):
    start = now()
    while now()-start < 10:
        if path.name == s.CATALOG:
            with s.Reader(path) as reader:
                count = reader.identity()["last_sighting_id"]
        else:
            with a.connect(path) as db:
                count = db.execute("SELECT max(id) FROM sighting").fetchone()[0]
        if count == target:
            return
        time.sleep(.02)
    raise AssertionError((count, target))


def trial(f, log, service):
    p = f.paths
    account = pwd.getpwuid(os.geteuid())
    release = (p.app/"current").resolve()
    release.rmdir()
    prepare(release, CURRENT, "0.7.1")
    previous = f.root/"previous"
    prepare(previous, ROLLBACK, "0.7.0")
    for tree in (release, previous):
        tool.staged_runtime(tool.compatible(tree, 2))
    f.git.account = account
    f.git.stage = lambda pin, version, dest: prepare(dest, pin, version, p.pin_parent)
    f.plan["commit"] = V1
    old = p.pin_parent/V1
    pin = p.pin_parent/BASE
    path = p.state/s.LAYOUT/s.CATALOG
    # Relocate the state path in the unit template. Simulate only systemd and dashboard status.
    template = f.root/"unit"
    template.write_text(f.utility.template.read_text().replace(
        "/var/lib/whitewater-forecast-archive/archive.sqlite", str(p.database)))
    f.utility.template = template
    f.utility.prepare(f.plan, install=True)
    f.host.boot = True
    f.host.enabled = lambda unit: True
    f.host.stop = service.stop
    f.host.start = lambda unit: service.start(pin, path)
    f.host.status = lambda tree, file, wait: json.loads(service.status.read_text())
    f.utility.health = lambda: None
    p.dropin.parent.mkdir()
    upgrade.write_private(p.dropin, ("[Service]\nEnvironment=MOUNTAIN_FORECAST_ARCHIVE_SOCKET="
                                    f"{p.state/'ingest.sock'}\n").encode(), mode=0o644)
    f.utility.save(f.utility.journal(), "active-verified")
    f.host.show_value = lambda unit, key: (f"path={p.script} ; argv[]={p.script} ;"
                                          if key == "ExecStart" else "enabled")
    env = f.backup_tools(f'exec {RESTIC} --no-cache "$@"\n')
    env["FIXTURE_BOOT"] = "enabled"
    locator = f.root/"locator"
    locator.write_text(env["FIXTURE_REPO"]+"\n")
    locator.chmod(0o600)
    subprocess.run([RESTIC, "--no-cache", "-r", env["FIXTURE_REPO"], "--password-file",
                    env["FIXTURE_PASSWORD"], "init"], check=True, capture_output=True)
    repo = upgrade.ResticBackup(None, None, None, None, locator, Path(env["FIXTURE_PASSWORD"]),
                                system_tag=lab.adapter.TAG, operator_uid=os.geteuid())
    utility = tool.Migration(f.utility, repo, account)
    repository = repo.repository_id()
    ids = set()

    def backup():
        start = now()
        run = f.run_backup(env)
        assert run.returncode == 0, (run.returncode, run.stderr[-500:])
        receipt = f.utility.receipt()["last_verified"]
        snap = receipt["snapshot_id"]
        assert len(snap) == 64 and snap not in ids and repo.repository_id() == repository
        ids.add(snap)
        log["jobs"].append(dict(job_s=now()-start, repository_bytes=size(f.root/"restic"),
                                artifacts=len(receipt["paths"])))
        return snap

    # Commit 212 per stream in the historical pin, then two more pairs over real sockets.
    seed = """
from mountain_service import archive
import sys,json
from pathlib import Path
p = Path(sys.argv[1])
archive.prepare(p)
with archive.connect(p, write=True) as db:
    archive.configure_writer(db)
    for line in sys.stdin:
        t, raw = json.loads(line)
        archive.record(db, p, bytes.fromhex(raw), clock=lambda:t*10**9+100000)
"""
    frames = []
    for i in range(212):
        t = q.START + i*10800
        for k in a.POINT_SOURCES:
            frames.append(json.dumps([t, frame(k, t, i, False, False).hex()]))
    subprocess.run([PYTHON, "-EsB", "-c", seed, p.database], cwd=old, check=True,
                   input="\n".join(frames).encode())
    service.start(old, p.database)
    for tree in (previous, release):
        produce(tree, p.state, 1, "")
    wait_id(p.database, 428)
    snapshot = backup()
    upgrade.write_json(p.app/".last-finalized.json", dict(
        release=dict(version="0.7.1", commit=CURRENT, target=str(release)),
        restic=dict(snapshot_id=snapshot, repository_id=repository)))
    start = now()
    utility.preflight(BASE, "0.7.1", snapshot, 1, prepare=True, monthly=True)
    log["prepare_s"] = now()-start
    checkpoint = utility.journal()["checkpoints"]["v1"]
    assert checkpoint["repository_id"] == repository and checkpoint["audit"]["last_sighting_id"] == 428
    produce(release, p.state, 1, "")
    wait_id(p.database, 430)
    start = now()
    utility.cutover()
    log["cutover_s"] = now()-start
    final = utility.journal()["copy"]["audit"]
    assert final["last_sighting_id"] == 430 and m.audit(p.database)["history_sha256"] == final["history_sha256"]
    log["migration_stage_bytes"] = size(Path(utility.journal()["stage"])) + size(path.parent)
    uuid = final["archive_uuid"]
    floor = final
    original = tool.runtime
    for stage, count in enumerate((430, 432, 435, 438)):
        if stage:
            utility.intake(stage)
            produce(release, p.state, stage, uuid)
            wait_id(path, count)
        snapshot = backup()
        with TemporaryDirectory() as tmp:
            restored = Path(tmp)/s.LAYOUT

            def observe(candidate, module, *args, **kwargs):
                result = original(candidate, module, *args, **kwargs)
                if module == MODULE and args[0] == "verify":
                    shutil.copytree(args[1], restored)
                return result

            start = now()
            with patch.object(tool, "runtime", observe):
                assert utility.verify(snapshot) == snapshot
            proof = utility.journal()["checkpoints"][f"stage-{stage}"]
            audit = proof["audit"]
            assert audit["last_sighting_id"] == count and proof["repository_id"] == repository
            assert audit["prefix_sha256"] == floor["history_sha256"] and audit["archive_uuid"] == uuid
            assert audit["sources"] == proof["manifest"]["source_watermarks"]
            assert audit["contracts"] == ({"1": count} if stage < 2 else {"1": 434, "2": count-434})
            log["jobs"][-1].update(verify_s=now()-start, contracts=audit["contracts"], stage=stage)
            floor = audit
            (restored/b.MANIFEST).unlink()
            scratch = Service(log["reopened"])
            try:
                scratch.start(pin, restored/s.CATALOG)
                produce(previous if stage < 3 else release, Path(tmp), max(1, stage), uuid)
                wait_id(restored/s.CATALOG, count+(2 if stage < 2 else 3))
            finally:
                scratch.stop()
            with TemporaryDirectory() as copy:
                b.snapshot(restored/s.CATALOG, Path(copy), version=2, runtime_commit=BASE)
                for entry in s.load(restored/s.CATALOG)["sealed"]:
                    shutil.copy2(restored/entry["name"], Path(copy)/entry["name"])
                assert m.audit(Path(copy)/s.CATALOG, prefix_id=count)["prefix_sha256"] == audit["history_sha256"]
    utility.intake(1)
    produce(previous, p.state, 1, uuid)
    wait_id(path, 440)
    utility.rollback()
    assert utility.journal()["phase"] == "paused-v2"
    wait_id(path, 440)
    log["post_rollback_id"] = 440


if __name__ == "__main__":
    assert __debug__ and RESTIC and os.geteuid() != 0
    os.umask(0o077)
    log = dict(jobs=[], writer=[], reopened=[])
    f = lab.AdapterTest()
    service = Service(log["writer"])
    start = now()
    f.setUp()
    try:
        with (patch.object(upgrade, "RESTIC_EXECUTABLE", RESTIC), patch.object(tool, "verify_writer"),
              patch.object(tool, "verify_collector"), redirect_stdout(os.sys.stderr)):
            trial(f, log, service)
    finally:
        service.stop()
        f.doCleanups()
    log.update(wall_s=now()-start, cpu_s=cpu(), child_cpu_s=cpu(True))
    print(json.dumps(log, indent=2))
