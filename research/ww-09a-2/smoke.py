"""Non-root single-UID workstation test, never for operator use."""
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

from pack import build
from tempfile import TemporaryDirectory


def run(base):
    tree, = (p for p in base.iterdir() if len(p.name) == 40)
    for name in ('writer', 'backup'):
        (base/name).mkdir(mode=0o700)

    def command(action):
        return ['/usr/bin/python3', '-IB', str(base/'exercise.py'), action]

    def test(action):
        subprocess.run(command(action), check=True, timeout=900)

    test('probe')
    test('init')
    start = monotonic()
    writer = subprocess.Popen(['/usr/bin/python3', '-EsB', '-m', 'mountain_service.forecast_archive',
                               'writer', str(base/'writer/monthly/forecast-archive.catalog.json'),
                               '--schema', '2', '--runtime-commit', tree.name], cwd=tree)
    try:
        test('first')
        print(json.dumps(dict(start_to_first_s=monotonic()-start)), flush=True)
        with subprocess.Popen(command('load')) as traffic:
            test('backup')
            assert traffic.wait(timeout=60) == 0
    finally:
        start = monotonic()
        writer.terminate()
        assert writer.wait(timeout=10) == 0
        print(json.dumps(dict(stop_s=monotonic()-start)), flush=True)
    test('final')
    test('finish')


if __name__ == '__main__':
    assert __debug__ and os.getuid() != 0
    with TemporaryDirectory() as tmp:
        base = Path(tmp)/'bundle'
        build(base, sys.argv[1])
        run(base)
