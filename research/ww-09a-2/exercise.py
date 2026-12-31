"""Synthetic lab entry points only. See native.md for the required external isolation."""
import fcntl
import json
import os
from pathlib import Path
import resource
import shutil
import stat
import sys
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace

BASE = Path(__file__).resolve().parent
PIN = 'e553207b3b7eb48605aac194374d732154bb76dc'
TREE = BASE/PIN
DATA, W, B = BASE/'data', BASE/'writer', BASE/'backup'
JAIL = BASE == Path('/wwlab')
OWNER = 59001 if JAIL else os.geteuid()
GROUP = 59001 if JAIL else os.getegid()
CLOCK = time.monotonic


def check(ok):
    if not ok:
        raise ValueError('fixture gate failed')


def probe():
    import upgrade
    actor = SimpleNamespace(pw_uid=OWNER, pw_gid=GROUP, pw_dir='/tmp')
    start = CLOCK()
    output = upgrade.run(['/usr/bin/python3', '-EsB', '-m', 'mountain_service', '--version'],
                         cwd=TREE, account=actor, timeout=15)
    check(output.strip() == b'0.7.1')
    return dict(version_s=CLOCK()-start)


def initialize():
    check(not any(W.iterdir()))
    start = CLOCK()
    if case == 'baseline':
        seed = W/'seed'
        shutil.copyfile(DATA/'seed', seed)
        work = W/'transition'
        work.mkdir()
        proof = migration.prepare_monthly(seed, work, prefix_id=434, clock=lambda: 1767225600*10**9)
        check(proof['audit']['history_sha256'] == reference['history_sha256'])
        (work/segments.LAYOUT).rename(CAT.parent)
        archive.sync_directory(W)
    else:
        CAT.parent.mkdir()
        for p in (DATA/segments.LAYOUT).iterdir():
            shutil.copyfile(p, CAT.parent/p.name)
    elapsed = CLOCK()-start
    original = migration.audit(CAT)
    check(original['history_sha256'] == reference['history_sha256'])
    check(original['archive_uuid'] == reference['archive_uuid'])
    check(segments.load(CAT)['active']['month'] < segments.month(time.time_ns()//1000))
    return dict(prepare_or_copy_s=elapsed, rows=original['last_sighting_id'])


def traffic(first, end):
    start = CLOCK()
    address = W/'ingest.sock'
    while True:
        if (W/'status.json').exists() and json.loads((W/'status.json').read_text())['status'] == 'ready':
            break
        check(CLOCK()-start < 60)
        time.sleep(.1)
    endpoint = address.lstat()
    check(stat.S_ISSOCK(endpoint.st_mode) and stat.S_IMODE(endpoint.st_mode) == 0o600)
    check(endpoint.st_uid == OWNER and endpoint.st_gid == GROUP)
    cat = segments.load(CAT)
    base_id = reference['last_sighting_id']
    check(cat['active']['after_id'] == base_id)
    check(cat['active']['month'] == segments.month(time.time_ns()//1000))
    path = CAT.parent/cat['active']['name']
    sender = writer.Sender(address)
    ready = CLOCK()
    peak = 0
    try:
        for i in range(first, end):
            key = list(archive.SOURCES)[i % 3]
            if not sender._offer(archive.SOURCES[key], lambda: (DATA/str(i)).read_bytes()):
                print(json.dumps(dict(refused_at=i+1, reasons=[reason for _, reason in sender.drops])),
                      flush=True)
                raise ValueError('refused synthetic offer')
            if i % 3 == 2:
                time.sleep(.35)
                peak = max(peak, archive.wal_size(path))
    finally:
        sender.socket.close()
    last = CLOCK()
    while True:
        with archive.connect(path) as db:
            count = db.execute('SELECT COUNT(*) FROM sighting').fetchone()[0]
            check(db.execute('PRAGMA page_size').fetchone()[0] == 4096)
        if count == end:
            break
        check(count < end and CLOCK()-last < 10)
        time.sleep(.05)
    check(not sender.drops)
    return dict(ready_wait_s=ready-start, committed=count, sampled_wal=peak,
                drain_after_pacing_s=CLOCK()-last)


def backup(final):
    # Only the synthetic namespace is writable. No shell, inherited config or remote.
    install.RUNTIME_ROOT = BASE
    tag = 'raspberry-pi-system'
    category = B/tag
    repo = B/'local'
    lock = B/'fixture.lock'
    command = [binary, '--no-cache', '-r', str(repo)]
    os.environ.update(HOME=str(B), RESTIC_PASSWORD='disposable-synthetic', GOMAXPROCS='2')
    os.chdir(B)
    if not final:
        check(not any(B.iterdir()))
        system.run_child([*command, 'init', '--repository-version', '2'], 60)
        category.mkdir()
        unit = B/'unit'
        unit.write_text(f'WorkingDirectory={TREE}\nExecStart=fixture {CAT} --schema 2 --runtime-commit {PIN}\n')
        job = B/'job'
        job.write_text('synthetic marker')
        install.record(category/install.BUNDLE, PIN, unit, B/'absent', job, True,
                       version=2, layout=segments.LAYOUT)
    status = B/'backup-status.json'
    prior = json.loads(status.read_text())['last_verified'] if final else None
    with lock.open('a') as guard:
        fd = guard.fileno()
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

        def run():
            return system.backup(CAT, B, lock, fd, command, ['--tag', tag, tag], tag=tag,
                                 configuration_root=category, runtime_directory=TREE,
                                 relative_system_root=True, timeout=300)

        start = CLOCK()
        check(run() == 0)
        elapsed = CLOCK()-start
        receipt = json.loads(status.read_text())['last_verified']
        check((receipt['archive_uid'], receipt['archive_gid']) == (OWNER, GROUP))
        check(not prior or prior['snapshot_id'] != receipt['snapshot_id'])
        result = dict(callout_s=elapsed, members=len(receipt['paths']))
        if final:
            start = CLOCK()
            # Keep the final detached rename on one mount even with separate systemd binds.
            check(not os.path.lexists(W/"ingest.sock"))
            with TemporaryDirectory(dir=W, prefix="detached-") as dest:
                restored = system.recover(command, receipt['snapshot_id'], list(map(Path, receipt['paths'])),
                                          Path(dest), 300, fd)
                bundle.verify(restored, owner=OWNER, group=GROUP, version=2, runtime_commit=PIN,
                              layout=segments.LAYOUT, expected=receipt['manifest'])
                check(not os.path.lexists(W/'restored'))
                restored.rename(W/'restored')
            result['targeted_verify_s'] = CLOCK()-start
            # Damage only the synthetic config. Base upload must not advance the receipt.
            (category/install.BUNDLE/install.RECORD).rename(B/'withheld')
            check(run() == system.ARCHIVE_FAILED)
            check(json.loads(status.read_text())['last_verified'] == receipt)
            result['failure_held'] = True
        check(not list(W.glob('.system-archive-*')) and not list(W.glob('detached-*')))
        check(not any(p.name.startswith(('verify-', 'configuration-')) for p in B.iterdir()))
        return result


def finish():
    status = json.loads((W/'status.json').read_text())
    check(status['status'] == 'stopped' and not status['writer_drops_since_start'])
    check(not os.path.lexists(W/'ingest.sock'))
    dbfile = CAT.parent/segments.load(CAT)['active']['name']
    check(archive.wal_size(dbfile) == 0)
    restored = W/'restored'
    recovered = restored/segments.CATALOG
    base_id = reference['last_sighting_id']
    start = CLOCK()
    audit = migration.audit(recovered, prefix_id=base_id)
    check(audit['prefix_sha256'] == reference['history_sha256'])
    check(audit['archive_uuid'] == reference['archive_uuid'])
    check(audit['last_sighting_id'] == base_id+30)
    # Take a standalone copy of the stopped WAL-mode source for independent comparison.
    with TemporaryDirectory(dir=W) as tmp:
        stage = Path(tmp)
        manifest = bundle.snapshot(CAT, stage, version=2, runtime_commit=PIN)
        for seal in manifest['sealed']:
            shutil.copyfile(CAT.parent/seal['name'], stage/seal['name'])
        check(migration.audit(stage/segments.CATALOG, prefix_id=base_id) == audit)
    comparison = CLOCK()-start
    start = CLOCK()
    info = segments.load(recovered)
    active = restored/info['active']['name']
    with archive.connect(active, write=True) as db:
        archive.configure_writer(db, version=2)
        archive.record(db, active, (DATA/'0').read_bytes(), version=2,
                       after_id=info['active']['after_id'])
        checkpoint = db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()
        check(checkpoint == (0, 0, 0))
        check(db.execute('PRAGMA journal_mode=DELETE').fetchone()[0] == 'delete')
    reopen = CLOCK()-start
    advanced = migration.audit(recovered, prefix_id=base_id+30)
    check(advanced['prefix_sha256'] == audit['history_sha256'])
    check(advanced['last_sighting_id'] == base_id+31)
    return dict(full_compare_s=comparison, reopen_s=reopen, continuation=base_id+31)


if __name__ == '__main__':
    os.umask(0o077)
    check(__debug__ and sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 2)
    action = sys.argv[1]
    check(os.geteuid() != 0 or JAIL)
    if JAIL:
        check((BASE/'synthetic-only').stat().st_uid == BASE.stat().st_uid == 0)
        check(not Path('/opt/whitewater-mountain').exists() and not Path('/run/systemd/private').exists())
        check(os.geteuid() == (0 if action in ('probe', 'backup', 'final') else OWNER))
    binary = '/usr/bin/restic' if JAIL else shutil.which('restic')
    os.environ.clear()
    os.environ.update(LANG='C.UTF-8', PATH='/usr/bin:/bin')
    case = (BASE/'synthetic-only').read_text()
    check(case in ('baseline', 'month', 'season'))
    sys.path[:0] = [str(TREE), str(BASE)]
    start = CLOCK()
    if action == 'probe':
        values = probe()
    else:
        from mountain_service import archive, archive_backup as bundle, archive_install as install
        from mountain_service import archive_migration as migration, archive_segments as segments
        from mountain_service import archive_system as system, archive_writer as writer
        archive.private(W, directory=True, owner=OWNER, group=GROUP)
        CAT = W/segments.LAYOUT/segments.CATALOG
        reference = json.loads((DATA/'reference').read_text())
        values = {'init': initialize, 'first': lambda: traffic(0, 3), 'load': lambda: traffic(3, 30),
                  'backup': lambda: backup(False), 'final': lambda: backup(True), 'finish': finish}[action]()
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    values.update(action=action, case=case, wall_s=CLOCK()-start, cpu_s=time.process_time(),
                  peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  child_peak_kib=child.ru_maxrss, child_cpu_s=child.ru_utime+child.ru_stime)
    print(json.dumps({k: round(v, 4) if isinstance(v, float) else v for k, v in values.items()}))
