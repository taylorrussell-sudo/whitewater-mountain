# Phase 2 verification record

Development used the exact main base `02b4a4c80b1dc53ebdd67983b4b8ce404558d846`. Checks ran on x86-64 Debian 13 with Python 3.12.14, SQLite 3.53.1, Chromium 156.0.8078.79, Nginx 1.26.3, Restic 0.18.0 and Rclone 1.60.1-DEV. All archive and forecast values were synthetic. The only running HTTP services were isolated local test clients and servers. The production Pi, providers, deployed jobs and repositories for household backups were outside the test environment.

| Command from the checkout | Result |
| --- | --- |
| `RESTIC_PATH=<restic> NGINX_PATH=<nginx> python -B -m unittest discover -s mountain_service/tests -v` | 44 service tests, including ingress and real Restic, archive faults and replay. |
| `CHROMIUM_PATH=<chromium> python -B -m unittest discover -s tests -v` | 41 passed, covering static and live fixture dashboards, wall and phone layouts, theme, ingress framing, galleries and refresh. |
| `RESTIC_PATH=<restic> python -B -m unittest discover -s deploy/pi/tests -v` | 34 passed, including real Restic/Rclone selective recovery of configuration, pinned release staging, overlap rejection, interrupted install/activation, retry, finalize and rollback. |
| `python -B -m unittest discover -s poc/tests -v` | 16 passed. |

The permanent utility also staged the exact base and implementation commit `972088d657ff7dbedb6a22db5dee44668624bf2c` into a scratch release tree and verified both CLI versions and Git trees. A separate smoke launched each reviewed runtime on loopback with archive and providers off, checked cache health, retained a fixture with four manual batches already used and a provider stop, simulated interruption after a pointer switch and verified rollback to the prior runtime. Initial fixture setup had allocated only one batch. The corrected smoke reserved four batches individually. Default systemd verification hit Cloud restrictions on `/run`; user-mode `systemd-analyze verify` passed with a scratch runtime directory and local socket access. This was unit validation, without starting systemd services.

The archive tests include separate synthetic IFS and HRDPS responses, partial and totally unavailable data, repeat sightings, changed content, a return to an older revision, unknown issuance, retrieval cutoffs, queue saturation with a real Unix socket, disabled capture, unavailable or abruptly killed writer, locked DB, near-budget and low-disk pause, wrong DB identity and corruption. Synthetic HTTP checks fetched the normal dashboard and fresh forecast API during the failures. The process kill exercised a stale socket and WAL recovery. The lock and capacity tests use bounded deterministic controls. The writer's filesystem floor is exercised with a simulated disk-usage report.

The native Restic drill created an encrypted local test repository and populated the four normal tags. It captured an archive with live committed WAL, inspected the new full System snapshot ID, restored only two archive artifacts and replayed the expected capture. An additional copy test left an uncommitted insert running, which was absent from the snapshot. A deliberately excluded manifest, a missing source and missing scratch exercised failure codes and preservation of earlier verified receipts, with a new base System snapshot in each case. Two independently opened lock descriptors proved overlap was refused. The initial test restored ancestor directories and hit a sandbox ownership failure at the shared temporary directory. Recovery now scopes the Restic restore to the archive bundle subtree. Socket tests first hit the default sandbox's bind restriction and passed with local socket execution available.

## Measured costs

The [benchmark](benchmark.py) processes 5,840 distinct full-horizon synthetic responses, the scheduled count for one year at 16 responses per day. Both points contain invented varying temperature, snowfall and wind. Processes ran separately with short SQLite WAL checkpoints on an x86-64 Cloud overlay filesystem.

```sh
for mode in baseline encode write; do
  PYTHONPATH=. python -B review/forecast-intelligence-phase-2/benchmark.py "$mode"
done
```

| Mode | CPU seconds | Wall seconds | Peak RSS |
| --- | ---: | ---: | ---: |
| Generate and normalize baseline | 2.062 | 2.068 | 19.59 MiB |
| Baseline plus archive envelope encoding | 2.860 | 2.868 | 19.59 MiB |
| Baseline plus encoding, zlib, SQLite and size checks | 6.392 | 8.516 | 20.86 MiB |

The incremental encoding cost was about 0.14 ms CPU per response. Incremental writing over encoding was about 0.60 ms CPU per response. These processes include the synthetic generator and Python runtime. The RSS delta of about 1.28 MiB is a benchmark-process increase, not a measurement of the separate service's resident set or total cgroup overhead. No provider time or idle daemon heartbeat is included. The largest envelope was 9,431 bytes. Combined DB/WAL peaked at 27.76 MiB, and the final standalone snapshot was 26.93 MiB. SQLite snapshot and local verification took about 0.20 s and 0.07 s respectively. Extrapolating equal response mix to 28 daily successes gives about 47 MiB/year before WAL. Phase 1's higher allowance remains appropriate until there are approved measurements from real captures. Restic backend runtime, deduplication, growth and restored bytes on the Pi remain unmeasured.

## Remaining installation checks

- Use the reviewed unit and exact installed System job in an isolated ARM64 drill. Verify mode and UID of the SQLite sidecars, System staging and the selectively restored artifacts when the archive UID differs from the System job UID, installed Restic syntax and exact exclusions. Preserve the existing System lock and job timeout. Drill reboot, interrupted unit/drop-in publication, backup timeout and coordinated rollback under the actual systemd versions. Cloud service and release transaction tests cannot verify production systemd behavior.
- On the target kernel, check actual Unix datagram queue depth and backpressure, 16 KiB OS pages, the 32 MiB dashboard file limit, writer limits, NVMe free space and inodes, WAL after interrupted writes, near-capacity online backups and a scratch restore. Measure idle RSS and cgroup peak, collector latency, CPU and NVMe I/O alongside the wall browser and household workload.
- Complete physical acceptance and separate installation approval. After an approved pilot, measure actual volume, cadence gaps, stale status, and time from the last committed capture to the verified System watermark. Validate recovery duration and the existing System retention coverage against permitted forecast storage.
