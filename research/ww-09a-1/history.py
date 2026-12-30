"""Scale direct migration. Each candidate is thrown away before extending the legacy source."""
import json
import os
import resource
from pathlib import Path
from tempfile import TemporaryDirectory
from season import a, m, q, s, now, cpu, frame, size


def season(root, high):
    source = root/"legacy"
    a.prepare(source)
    previous = None
    count = 0
    for i, (t, k) in enumerate(q.schedule(6 if high else 0)):
        if k == q.PROFILE:
            continue
        message = frame(k, t, i, high, False)
        with a.connect(source, write=True) as db:
            a.record(db, source, message, clock=lambda: t*10**9 + 11000)
        count += 1
        per_day = 28 if high else 16
        if count not in [214*2] + [d*per_day for d in (30, 90, 120, 180)]:
            continue
        before = m.audit(source)
        floor = previous or before
        with TemporaryDirectory(dir=root) as temp:
            stage = Path(temp)
            start, proc = now(), cpu()
            copy = m.prepare_monthly(source, stage, prefix_id=floor["last_sighting_id"],
                                     clock=lambda: (t+1)*10**9)
            elapsed, cost = now()-start, cpu()-proc
            assert copy["audit"] == dict(before, schema_version=2, prefix_sha256=floor["history_sha256"])
            assert count == before["last_sighting_id"]
            cat = stage/s.LAYOUT/s.CATALOG
            m.parity(source, cat.parent/s.name(0), now()+120)
            assert m.audit(source) == before
            print(json.dumps(dict(stress=high, captures_per_model=count//2, source=source.stat().st_size,
                                  stage=size(stage), cpu_s=round(cost, 4), wall_s=round(elapsed, 4),
                                  peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                                  history=before["history_sha256"])), flush=True)
        previous = before


if __name__ == "__main__":
    assert __debug__
    os.umask(0o077)
    for case in (False, True):
        with TemporaryDirectory() as scratch:
            season(Path(scratch), case)
