# Reproduction and evidence scope

Use a disposable Linux **non-root** checkout of this branch, real Git history, current America/Vancouver tzdata, Python ≥3.12, /usr/bin/python3, local Git, Bash, curl, Restic 0.18.0 and local Rclone. No network, credentials, provider endpoints, real paths or production data required at test time. Allow Unix sockets and the local test servers. Use an empty private environment, owner-only temporary space, an unprivileged trusted checkout and at least 20 GiB free for simultaneous long runs. Keep scratch outputs outside Git. Some existing adapter tests create short-lived private trees inside the checkout. Never stage them. No tests here run the expiration/pruning scenario.

Fetch the separate reviewed research object ahead of time if missing. Verify its SHA first. The scripts use git show to load the reviewed fixture functions at that immutable object. No moving branch import. Run from the repository root with assertions enabled. Use a clean unmodified runtime tree matching the report.

```bash
set -eu
umask 077
d=research/ww-09a-1
out=$(mktemp -d)
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:deploy/pi
export RESTIC_PATH=$(command -v restic)
git cat-file -e e801e873d617c9d3ebf93087c5e2f745b62ca421^{commit}
git diff --exit-code e553207b3b7eb48605aac194374d732154bb76dc -- deploy/pi mountain_service index.html analysis poc
python3 "$d/pins.py" >"$out/pins.json"
cmp "$d/pins.json" "$out/pins.json"
python3 "$d/repeat.py"
python3 -m unittest discover -s "$d" -v
python3 "$d/transition.py" >"$out/transition.json"
python3 "$d/contention.py" >"$out/contention.json"
python3 "$d/history.py" >"$out/history.jsonl"
for volume in normal stress; do
  for layout in monthly single v1; do
    python3 "$d/season.py" "$layout" "$volume" >"$out/$layout-$volume"
  done
done
cat "$out"/{monthly,single,v1}-{normal,stress} >"$out/season.jsonl"
```

For cold Rclone measurement, use the following variant **instead of** a monthly process above. It keeps the disposable repository alive through probing. Use an installed /usr/bin/rclone. For the 120-snapshot stress variant stop schedule generation after day 120 by taking the same prefix of the generated repository at that checkpoint. The recorded measurements used private filesystem copies of the synthetic repositories at 180 and 120 snapshots. Restore to fresh scratch and count the child response pipe, including protocol and index overhead. The Rclone configuration is generated locally with only a local filesystem backend.

```bash
PYTHONPATH=.:deploy/pi:"$d" python3 - "$out" <<'PY'
import os,sys
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from season import run
from transfer import measure
os.umask(0o077)
for label in ('normal','stress'):
    with TemporaryDirectory() as tmp:
        with (Path(sys.argv[1])/('monthly-'+label)).open('w') as out, redirect_stdout(out):
            run(Path(tmp),'monthly',label=='stress')
        measure(Path(tmp)/'repository',label=='stress')
PY
```

Run python3 research/ww-09a-1/check.py to cross-check the committed evidence. Check 24 results, four increasing checkpoints per layout/volume, same historic hashes for both expanded layouts at every checkpoint, identical row totals and complete prior prefixes. Raw lengths in bytes, timings in seconds, memory Linux KiB. UUIDs, generated encrypted keys, chunk boundaries, absolute paths, latencies and object lengths vary on rerun. No protected ID, config, secret or payload is included. Python CPU is user+system, child CPU sums terminated children and child peak is the largest individual child high-water mark, not an aggregate across processes. The actual cost runs overlapped all six cases, regression tests and emulator load on a four-CPU quota host. Process timings are single observations under variable contention. Compare correctness, ranges and trends, never require matching stopwatches.

### Existing tests

```bash
python3 -m unittest -v mountain_service.tests.test_{forecast_archive,archive_v2,archive_acceptance,archive_monthly,archive_system} \
  analysis.snowstudy.test_study analysis.test_atmosphere analysis.test_snowfall_attribution
python3 -m unittest discover -s deploy/pi/tests -v
python3 -m unittest -v \
  analysis.archive_expansion.test_retention.RetentionTest.test_sealed_ciphertext_damage_can_escape_metadata_and_active_checks \
  analysis.archive_expansion.test_retention.RetentionTest.test_absolute_system_root_is_another_random_path
git worktree add --detach "$out/prior" e801e873d617c9d3ebf93087c5e2f745b62ca421
(cd "$out/prior" && python3 -m unittest discover -s research/ww-09a-archive -v)
```

* WW-09A 7/7, plus its interoperability method twice with production and fallback IDs and corresponding version assertions, and the eight additional boundary/fault tests. [Pins](pins.py) stages unmodified selections through the permanent upgrader. [Repeat](repeat.py) changes only expected release IDs and version literals in memory. [Transition](transition.py) uses the actual Collector with synthetic fetch callback, CLI writers, adapter, migration methods, System callout, upgrade selection and Restic. It relocates the installation root constant and unit paths in scratch, simulates service manager, active v1 installation state, application health, environment and effective writer checks, and uses a single UID. It runs prepare's full preflight, direct cutover and rollback without the outer CLI lock wrapper. It opens copies of each recovered set in isolation. Clock-driven due cycles, private installed job/settings, systemd locks through a real service change and native reboot remain outside this proof.
* Application/analysis 85/86 passed on x86, privileged cross-UID drill excluded there. Initial socket-denied run had eight failures and two errors. All cleared with local sockets enabled. Deployment 47/48 in first pass with the sole loopback bind denial passing on isolated rerun. Includes existing monthly and single reference stage tests, exact local encrypted configuration and archive recovery, mixed relative and absolute paths, failed callouts and interrupted publication/retry. The upgrade regression also ran Rclone's local backend. Both selected encryption fault/grouping tests passed. Expected simulated rejections and loss warnings are part of fault coverage.
* Transition harness initially hit denied socket binding and an incorrect **fixture** pin-root relocation that caused configuration staging to fail with exit 3. Corrected the scratch path and reran the whole chain successfully. No installed source edits. Contention test also required local sockets. Neither test is a dashboard release test.

### ARM guest

Use Debian trixie packages from trusted verified media. Extract into an **empty private disposable directory**, no host paths shared with the guest. Tools on x86 were QEMU 10.0.13 system-arm and GNU cpio with their dependencies. ARM64 packages used were linux-image-6.12.117+deb13-arm64-16k-unsigned, busybox-static, python3.13-minimal, libpython3.13-minimal, libpython3.13-stdlib, libc6, libssl3t64, libbz2-1.0, libffi8, liblzma5, libsqlite3-0, libuuid1, zlib1g, libexpat1, libpcre2-8-0, libzstd1, restic, git, libgcc-s1, tzdata, libtinfo6 and libreadline8t64. The initramfs includes only trial sources and software. The script creates a minimal disposable guest account database, no host user changes. Use one new extraction per run.

```bash
bash research/ww-09a-1/guest.sh "$FRESH_ARM_PACKAGE_ROOT"
# Separate diagnostic only, instruction-counted virtual time
bash research/ww-09a-1/guest.sh "$SECOND_FRESH_ARM_PACKAGE_ROOT" virtual
```

Inspect the unittest summaries in serial output, not the VM exit code. QEMU virt TCG with no NIC, 4 GiB guest, tmpfs, Debian Linux 16 KiB pages, Python 3.13.5, SQLite 3.46.1, ARM64 Restic 0.18.0. The two-vCPU trial uses wall timers. The separate single-vCPU trial advances virtual time by instruction count and is **functional evidence only**. The guest uses the repository's root-only test with real guest UID/GID 1102/1103, backup UID 0, nobody for Git, a synthetic Git pin and a single-file fixture. A passing guest test cannot establish native cross-user monthly recovery. For the later separate disposable native fixture only, run the same root test in isolation with ARCHIVE_ROOT_DRILL=1 and an absolute RESTIC_PATH, then the [additional gates](commission.md#shortest-remaining-fixture-gate).

The first guest bootstrap failed to create BusyBox links before /proc existed. Using its absolute path corrected mounting. The wall-timer run then passed all twelve data tests in 108.703 guest seconds, but timed out during the separate privilege drill at the existing 15 s version check. A virtual-time retry exposed restrictive host umask on test source extraction. The guest builder makes **only the disposable source files** world-readable for the test identities, consistent with a staged code install. Private data remains owner-only. Final virtual run passed the cross-user test (22.694 virtual seconds) and 12 data tests (5.802 virtual seconds). The configuration-exclusion negative control emitted the expected base-only backup warning. The original test removed synthetic live files, configuration and pins, recovered from the retained precise ID and rebuilt the Git release before comparing fingerprints. No shared storage, systemd or native ARM timings involved.
