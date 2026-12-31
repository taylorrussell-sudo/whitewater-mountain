"""Bounded JSON filter. No commands, repository API, environment, logging or output paths."""
from datetime import datetime, timezone, timedelta
import json
import re
import sys

SYSTEM = 'raspberry-pi-system'
FULL = re.compile('[0-9a-f]{64}')


def require(ok):
    if not ok:
        raise ValueError('incomplete metadata')


def read(stream):
    raw = stream.read(16*1024*1024+1)
    require(len(raw) <= 16*1024*1024)
    return json.loads(raw)


def integer(n):
    require(type(n) is int and 0 <= n < 2**63)
    return n


def instant(stamp):
    dt = datetime.fromisoformat(stamp)
    require(dt.tzinfo is not None)
    return dt


def history(items, required=None, now=None):
    now = now or datetime.now(timezone.utc)
    require(isinstance(items, list) and items)
    ids = set()
    groups = {}
    for row in items:
        identity = row['id']
        require(FULL.fullmatch(identity) and identity not in ids)
        ids.add(identity)
        tags = row.get('tags') or []
        paths = row['paths']
        require(isinstance(tags, list) and isinstance(paths, list) and paths)
        require(all(isinstance(x, str) and x for x in [row['hostname'], *tags, *paths]))
        require(instant(row['time']) <= now)
        groups.setdefault(tuple(sorted(tags)), []).append(row)
    protected = None
    if required is not None:
        require(isinstance(required, list) and required and all(FULL.fullmatch(x) for x in required))
        require(len(required) == len(set(required)))
        protected = set(required) <= ids

    def summary(batch):
        result = dict(count=len(batch), host_paths=len({(r['hostname'], tuple(sorted(r['paths'])))
                                                       for r in batch}))
        for days in (7, 30):
            recent = [r.get('summary') or {} for r in batch
                      if now-timedelta(days=days) <= instant(r['time'])]
            known = [integer(s['data_added_packed']) for s in recent if 'data_added_packed' in s]
            durations = [(instant(s['backup_end'])-instant(s['backup_start'])).total_seconds()
                         for s in recent if 'backup_start' in s and 'backup_end' in s]
            require(all(d >= 0 for d in durations))
            result[str(days)] = dict(count=len(recent), packed_samples=len(known),
                                     packed_bytes=sum(known) if known else None,
                                     timed=len(durations), max_backup_s=round(max(durations), 2)
                                     if durations else None)
        return result

    # No tag text, names, inventory, timestamps, host keys, identifiers or paths escape.
    return dict(protected_present=protected, all=summary(items),
                hosts=len({r['hostname'] for r in items}),
                host_tags=len({(r['hostname'], tuple(sorted(r.get('tags') or []))) for r in items}),
                streams=[dict(system=SYSTEM in tags, **summary(groups[tags])) for tags in sorted(groups)])


def reduce_input(mode, data):
    if mode == 'quota':
        require(isinstance(data, dict))
        return {k: integer(data[k]) if k in data else None for k in ('total', 'used', 'free', 'trashed')}
    if mode == 'size':
        return dict(objects=integer(data['count']), bytes=integer(data['bytes']))
    if mode == 'history':
        return history(data)
    if mode == 'protected':
        with open(3, 'rb') as private:
            required = read(private)
            require(isinstance(required, list))
            return history(data, required)
    raise ValueError('unknown mode')


if __name__ == '__main__':
    try:
        require(len(sys.argv) == 2)
        print(json.dumps(reduce_input(sys.argv[1], read(sys.stdin.buffer))))
    except Exception:
        print('{"incomplete":true}')
        raise SystemExit(1)
