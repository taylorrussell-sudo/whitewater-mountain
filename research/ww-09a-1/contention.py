"""One synthetic socket writer under simulated duty cycle, concurrent online staging and local Restic."""
import json
import os
import signal
import subprocess
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from transition import BASE, RESTIC, Service, prepare, wait_id, w
from season import a, b, m, q, s, now, frame


def exercise(root):
    tree = root/BASE
    prepare(tree, BASE, "0.7.1")
    state = root/"state"
    state.mkdir(mode=0o700)
    seed = root/"seed"
    a.prepare(seed)
    t = int(time.time())
    with a.connect(seed, write=True) as db:
        for i in range(214):
            for k in a.POINT_SOURCES:
                stamp = t-(214-i)*10800
                a.record(db, seed, frame(k, stamp, i, True, False), clock=lambda: stamp*10**9)
    proof = m.prepare_monthly(seed, state, clock=lambda: (t-45*86400)*10**9)
    cat = state/s.LAYOUT/s.CATALOG
    # A startup seal is required even if the previous active was empty.
    repo = root/"repo"
    env = dict(HOME=str(root), RESTIC_PASSWORD="throwaway", GOMAXPROCS="2")
    cmd = [RESTIC, "--no-cache", "-r", repo]
    subprocess.run([*cmd, "init"], env=env, check=True, capture_output=True)
    messages = [(k, frame(k, t, i, True, True)) for i in range(10) for k in a.SOURCES]
    log = []
    service = Service(log)
    sender = w.Sender(state/"ingest.sock")
    done = threading.Event()
    cycles = []

    def duty():
        while not done.is_set():
            service.process.send_signal(signal.SIGSTOP)
            done.wait(.08)
            service.process.send_signal(signal.SIGCONT)
            cycles.append(True)
            done.wait(.02)

    def send(batch):
        return sum(sender._offer(a.SOURCES[k], lambda: data) for k, data in batch)

    service.start(tree, cat)
    worker = threading.Thread(target=duty)
    worker.start()
    start = now()
    try:
        assert len(s.load(cat)["sealed"]) == 2
        stage = state/".system-archive-scratch"
        stage.mkdir(mode=0o700)
        total = send(messages[:3])
        wait_id(cat, 428+total)
        manifest = b.snapshot(cat, stage, version=2, runtime_commit=BASE)
        files = [*stage.iterdir(), *(cat.parent/e["name"] for e in manifest["sealed"])]
        with subprocess.Popen([*cmd, "backup", "--json", *files], stdout=subprocess.PIPE, env=env) as job:
            for n in range(3, 30, 3):
                total += send(messages[n:n+3])
                time.sleep(.15)
            output = job.communicate(timeout=60)[0]
            assert job.returncode == 0
        wait_id(cat, 428+total)
        latest = json.loads(output.splitlines()[-1])["snapshot_id"]
        full = json.loads(subprocess.check_output([*cmd, "snapshots", "--json", latest], env=env))[0]["id"]
        dest = root/"restore"
        subprocess.run([*cmd, "restore", full+":"+str(state), "--verify", "--target", dest],
                       capture_output=True, env=env, check=True)
        restored = dest/stage.name
        for entry in manifest["sealed"]:
            (dest/s.LAYOUT/entry["name"]).rename(restored/entry["name"])
        b.verify(restored, expected=manifest, version=2, runtime_commit=BASE, layout="monthly")
        audit = m.audit(restored/s.CATALOG, prefix_id=428)
        assert audit["prefix_sha256"] == proof["audit"]["history_sha256"]
        assert audit["last_sighting_id"] == 431
    finally:
        done.set()
        worker.join()
        service.stop()
    # Crash before dequeue. Admission succeeds even though none of this burst commits.
    service.start(tree, cat)
    process = service.process
    process.send_signal(signal.SIGSTOP)
    os.waitpid(process.pid, os.WUNTRACED)
    lost = send(messages)
    process.kill()
    process.wait()
    service.process = None
    service.start(tree, cat)
    try:
        wait_id(cat, 428+total)
        assert send(messages[:3]) == 3
        wait_id(cat, 431+total)
    finally:
        service.stop()
        sender.socket.close()
    print(json.dumps(dict(writers=log, wall_after_ready_s=now()-start, cycles=len(cycles),
                          offered=30, committed=total, pre_kill_offered=30,
                          pre_kill_admitted_lost=lost, refused_total=sum(sender.drops.values()),
                          after_restart=3, original=q.interruptions()), indent=2))


if __name__ == "__main__":
    assert __debug__ and os.geteuid() != 0
    os.umask(0o077)
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
