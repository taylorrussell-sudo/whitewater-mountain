"""Replay reviewed WW-09A.1 cost harness with a January start. Synthetic only."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
import os

ROOT = Path(__file__).resolve().parents[2]
PRIOR = 'a994b9a058afddeb4401214f043b033bf69889de'
PATH = 'research/ww-09a-1/season.py'


def harness():
    # Keep the historical benchmark in one place. Change only its seed size,
    # horizon, observation days and daily cost reporting. Preserve restore checks.
    original = subprocess.check_output(
        ['git', '--no-replace-objects', 'show', PRIOR + ':' + PATH], cwd=ROOT).decode()
    for old, new, count in [
        ('214', '217', 2), ('428', '434', 1),
        ('range(1, 181)', 'range(1, 122)', 1),
        ('if day not in (30, 90, 120, 180):',
         '''print(json.dumps(dict(day=day, stress=high, repository=size(repository),
                                  upload_s=round(upload_s, 4), stage=stage_size,
                                  input=sum(f.stat().st_size for f in files))), flush=True)
            if day not in (30, 60, 90, 120, 121):''', 1)]:
        if original.count(old) != count:
            raise ValueError('unexpected benchmark')
        original = original.replace(old, new)
    bench = ModuleType('winter_bench')
    bench.__file__ = str(ROOT / PATH)
    exec(compile(original, bench.__file__, 'exec'), vars(bench))
    bench.q.START = 1798761600  # Jan 1 2027 00 UTC
    return bench


if __name__ == '__main__':
    if not __debug__ or sys.argv[1:] not in (['normal'], ['stress']) or os.getuid() == 0:
        raise SystemExit('use unprivileged Python with normal or stress')
    os.umask(0o077)
    with TemporaryDirectory() as private:
        harness().run(Path(private), 'monthly', sys.argv[1] == 'stress')
