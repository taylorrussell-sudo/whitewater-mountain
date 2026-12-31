"""Trusted supervisor extension inside the pinned WW-10A helper namespace only."""
# Loaded as source by pack.py. All existing identity, receipt and lock checks
# are the original helper's functions. Keep interruption away from mutations.
import os
from contextlib import ExitStack
from pathlib import Path
import time

cancelled = False


def interrupt(*_):
    global cancelled
    cancelled = True


def admission():
    need(not cancelled, "interrupted")
    metrics = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, _, data = line.partition(":")
        if key in ("MemAvailable", "SwapFree"):
            count, unit = data.split()
            need(unit == "kB", "memory_units")
            metrics[key] = int(count)
    need(min(metrics.get(name, 0) for name in ("MemAvailable", "SwapFree")) >= 1024**2,
         "deferred_memory")
    for path, minimum in (("/var/lib", 8192), ("/run", 32)):
        usage = os.statvfs(path)
        need(usage.f_bavail*usage.f_frsize >= minimum*MIB and usage.f_favail >= 1000,
             "deferred_space")


def cleaned(scratch):
    scratch.cleanup()
    need(not os.path.lexists(scratch.root), "cleanup_required")


def protected_scratch(scope, parent):
    scratch = Scratch(Path(parent))
    scope.callback(cleaned, scratch)
    return scratch


def probe_stage(files):
    with ExitStack() as trial:
        analyze(protected_scratch(trial, "/var/lib"), None, files, None, True, probe=True)
    admission()


def transaction(mode, files):
    global END
    admission()
    with ExitStack() as finish:
        with locked() as (lockfd, binding):
            END = time.monotonic()+180
            if mode == "selftest":
                schedule(binding)
                probe_stage(files)
                return "WW11D synthetic probe and cleanup passed. No recovery.\n"
            proof, repository, secrets, stage = local(binding)
            admission()
            need(time.monotonic() < END, "timeout")
            if mode == "preflight":
                return "WW11D local gates passed. Repository and recovery untested.\n"
            need(mode in ("run", "detail"), "identity_or_mode")
            probe_stage(files)
            scratch = protected_scratch(finish, "/var/lib")
            # D. The only network-capable stage. Drop temporary client inputs
            # before releasing exclusion or starting the offline worker.
            with ExitStack() as keys:
                client = restic_client(protected_scratch(keys, "/run"), secrets, lockfd)

                def approved_read(*args):
                    admission()
                    return client(*args)

                bundle = recover(approved_read, proof, repository, stage, scratch)
                need(time.monotonic() < END, "timeout")
            del secrets, client
        # E. Fresh, privilege-dropped interpreter with only the detached pair.
        admission()
        output = analyze(scratch, bundle, files, proof, mode == "detail")
    # F. All callbacks have completed and checked absence before output.
    need(not cancelled, "interrupted")
    return output
