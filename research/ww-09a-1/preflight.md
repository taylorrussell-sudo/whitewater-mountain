# Operator evidence request • 2026-12-30 • pending authorization

Use on the authorized private console only after review. **Part A only** is the next decision. Do not send files or console output. Return only the form below with numeric aggregates, match flags and unknowns. Keep the underlying proofs, timestamps, full IDs and paths privately. Public Git release IDs are the only identifiers in this package. No Pi command in this document has been executed for this task.

## A. Existing metadata only

Use an already authorized local viewer or operator context. No installation, lock acquisition/test, service start, live SQLite open, network call, secret read, raw journal/environment/configuration output or scratch creation. If unavailable record unknown. Do not run the migration utility, even its status command takes a lock. Avoid health/refresh endpoints. Do not open a WAL database with immutable mode to get a count.

1. Compare the active release target, release record, finalization release and protected matched recovery evidence privately against [pins](pins.json). Check pending upgrade and migration journal presence and phase, no monthly directory or unexplained work in progress, active v1 adapter state, service boot policy, and independently retained rollback application. Inspect the original adapter's archived provenance if available. Its journal alone cannot prove which installer code ran. Compare the current unit, wrapper, original and patched script, opt-in and immutable tree hashes against the protected installation record. Compare staged runtime digests using the existing file_tree and tree_digest algorithm on a trusted manifest. Compare protected tool bytes with the recorded public artifacts. Keep actual fingerprints local. Check the updater separately from its wrapper.
2. Use existing writer status and file metadata. Compare two fresh reports across a normal due cycle if continuity evidence is stale. The optional fragment below computes numeric values locally using the published default paths. Review the paths and their trusted ancestry privately first. Run only the read-only statements on a known installation. Missing, malformed or unexpected inputs mean stop. No production archive file contents are read. A status count is an as-reported estimate until a matched restored copy confirms the cutoff.

```sh
/usr/bin/python3 -IB - <<'PY'
import json, os, stat, time
from datetime import datetime
from pathlib import Path
d = Path('/var/lib/whitewater-forecast-archive')
def file_info(p):
    st = p.lstat()
    assert stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and stat.S_IMODE(st.st_mode) == 0o600
    assert st.st_uid == d.stat().st_uid and st.st_gid == d.stat().st_gid
    return st.st_size
def age(seconds):
    return int(time.time() - seconds)
try:
    assert d.resolve(strict=True) == d and stat.S_IMODE(d.stat().st_mode) == 0o700
    p = d/'status.json'
    assert file_info(p) < 16384
    r = json.loads(p.read_bytes())
    status_age = age(datetime.fromisoformat(r['report_at']).timestamp())
    wal = d/'archive.sqlite-wal'
    print('ready_fresh', r['status']=='ready' and 0 <= status_age <= 120)
    print('db_wal_bytes', file_info(d/'archive.sqlite'), file_info(wal) if os.path.lexists(wal) else 0)
    print('status_combined_cap', int(r['combined_bytes']), int(r['budget_bytes']))
    print('writer_drops', sum(map(int, r['writer_drops_since_start'].values())))
    for key in ('ifs','hrdps'):
        s = r['sources'][key]
        print(key, 'captures_gaps_ages_s_first_last_write', int(s['captures']), int(s['cadence_gaps']),
              *(age(int(s[name])/1e6) for name in ('first_retrieved_us','last_retrieved_us','last_write_us')))
    for kind,path in [('live',d),('scratch',Path('/var/lib/whitewater-forecast-system')),
                      ('release',Path('/opt/whitewater-mountain'))]:
        v=os.statvfs(path)
        print(kind, 'free_bytes_inodes_same_device_as_live', v.f_bavail*v.f_frsize, v.f_favail,
              path.stat().st_dev == d.stat().st_dev)
except Exception:
    print('inspection_incomplete')
    raise SystemExit(1)
PY
```

3. Check local OS release, Pi model, memory and storage type without serials or addresses. Use the following field-limited queries. For backup timer and alert substitute the actual locally identified units if different. Check the triggered job and alert mapping privately. Record actual elapsed spacing, overlapping windows and timeout hierarchy. Verify socket, writer lock, System lock and state owner/mode/inode continuity from existing metadata. Check lock holders by local inode comparison, without opening lock files for write. Current absence of a holder does not reserve a window.

```sh
uname -m
getconf PAGESIZE
/usr/bin/python3 -IB -c 'import sqlite3,platform;print(platform.python_version(),sqlite3.sqlite_version)'
awk '/^(MemTotal|MemAvailable|SwapFree):/ {print $1,$2}' /proc/meminfo
cat /proc/sys/net/unix/max_dgram_qlen
findmnt -n -o FSTYPE -T /var/lib/whitewater-forecast-archive
systemctl show whitewater-mountain.service whitewater-forecast-archive.service russell-pi-backup.service \
  -p ActiveState -p SubState -p Result -p UnitFileState -p NRestarts -p MemoryCurrent -p MemoryPeak \
  -p EffectiveMemoryMax -p MemoryHigh -p MemoryMax -p CPUQuotaPerSecUSec -p CPUWeight \
  -p TasksCurrent -p TasksMax -p LimitFSIZE -p TimeoutStartUSec -p TimeoutStopUSec \
  -p NoNewPrivileges -p PrivateNetwork -p ProtectSystem -p RestrictAddressFamilies
```

4. Use existing private evidence for the finalized System receipt, active v1 recovery UUID and watermarks, service account and pin bindings, script anchors and preserved four-category loop, inherited fd 9, alert, wrapper wait and configured archive deadline. Confirm no unreviewed effective command, drop-in, mount or selector changes via local match flags. Confirm current provider wait/stop status, sender losses and silence from existing redacted diagnostics. v1 has no durable sender ledger. Do not infer zero missing fetches from counters. Compare cadence with counts, known incident bounds, distinct/repeat counts and last successful recoveries. For missing metrics defer to B.
5. Inspect already available verified quota, throughput, existing retained bytes, per-category growth, last exact recovery age, duration and protected snapshot survival records. No Rclone about, Restic connection, token refresh, dry run, backup or remote listing in A. Confirm whether daily backup refers to the actual archive-bearing System job. The older 30-minute assumption changes both transfer and callout feasibility. A daily timer can still have a 30-minute job deadline.

### Redacted return form

| Group | Return only |
|---|---|
| Release | current / previous / wrapper / tool / tree / pin / adapter / boot / command / unchanged configuration match booleans, finalized and pending booleans |
| Archive | active-verified, UUID continuity, status age, per-model counts, distinct, repeats, first/last ages, gaps, maximum retrieval and ingestion delay, unaccounted intervals, drops, busy or stopped flags |
| Resources | OS family, versions, CPU architecture, pages, RAM, filesystem type, DB+WAL bytes, free bytes/inodes by role, same-mount flags, queue limit, effective service limits, peak consumption |
| Backup | tag/lock/layout/selector match, lock free, interval and limits in seconds, last verified age, proof-chain survival, restored replay and identity flags, failure count, aggregate growth and available quota, measured upload/download and loaded job maximum |
| Decision | unknowns, holds, separate rights decisions for GFS reuse and seven-field retention, delivery risk accepted or held |

## B. Separate authorization for private scratch, repository reads and tests

Only after A. Obtain separately approved quota/usage and throughput evidence if absent. Inspect the existing exact retention dry-run keep/remove sets locally under the established policy and lock without executing changes. Require pre-install, empty/active where applicable, last good populated v1, dashboard fallback, current and all subsequent stage IDs protected. Match repository independently. Rebuild both pins from independent trusted Git material. Run [monthly preflight](../../deploy/pi/forecast-archive-monthly.md#3-pre-change-encrypted-checkpoint-and-direct-cutover) with the latest verified populated full ID and an approved age. It stages code, takes locks, reads the repository and restores into scratch. It is **outside A**. Compare the full detached audit with original identities, clocks, revision hashes, per-source ordered gaps and replay. Reconcile deltas after the checkpoint before cutover. Keep credentials in the existing protected execution context. No private inputs to these research scripts.
