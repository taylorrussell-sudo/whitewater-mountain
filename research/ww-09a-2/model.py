"""Check committed daily samples and print planning scenarios. No system inputs."""
import json
import math
from pathlib import Path

M = 2**20
D = (1998848 + 564472) / M
H = math.ceil(D) + 1
ROOT = Path(__file__).resolve().parent
DAYS = [30, 60, 90, 120, 121]


def rate_floor(mib, remaining_s):
    if remaining_s <= 0 or mib < 0:
        raise ValueError('no transfer window')
    return math.ceil(mib / remaining_s * 1000) / 1000


def scenario(r, daily):
    day = r['days']
    assert len(daily) == day
    assert r['repo'] == daily[-1]['repository'] and r['bundle'] == daily[-1]['input']
    assert r['growth'] == r['db_bytes']-r['initial'] and r['db_bytes'] < r['bundle']
    assert r['writes'] == (38 if r['stress'] else 20)*day
    assert r['max_stage'] == max(x['stage'] for x in daily)
    assert r['peak_db_wal'] < 511*M
    assert len(r['roll_s']) == sum(day > boundary for boundary in (31, 59, 90, 120))
    repos = [0]+[x['repository'] for x in daily]
    increments = [b-a for a, b in zip(repos, repos[1:])]
    assert min(increments) > 0
    # Reserve a complete changed stage and extra legacy allowance on each extra attempt.
    stage = math.ceil(r['max_stage']/M)+1
    archive = math.ceil(1.25*(r['repo']/M + H + 5*(stage+H)))
    upload = 1.25*(stage+H)
    download = 1.25*(math.ceil(r['growth']/M)+H)
    g = max(r['growth']/M, 275*day/365)
    local = math.ceil(256 + g + 2*(H+g) + stage)
    return dict(day=day, stress=r['stress'], growth=r['growth']/M, peak_active=r['peak_db_wal']/M,
                stage=r['max_stage']/M, restore=r['bundle']/M, repo=r['repo']/M,
                max_increment=max(increments)/M, archive_reserve=archive, free_after=local,
                cumulative_input=sum(x['input'] for x in daily)/M,
                upload=upload, download=download, up_floor=rate_floor(upload, 60),
                down_floor=rate_floor(download, 115), symmetric=rate_floor(upload+download, 175))


def rows():
    samples = [json.loads(line) for line in (ROOT/'winter.jsonl').read_text().splitlines()]
    assert len(samples) == 2*(121+len(DAYS))
    for stress in (False, True):
        data = [r for r in samples if r['stress'] is stress]
        days = [r for r in data if 'day' in r]
        checks = [r for r in data if 'days' in r]
        assert [r['day'] for r in days] == list(range(1, 122))
        assert [r['days'] for r in checks] == DAYS
        for r in checks:
            yield scenario(r, days[:r['days']])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    for sample in rows():
        print(json.dumps({k: round(v, 3) if isinstance(v, float) else v for k, v in sample.items()}))
