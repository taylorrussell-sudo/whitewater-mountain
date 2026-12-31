"""Offline builder, unprivileged only. No archive, network or production inputs."""
from itertools import groupby
import json
import os
from pathlib import Path
import shutil
import sys

import archive_adapter
import upgrade
from winter import ROOT, harness

# Synthetic epochs precede the rehearsal so the real writer must roll forward.
START = 1767225600  # 2026-01-01 UTC
CASES = {'probe': None, 'baseline': 0, 'month': 31, 'season': 120}
PIN = 'e553207b3b7eb48605aac194374d732154bb76dc'
TREE_DIGEST = 'ad07293fb92315d1641c6f6d6283aa8564da1c0f798ffd15d68a71ddf452727a'
UPGRADE = 'ccc2478ab948257b04c46f5eee4fc650b670f1029ee6305cf98d8beccc2a33af'


def build(out, case):
    if not __debug__ or os.geteuid() == 0 or case not in CASES:
        raise ValueError('offline unprivileged build only')
    os.umask(0o077)
    out.mkdir(mode=0o700)
    upgrade.GitRelease(ROOT).stage(PIN, '0.7.1', out/PIN)
    assert archive_adapter.tree_digest(upgrade.file_tree(out/PIN)) == TREE_DIGEST
    shutil.copyfile(ROOT/'deploy/pi/upgrade.py', out/'upgrade.py')
    shutil.copyfile(Path(__file__).with_name('exercise.py'), out/'exercise.py')
    assert upgrade.digest(out/'upgrade.py') == UPGRADE
    if case == 'probe':
        # Baseline marker only. With no data tree the remaining actions fail closed.
        (out/'synthetic-only').write_text('baseline')
        for name in ('exercise.py', 'upgrade.py', 'synthetic-only'):
            (out/name).chmod(0o644)
        return
    h = harness()
    assert h.BASE == PIN
    h.q.START = START
    a, m, s = h.a, h.m, h.s
    fixture = out/'data'
    fixture.mkdir()
    seed = fixture/'seed'
    a.prepare(seed)
    with a.connect(seed, write=True) as db:
        for i in range(217):
            t = START-(217-i)*10800+10
            for key in a.POINT_SOURCES:
                a.record(db, seed, h.frame(key, t, -i-1, False, False),
                         clock=lambda: t*10**9+100000)
    prior = m.audit(seed)
    assert prior['last_sighting_id'] == 434
    days = CASES[case]
    if days:
        # Prebuild the expensive seasonal corpus off the Pi. Keep only the DB set.
        work = out/'generation'
        work.mkdir()
        m.prepare_monthly(seed, work, clock=lambda: START*10**9)
        cat = work/s.LAYOUT/s.CATALOG
        info = s.load(cat)
        previous = prior['sources'].copy()
        h.q.DAYS = days
        events = enumerate(h.q.schedule(6))
        for month, batch in groupby(events, lambda item: s.month(item[1][0]*h.US)):
            if info['active']['month'] != month:
                info = s.rollover(cat, info, (t+10800)*h.US)
                assert info['active']['month'] == month
                s.summary(previous, info['sealed'][-1]['sources'])
            active = cat.parent/info['active']['name']
            with a.connect(active, write=True) as db:
                a.configure_writer(db, version=2)
                for n, (t, key) in batch:
                    a.record(db, active, h.frame(key, t, n, True, True), version=2,
                             clock=lambda: t*10**9+100000, after_id=info['active']['after_id'],
                             previous_retrieved=previous)
                db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
                assert db.execute('PRAGMA journal_mode=DELETE').fetchone()[0] == 'delete'
        full = m.audit(cat, prefix_id=434)
        assert full['last_sighting_id'] == 434+38*days
        assert full['prefix_sha256'] == prior['history_sha256']
        prior = full
        cat.parent.rename(fixture/s.LAYOUT)
        shutil.rmtree(work)
    for n in range(30):
        key = list(a.SOURCES)[n % 3]
        t = START+days*86400+n*60
        (fixture/str(n)).write_bytes(h.frame(key, t, 5000+n, True, True))
    (fixture/'reference').write_text(json.dumps(prior))
    (out/'synthetic-only').write_text(case)
    for p in out.rglob('*'):
        if not p.is_file() and not p.is_dir() or p.is_symlink():
            raise ValueError('unexpected package member')
        p.chmod(0o755 if p.is_dir() else 0o644)
    print(case, prior['last_sighting_id'], seed.stat().st_size, h.size(out), file=sys.stderr)


if __name__ == '__main__':
    build(Path(sys.argv[2]).resolve(), sys.argv[1])
