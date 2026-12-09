"""Migrate the separately installed forecast archive under its existing locks."""

import argparse
import fcntl
import json
import os
import pwd
import shutil
import signal
import stat
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp

sys.path.insert(0, str(Path(__file__).resolve().parent))
import archive_adapter as adapter
import upgrade

INSTALLATION_STATE = "active-verified"
V1_PIN = "6f99edd726585a3a8de4254bbc2ab0b97497cb21"
ARCHIVE_DB = "forecast-archive.sqlite"
ARCHIVE_MANIFEST = "forecast-archive.json"
CATALOG = "forecast-archive.catalog.json"
MONTHLY = "monthly"
MIN_FREE = 256 * 1024**2
CAP = 512 * 1024**2
V2 = {"application_id": 0x574D4641, "schema_version": 2,
      "accepted_handoffs": [1, 2], "backup_contract": 2}
need = adapter.need


def runtime(pin, module, *args, account=None, timeout=15):
    return json.loads(upgrade.run(["/usr/bin/python3", "-EsB", "-m", module, *map(str, args)],
                                  cwd=pin, account=account, timeout=timeout))


def compatible(pin, expected, *, account=None):
    data = runtime(pin, "mountain_service.forecast_archive", "compatibility", account=account)
    need(all(data.get(key) == value for key, value in adapter.ABI.items()),
         "The archived v1 sender contract is unavailable.")
    if expected == 2:
        need(data.get("expansion") == V2 and data.get("read_schemas") == [1, 2]
             and data.get("produced_handoffs") == [1, 2],
             "The new runtime lacks the reviewed archive compatibility contracts.")
    else:
        need("expansion" not in data, "The installed writer is not the reviewed legacy runtime.")
    return data


def staged_runtime(data):
    need(data.get("staged_acceptance") == 1,
         "The approved archive runtime lacks staged recovery evidence support.")


def verify_writer(host, paths, pin, flags=(), *, database=None):
    pid = host.show_value(adapter.WRITER, "MainPID")
    need(host.show_value(adapter.WRITER, "FragmentPath") == str(paths.writer)
         and not host.show_value(adapter.WRITER, "DropInPaths") and pid.isdecimal() and int(pid) > 0,
         "An effective archive writer override or inactive process requires review.")
    process = Path("/proc") / pid
    expected = ["/usr/bin/python3", "-EsB", "-m", "mountain_service.forecast_archive",
                "writer", str(database or paths.database), *flags]
    stat_fields = (process / "status").read_text().splitlines()
    account = pwd.getpwnam("whitewater-mountain")
    need((process / "cwd").resolve(strict=True) == pin
         and (process / "cmdline").read_bytes().split(b"\0") == [*map(os.fsencode, expected), b""]
         and str(account.pw_uid) == next(line.split()[2] for line in stat_fields if line.startswith("Uid:"))
         and str(account.pw_gid) == next(line.split()[2] for line in stat_fields if line.startswith("Gid:")),
         "The writer process does not match the reviewed runtime, arguments or account.")


def verify_effective_backup(host, paths):
    command = host.show_value(adapter.JOB, "ExecStart")
    need(command.count(f"path={paths.script} ;") == 1
         and f"argv[]={paths.script} ;" in command,
         "The backup service does not directly invoke the reviewed System script.")


def verify_collector(host, dropin):
    pid = host.show_value(adapter.APP, "MainPID")
    need(pid.isdecimal() and int(pid) > 0, "The collector process is unavailable.")
    scope = ("MOUNTAIN_FORECAST_ARCHIVE_SOCKET", "MOUNTAIN_ARCHIVE_RUNTIME_COMMIT",
             "MOUNTAIN_ARCHIVE_UUID", "MOUNTAIN_ARCHIVE_GFS", "MOUNTAIN_ARCHIVE_POINT_EXTRAS",
             "MOUNTAIN_ARCHIVE_ACTIVATION_EPOCH")
    expected = {item.split("=", 1)[0]: item.split("=", 1)[1] for line in dropin.splitlines()
                if (item := line.removeprefix("Environment=")).partition("=")[0] in scope}
    current = {}
    for entry in (Path("/proc") / pid / "environ").read_bytes().split(b"\0"):
        key, _, value = os.fsdecode(entry).partition("=")
        if key in scope:
            need(key not in current, "Duplicate effective archive configuration.")
            current[key] = value
    need(current == expected, "The collector environment differs from the journaled archive configuration.")


def require_recent_checkpoint(manifest, max_age_hours):
    captured = datetime.fromisoformat(manifest["captured_at"])
    age = (datetime.now(timezone.utc) - captured).total_seconds()
    need(0 <= age <= max_age_hours * 3600, "The encrypted v1 checkpoint is stale.")


def flags(commit):
    return ("--schema", "2", "--runtime-commit", commit)


def local_owner(path, account, *, directory=False):
    info = path.lstat()
    need((stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)
         and stat.S_IMODE(info.st_mode) == (0o700 if directory else 0o600)
         and (info.st_uid, info.st_gid) == (account.pw_uid, account.pw_gid)
         and path == path.resolve() and (directory or info.st_nlink == 1),
         "An archive path differs from the configured private account or mode.")
    return info


def sidecars_clear(database):
    need(not any(os.path.lexists(str(database) + suffix) for suffix in ("-wal", "-shm", "-journal")),
         "SQLite sidecars remain. Close readers and preserve all archive files before retrying.")


@contextmanager
def writer_guard(paths, account):
    guard = paths.state / "writer.lock"
    local_owner(guard, account)
    descriptor = os.open(guard, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        inode = os.fstat(descriptor)
        need((inode.st_dev, inode.st_ino) == (guard.stat().st_dev, guard.stat().st_ino),
             "The writer lock inode changed.")
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(descriptor)


def capture_us(manifest):
    captured = datetime.fromisoformat(manifest["captured_at"])
    need(captured.tzinfo is not None and captured.utcoffset().total_seconds() == 0,
         "Archive capture time must be in UTC.")
    age = captured - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return (age.days * 86400 + age.seconds) * 1_000_000 + age.microseconds


def exact_recovery(restic, receipt, paths, pin, candidate, version, account, *, audit_flags=(),
                   activation=None, monthly=False):
    """Independently restore one exact System snapshot using the existing Restic credential path."""
    snapshot = receipt["snapshot_id"]
    selected = replace(restic, snapshot=snapshot)
    repository = selected.verify_snapshot()["repository_id"]
    observed = json.loads(selected.command("snapshots", "--json", snapshot))
    need(len(observed) == 1 and observed[0]["id"] == snapshot
         and adapter.TAG in observed[0].get("tags", []), "The exact System snapshot is unavailable.")
    config = receipt["configuration"]
    manifest = receipt["manifest"]
    need(config["path"] == f"/{adapter.TAG}/mountain-archive"
         and config["runtime"]["path"] == str(pin) and config["runtime"]["commit"] == pin.name
         and config["runtime"]["schema_version"] == manifest["schema_version"] == version
         and (receipt["archive_uid"], receipt["archive_gid"]) == (account.pw_uid, account.pw_gid),
         "The recovery receipt does not match the archive runtime, schema or account.")
    installed = {"system_job": paths.script, "writer": paths.writer, "opt_in": paths.dropin}
    need(config["writer_at_boot"] is True and all(
        config["files"][key] == {"installed_path": str(path),
                                  "file": adapter.fingerprint(path) if os.path.lexists(path) else None}
        for key, path in installed.items()), "The verified System configuration differs from the installed set.")
    need((manifest.get("layout"), config["runtime"].get("layout")) ==
         ((MONTHLY, MONTHLY) if monthly else (None, None)),
         "The recovery receipt does not match the approved archive layout.")
    artifacts = [Path(selected.literal_path(item)) for item in receipt["paths"]]
    bundle = artifacts[0].parent
    need(bundle.parent == paths.state and bundle.name.startswith(".system-archive-"),
         "The recorded archive selection differs from the existing System staging layout.")
    database = CATALOG if monthly else ARCHIVE_DB
    sealed = []
    expected = {bundle / database, bundle / ARCHIVE_MANIFEST}
    if monthly:
        segment_names = [entry["name"] for entry in [manifest["active"], *manifest["sealed"]]]
        need(all(name == f"segment-{number:08d}.sqlite"
                 for number, name in enumerate([*segment_names[1:], segment_names[0]])),
             "The recovery receipt segment sequence is invalid.")
        sealed = [paths.state / MONTHLY / name for name in segment_names[1:]]
        expected.update([*sealed, bundle / segment_names[0]])
    need(set(artifacts) == expected and len(artifacts) == len(expected),
         "The recovery receipt archive selection differs from its inventory.")
    with TemporaryDirectory(prefix="migration-restore-", dir=paths.private) as scratch:
        target = Path(scratch)
        opts = {"timeout": selected.restore_timeout, "stdout": subprocess.DEVNULL}
        selected.command("restore", f"{snapshot}:/{adapter.TAG}", "--target", target, "--verify",
                         "--include", "/mountain-archive", **opts)
        recovered = target / "mountain-archive"
        installation = runtime(pin, "mountain_service.archive_install", "verify", recovered)
        need(upgrade.digest(recovered / "installation.json") == config["record_sha256"]
             and all(installation[key] == config[key] for key in ("runtime", "files", "writer_at_boot")),
             "Restored archive installation differs from the exact receipt.")
        selected.command("restore", f"{snapshot}:{bundle.parent}", "--target", target, "--verify",
                         *[f"--include=/{item.parent.name}/{item.name}" for item in artifacts], **opts)
        restored = target / bundle.name
        for file in sealed:
            os.rename(target / MONTHLY / file.name, restored / file.name)
        mode = flags(pin.name) if version == 2 else ()
        if monthly:
            mode += ("--layout", MONTHLY)
        recovered_manifest = runtime(pin, "mountain_service.forecast_archive", "verify", restored,
                                     "--file-owner", account.pw_uid, "--group", account.pw_gid, *mode,
                                     timeout=120)
        need(manifest == recovered_manifest, "Restored archive manifest differs from its receipt.")
        coverage = None
        if activation is not None and activation["stage"]:
            coverage = runtime(candidate, "mountain_service.forecast_archive", "coverage", restored / database,
                               activation["stage"], activation["started_us"], activation["after_id"],
                               capture_us(manifest), "--file-owner", account.pw_uid, timeout=60)
            need(not coverage["errors"], "Restored forecast coverage failed:\n" + "\n".join(coverage["errors"]))
        audit = runtime(candidate, "mountain_service.forecast_archive", "audit", restored / database,
                        "--file-owner", account.pw_uid, "--timeout", 600, *audit_flags, timeout=610)
        probes = {}
        for key, evidence in audit["sources"].items():
            for cutoff in (evidence["first_retrieved_us"], evidence["last_retrieved_us"]):
                result = runtime(candidate, "mountain_service.forecast_archive", "as-of",
                                 restored / database, key, cutoff, "--file-owner", account.pw_uid)
                probes[f"{key}/{cutoff}"] = result["revision_sha256"]
        return {"snapshot_id": snapshot, "repository_id": repository, "manifest": manifest,
                "audit": audit, "replay": probes, "coverage": coverage}


def stage_features(stage):
    return {"intake": stage >= 1, "gfs": stage >= 2, "point_extras": stage == 3}


def dropin_for(journal, stage, epoch):
    if stage == 0:
        return ""
    result = journal["baseline_dropin"] + f"Environment=MOUNTAIN_ARCHIVE_ACTIVATION_EPOCH={epoch}\n"
    if stage >= 2:
        result += (f"Environment=MOUNTAIN_ARCHIVE_RUNTIME_COMMIT={journal['commit']}\n"
                   f"Environment=MOUNTAIN_ARCHIVE_UUID={journal['copy']['audit']['archive_uuid']}\n"
                   f"Environment=MOUNTAIN_ARCHIVE_GFS=1\n"
                   f"Environment=MOUNTAIN_ARCHIVE_POINT_EXTRAS={int(stage == 3)}\n")
    return result


def activation_for(journal, stage, epoch):
    return {"stage": stage, "epoch": epoch, "features": stage_features(stage),
            "runtime_commit": journal["commit"], "archive_uuid": journal["copy"]["audit"]["archive_uuid"],
            "dropin_sha256": adapter.sha(dropin_for(journal, stage, epoch).encode())}


def accepted_chain(journal, through):
    """Validate receipt bindings and snapshot ancestry for the completed stages."""
    previous = None
    for stage in range(through + 1):
        proof = journal["checkpoints"].get(f"stage-{stage}")
        if proof is None:
            return None
        activation = proof["activation"]
        identity = activation_for(journal, stage, activation["epoch"])
        manifest = proof["manifest"]
        coverage = proof["coverage"]
        need(all(activation[key] == value for key, value in identity.items())
             and capture_us(manifest) >= activation["started_us"]
             and manifest["archive_uuid"] == identity["archive_uuid"]
             and manifest["runtime_commit"] == identity["runtime_commit"] and manifest["schema_version"] == 2
             and manifest.get("layout") == (MONTHLY if journal.get("monthly") else None)
             and upgrade.RESTIC_ID.fullmatch(proof["snapshot_id"])
             and upgrade.RESTIC_ID.fullmatch(proof["repository_id"])
             and proof["previous_snapshot"] == (previous["snapshot_id"] if previous else None)
             and (previous is None or (proof["repository_id"] == previous["repository_id"]
                                       and proof["snapshot_id"] != previous["snapshot_id"])),
             f"Stage {stage} recovery receipt does not match the reviewed activation.")
        if stage:
            expected_sources = {"ifs", "hrdps"} | ({"freezing_profile"} if stage >= 2 else set())
            need(not coverage["errors"] and set(coverage["sources"]) == expected_sources
                 and coverage["stage"] == stage and coverage["since_us"] == activation["started_us"]
                 and coverage["after_id"] == activation["after_id"]
                 and coverage["through_us"] == capture_us(manifest),
                 f"Stage {stage} coverage does not match its exact recovery window.")
        previous = proof
    return previous


class Migration:
    def __init__(self, v1, restic, account):
        self.v1 = v1
        self.p = v1.paths
        self.host = v1.host
        self.git = v1.git
        self.restic = restic
        self.account = account
        self.journal_path = self.p.private / "migration-v2.json"

    def save(self, journal, phase):
        journal["phase"] = phase
        journal["changed_at"] = datetime.now(timezone.utc).isoformat()
        upgrade.write_json(self.journal_path, journal)

    def journal(self):
        return upgrade.read_json(adapter.protected_path(self.journal_path, 0o600))

    def finalized(self):
        p = self.p
        need(not os.path.lexists(self.v1.installation.pending), "Finalize the dashboard release first.")
        final = upgrade.read_json(p.app / ".last-finalized.json")
        need(final["release"]["target"] == str(self.v1.installation.active_release())
             and upgrade.RESTIC_ID.fullmatch(final["restic"]["snapshot_id"]),
             "The running dashboard lacks a finalized recovery checkpoint.")
        self.v1.health()
        self.host.check_backup()
        verify_effective_backup(self.host, p)
        return final

    def archive_path(self, journal):
        return self.p.state / MONTHLY / CATALOG if journal.get("monthly") else self.p.database

    def preflight(self, commit, version, snapshot, max_age_hours, *, prepare, monthly=False):
        p = self.p
        predecessor = self.journal() if os.path.lexists(self.journal_path) else None
        need(predecessor is None or predecessor["phase"] == "rolled-back-v1",
             "Resume or inspect the existing migration journal.")
        need(not os.path.lexists(p.state / MONTHLY), "A monthly archive already exists. Preserve and inspect it.")
        dashboard = self.finalized()["release"]
        version_tuple = tuple(map(int, dashboard["version"].split(".")))
        need(upgrade.VERSION.fullmatch(dashboard["version"]) and version_tuple >= (0, 5, 3),
             "Finalize the separately accepted dashboard v0.5.3 milestone first.")
        original = self.v1.journal()
        need(original["phase"] == INSTALLATION_STATE and original["commit"] == V1_PIN,
             "The installed v1 archive differs from the reviewed populated pin.")
        old = self.v1.check_installed(original, active=True)
        verify_writer(self.host, p, old)
        compatible(old, 1, account=self.account)
        initial_status = self.host.status(old, p.database, wait=False)
        local_owner(p.state, self.account, directory=True)
        local_owner(p.database, self.account)
        need(initial_status["budget_bytes"] == CAP and initial_status["combined_bytes"] < CAP,
             "The installed archive capacity does not match the reviewed writer.")
        status = self.v1.receipt()
        receipt = status.get("last_verified") or {}
        need(status["status"] == "verified" and receipt.get("snapshot_id") == snapshot,
             "Supply the exact latest verified populated v1 System receipt.")
        require_recent_checkpoint(receipt["manifest"], max_age_hours)
        candidate = p.pin_parent / commit
        need(upgrade.SHA.fullmatch(commit) and commit != old.name,
             "Supply the exact reviewed dual-format runtime commit.")
        with TemporaryDirectory(prefix=".migration-preflight-", dir=p.app) as temporary:
            scratch = Path(temporary)
            scratch.chmod(0o755)
            staged = scratch / "runtime"
            self.git.stage(commit, version, staged)
            compatibility = compatible(staged, 2, account=self.account)
            staged_runtime(compatibility)
            need(not monthly or compatibility.get("monthly_catalog") == 1,
                 "The approved runtime lacks monthly catalog support.")
            staged_tree = adapter.tree_digest(upgrade.file_tree(staged))
            if os.path.lexists(candidate):
                need(adapter.tree_digest(upgrade.file_tree(candidate)) == staged_tree,
                     "The existing candidate directory differs from the approved Git tree.")
            evidence = exact_recovery(self.restic, receipt, p, old, staged, 1, self.account)
            need(set(evidence["audit"]["sources"]) == {"ifs", "hrdps"}, "The v1 recovery is not populated.")
            original_script = adapter.protected_path(p.original, 0o600).read_bytes()
            expected = adapter.patch_script(original_script, p, old, old.name, original["deadline"])
            need(expected == self.v1.script(), "The installed backup script differs from the exact reviewed pin.")
            patched = adapter.patch_script(original_script, p, candidate, commit, original["deadline"],
                                           expanded=True, monthly=monthly)
            writer = self.render_writer(old, candidate, monthly=monthly)
            (scratch / adapter.WRITER).write_bytes(writer)
            (scratch / "backup").write_bytes(patched)
            self.host.command("/bin/bash", "-n", str(scratch / "backup"))
            self.host.command("systemd-analyze", "verify", str(scratch / adapter.WRITER))
            db_bytes = initial_status["combined_bytes"]
            shared = p.state.stat().st_dev == p.private.stat().st_dev
            need(shutil.disk_usage(p.state).free >= MIN_FREE + (4 if shared else 3) * db_bytes
                 and shutil.disk_usage(p.private).free >= MIN_FREE + db_bytes,
                 "Insufficient free space for preservation, staging and targeted restore.")
            if prepare:
                if predecessor is not None:
                    history = self.p.private / f"migration-v2-rolled-back-{time.time_ns()}.json"
                    upgrade.write_json(history, predecessor)
                if not candidate.exists():
                    os.rename(staged, candidate)
                    upgrade.sync_directory(p.pin_parent)
                self.save({"old": original, "commit": commit, "version": version, "tree": staged_tree, "monthly": monthly,
                           "checkpoints": {"v1": evidence}, "new_writer": writer.decode(),
                           "max_backup_age_hours": max_age_hours, "dashboard": dashboard,
                           "new_script_sha256": adapter.sha(patched), "old_script_sha256": adapter.sha(expected),
                           "old_writer": p.writer.read_text(),
                           "baseline_dropin": p.dropin.read_text()}, "prepared")
        return evidence["snapshot_id"]

    def render_writer(self, old, candidate, *, monthly=False):
        writer = self.p.writer.read_bytes()
        prior = b"WorkingDirectory=" + os.fsencode(old)
        exec_line = (b"ExecStart=/usr/bin/python3 -EsB -m mountain_service.forecast_archive writer "
                     + os.fsencode(self.p.database))
        need(writer.splitlines().count(prior) == writer.splitlines().count(exec_line) == 1,
             "The writer unit does not match the reviewed v1 command.")
        path = self.archive_path({"monthly": monthly})
        target = exec_line.removesuffix(os.fsencode(self.p.database)) + os.fsencode(path)
        return writer.replace(prior, b"WorkingDirectory=" + os.fsencode(candidate)).replace(
            exec_line + b"\n", target + b" " + " ".join(flags(candidate.name)).encode() + b"\n")

    def candidate(self, journal):
        p = self.p
        commit = journal["commit"]
        pin = p.pin_parent / commit
        old = p.pin_parent / journal["old"]["commit"]
        need(upgrade.SHA.fullmatch(commit)
             and adapter.tree_digest(upgrade.file_tree(pin)) == journal["tree"]
             and adapter.tree_digest(upgrade.file_tree(old)) == journal["old"]["pin_tree_sha256"]
             and adapter.fingerprint(p.wrapper)["sha256"] == journal["old"]["wrapper_sha256"],
             "The staged pin, legacy pin or locked permanent wrapper has changed.")
        return pin

    def check_artifacts(self, journal):
        p = self.p
        need(adapter.fingerprint(p.writer, 0o644)["sha256"] in
             (journal["old"]["writer_sha256"], adapter.sha(journal["new_writer"].encode()))
             and adapter.sha(self.v1.script()) in (journal["old_script_sha256"], journal["new_script_sha256"]),
             "Installed writer or backup script drifted from the journal.")
        self.check_dropin(journal)

    def check_dropin(self, journal):
        p = self.p
        if os.path.lexists(p.dropin):
            current = adapter.fingerprint(p.dropin, 0o644)["sha256"]
            known = [journal["baseline_dropin"], journal.get("previous_dropin", ""), journal.get("target_dropin", "")]
            need(current in {adapter.sha(value.encode()) for value in known}, "The archive opt-in has drifted.")

    def quiesce(self):
        p = self.p
        p.dropin.unlink(missing_ok=True)
        upgrade.sync_directory(p.dropin.parent)
        self.host.command("systemctl", "daemon-reload")
        self.host.command("systemctl", "restart", adapter.APP, timeout=65)
        verify_collector(self.host, "")
        self.host.stop(adapter.WRITER)
        self.v1.health()

    def cutover(self):
        p = self.p
        journal = self.journal()
        finalized = self.finalized()
        pin = self.candidate(journal)
        self.check_artifacts(journal)
        need(journal["phase"] in ("prepared", "quiescing", "copying", "publishing", "starting"),
             "The migration is outside the resumable cutover phases.")
        if journal["phase"] == "prepared":
            need(finalized["release"] == journal["dashboard"],
                 "The independently finalized dashboard changed after archive preparation.")
            require_recent_checkpoint(journal["checkpoints"]["v1"]["manifest"], journal["max_backup_age_hours"])
            old = self.v1.check_installed(journal["old"], active=True)
            verify_writer(self.host, p, old)
            self.save(journal, "quiescing")
        if journal["phase"] in ("quiescing", "copying", "publishing"):
            self.quiesce()
            journal.setdefault("quiesced_at", datetime.now(timezone.utc).isoformat())
            with writer_guard(p, self.account):
                local_owner(p.database, self.account)
                sidecars_clear(p.database)
                if journal["phase"] != "publishing":
                    stage = Path(mkdtemp(prefix=".migration-v2-", dir=p.state))
                    os.chown(stage, self.account.pw_uid, self.account.pw_gid)
                    journal["stage"] = str(stage)
                    self.save(journal, "copying")
                    minimum = journal["checkpoints"]["v1"]["audit"]
                    action = "prepare-monthly" if journal.get("monthly") else "prepare-expansion"
                    result = runtime(pin, "mountain_service.forecast_archive", action,
                                     p.database, stage, "--prefix-id", minimum["last_sighting_id"],
                                     account=self.account, timeout=1800)
                    current = result["audit"]
                    need(current["archive_uuid"] == minimum["archive_uuid"] and
                         current["last_sighting_id"] >= minimum["last_sighting_id"] and
                         current["prefix_sha256"] == minimum["history_sha256"],
                         "The final live archive is older than or unrelated to verified v1 recovery.")
                    journal["copy"] = result
                    journal["source_sha256"] = upgrade.digest(p.database)
                    self.save(journal, "publishing")
                stage = Path(journal["stage"])
                local_owner(stage, self.account, directory=True)
                safe_copy = stage / ARCHIVE_DB
                local_owner(safe_copy, self.account)
                need(upgrade.digest(safe_copy) == journal["copy"]["final_v1_manifest"]["sha256"],
                     "The retained final v1 checkpoint differs from the verified copy.")
                self.publish(journal, pin, stage)
                self.save(journal, "starting")
        verify_collector(self.host, "")
        self.start_writer(journal, pin)
        self.stage_zero(journal)

    def publish(self, journal, pin, stage):
        p = self.p
        before = journal["source_sha256"]
        after = journal["copy"]["candidate_sha256"]
        monthly = journal.get("monthly", False)
        sidecars_clear(p.database)
        live = upgrade.digest(p.database)
        if monthly:
            need(live == before, "The final legacy archive differs from the journal.")
            live_directory = self.archive_path(journal).parent
            staged_directory = stage / MONTHLY
            candidate = live_directory if os.path.lexists(live_directory) else staged_directory
            local_owner(candidate, self.account, directory=True)
            catalog = candidate / CATALOG
            local_owner(catalog, self.account)
            need(upgrade.digest(catalog) == journal["copy"]["candidate_catalog_sha256"],
                 "The monthly catalog differs from the verified candidate.")
            observed = runtime(pin, "mountain_service.forecast_archive", "audit", catalog,
                               "--prefix-id", journal["checkpoints"]["v1"]["audit"]["last_sighting_id"],
                               account=self.account, timeout=610)
            need(observed == journal["copy"]["audit"], "The monthly candidate changed after preparation.")
        else:
            need(live in (before, after), "The authoritative archive differs from both verified cutover states.")
            candidate = stage / "expanded.sqlite"
            if live == before:
                local_owner(candidate, self.account)
                sidecars_clear(candidate)
                need(upgrade.digest(candidate) == after, "The expanded working copy differs from its verified hash.")
        original = adapter.protected_path(p.original, 0o600).read_bytes()
        script = adapter.patch_script(original, p, pin, pin.name, journal["old"]["deadline"],
                                      expanded=True, monthly=monthly)
        need(adapter.sha(script) == journal["new_script_sha256"], "The new backup pin differs from its journal.")
        upgrade.write_private(p.writer, journal["new_writer"].encode(), mode=0o644)
        upgrade.write_private(p.script, script, mode=0o700)
        if monthly:
            if candidate == staged_directory:
                os.rename(staged_directory, live_directory)
            upgrade.sync_directory(p.state)
            upgrade.sync_directory(stage)
        elif live == before:
            sidecars_clear(p.database)
            os.replace(candidate, p.database)
            upgrade.sync_directory(p.state)
            upgrade.sync_directory(stage)

    def start_writer(self, journal, pin):
        self.check_v2_files(journal)
        self.host.command("systemctl", "daemon-reload")
        self.host.start(adapter.WRITER)
        self.check_writer(journal, pin)

    def check_v2_files(self, journal):
        p = self.p
        need(adapter.fingerprint(p.writer, 0o644)["sha256"] == adapter.sha(journal["new_writer"].encode())
             and adapter.sha(self.v1.script()) == journal["new_script_sha256"],
             "Writer and backup must both use the exact v2 runtime.")

    def check_writer(self, journal, pin):
        self.check_v2_files(journal)
        database = self.archive_path(journal)
        verify_writer(self.host, self.p, pin, flags(pin.name), database=database)
        status = self.host.status(pin, database, wait=True)
        endpoint = (self.p.state / "ingest.sock").lstat()
        need(self.host.enabled(adapter.WRITER) and stat.S_ISSOCK(endpoint.st_mode)
             and stat.S_IMODE(endpoint.st_mode) == 0o600 and endpoint.st_uid == self.account.pw_uid
             and status["socket"] == [endpoint.st_dev, endpoint.st_ino]
             and status["compatibility"] == {
                 **V2, "runtime_commit": pin.name, "archive_uuid": journal["copy"]["audit"]["archive_uuid"]},
             "The writer boot intent, socket, runtime or database does not match the migration.")
        return status

    def stage_zero(self, journal):
        existing = accepted_chain(journal, 0)
        current = journal.get("activation", {})
        if existing:
            activation = existing["activation"]
        elif current.get("stage") == 0:
            activation = current
        else:
            activation = {**activation_for(journal, 0, uuid.uuid4().hex),
                          "started_us": time.time_ns() // 1000,
                          "after_id": journal["copy"]["audit"]["last_sighting_id"]}
        journal["activation"] = activation
        for stage in (1, 2, 3):
            journal["checkpoints"].pop(f"stage-{stage}", None)
        journal.pop("pending_activation", None)
        journal["target_dropin"] = ""
        self.save(journal, "paused-v2" if existing else "checkout-v2")

    def check_activation(self, journal):
        activation = journal["activation"]
        stage = activation["stage"]
        need(stage in (0, 1, 2, 3) and "pending_activation" not in journal,
             "Finish the pending intake transition before proceeding.")
        desired = dropin_for(journal, stage, activation["epoch"])
        need(all(activation[key] == value for key, value in activation_for(journal, stage, activation["epoch"]).items())
             and (adapter.fingerprint(self.p.dropin, 0o644)["sha256"] == activation["dropin_sha256"]
                  if desired else not os.path.lexists(self.p.dropin)),
             "The installed drop-in differs from the active archive configuration.")
        verify_collector(self.host, desired)
        return activation

    def verification_state(self):
        journal = self.journal()
        need(journal["phase"] in ("checkout-v2", "intake-v2", "paused-v2"),
             "Finish the known cutover or intake operation before verifying recovery.")
        pin = self.candidate(journal)
        self.check_v2_files(journal)
        activation = self.check_activation(journal)
        if activation["stage"] >= 2:
            self.v1.health()
            compatible(self.v1.installation.active_release(), 2, account=self.account)
        return journal, pin, activation

    def reused_receipt(self, journal, activation, expected_id):
        accepted = accepted_chain(journal, activation["stage"])
        if accepted is None:
            return None
        need(accepted["activation"] == activation and expected_id in (None, accepted["snapshot_id"]),
             "This activation already has a different verified recovery receipt.")
        return accepted["snapshot_id"]

    def verify(self, expected_id):
        # The existing job acquires the System lock itself. A downshift can
        # acquire the release lock while the job or the targeted restore runs.
        release_lock = self.v1.installation.lock
        with release_lock(), self.v1.system_lock():
            journal, pin, activation = self.verification_state()
            stage = activation["stage"]
            reused = self.reused_receipt(journal, activation, expected_id)
            if reused:
                return reused
            previous = accepted_chain(journal, stage - 1)
            need(stage == 0 or previous is not None, "The preceding stage requires verified encrypted recovery.")
            self.finalized()
            self.check_writer(journal, pin)
            need(self.restic.password_file is not None, "Supply the approved existing Restic credential paths.")
            prior = (self.v1.receipt().get("last_verified") or {}).get("snapshot_id")
        if expected_id is None:
            self.host.backup(adapter.JOB, journal["old"]["wrapper_wait"])
        with self.v1.system_lock():
            current_journal, pin, observed = self.verification_state()
            need(activation == observed, "Intake changed during verification. Verify the current activation.")
            reused = self.reused_receipt(current_journal, activation, expected_id)
            if reused:
                return reused
            self.finalized()
            self.check_writer(current_journal, pin)
            receipt = self.v1.receipt()
            need(receipt["status"] == "verified", "The job did not produce a verified System receipt.")
            receipt = receipt.get("last_verified") or {}
            identifier = receipt.get("snapshot_id")
            need(upgrade.RESTIC_ID.fullmatch(identifier or "")
                 and (identifier != prior if expected_id is None else identifier == expected_id),
                 "The job did not produce the exact requested verified System receipt.")
            manifest = receipt["manifest"]
            need(activation["started_us"] <= capture_us(manifest) <= time.time_ns() // 1000
                 and manifest.get("runtime_commit") == activation["runtime_commit"]
                 and manifest.get("archive_uuid") == activation["archive_uuid"]
                 and (previous is None or identifier != previous["snapshot_id"]),
                 "The System receipt does not match this activation epoch, archive or runtime.")
            opt_in = receipt["configuration"]["files"]["opt_in"]["file"]
            need(opt_in is None if not stage else
                 opt_in is not None and opt_in["sha256"] == activation["dropin_sha256"],
                 "The System receipt was captured under a different intake configuration or activation epoch.")
            minimum = current_journal.get("recovery_floor", current_journal["copy"]["audit"])
            checkpoint = exact_recovery(self.restic, receipt, self.p, pin, pin, 2, self.account,
                                        audit_flags=("--prefix-id", minimum["last_sighting_id"]),
                                        activation=activation, monthly=journal.get("monthly", False))
        audit = checkpoint["audit"]
        need(audit["archive_uuid"] == activation["archive_uuid"]
             and audit["last_sighting_id"] >= minimum["last_sighting_id"]
             and audit["prefix_sha256"] == minimum["history_sha256"],
             "The recovered archive does not preserve the previously verified history.")

        with release_lock(), self.v1.system_lock():
            journal, _, observed = self.verification_state()
            need(activation == observed, "Intake changed during verification. Verify the current activation.")
            reused = self.reused_receipt(journal, activation, expected_id)
            if reused:
                return reused
            checkpoint["activation"] = activation
            checkpoint["previous_snapshot"] = previous["snapshot_id"] if previous else None
            journal["checkpoints"][f"stage-{stage}"] = checkpoint
            accepted_chain(journal, stage)
            journal["recovery_floor"] = audit
            self.save(journal, "intake-v2" if stage else "paused-v2")
            return identifier

    def rollback(self):
        """Reverse infrastructure only while the original v1 database remains authoritative."""
        p = self.p
        journal = self.journal()
        need(journal["phase"] != "rolled-back-v1", "The original v1 archive is already active.")
        self.finalized()
        pin = self.candidate(journal)
        self.check_artifacts(journal)
        if journal["phase"] != "rolling-back":
            journal["rollback_origin"] = journal["phase"]
            journal["v1_rollback_authorized"] = False
        self.save(journal, "rolling-back")
        self.quiesce()
        with writer_guard(p, self.account):
            sidecars_clear(p.database)
            database = self.archive_path(journal)
            if journal.get("monthly") and not os.path.lexists(database.parent):
                database = p.database
            observed = runtime(pin, "mountain_service.forecast_archive", "identity", database,
                               account=self.account)
            need(observed["archive_uuid"] == journal["checkpoints"]["v1"]["audit"]["archive_uuid"],
                 "Archive identity is ambiguous. Intake is quiesced and files have been preserved.")
            if observed["schema_version"] == 1:
                origin = journal["rollback_origin"]
                need(origin in ("prepared", "quiescing", "copying", "publishing"),
                     "The journal records a published v2 archive. Preserve the files and recover the v2 history.")
                if origin == "publishing" and not journal["v1_rollback_authorized"]:
                    need(upgrade.digest(p.database) == journal["source_sha256"],
                         "The v1 database differs from the exact pre-publication state.")
                journal["v1_rollback_authorized"] = True
                self.save(journal, "rolling-back")
                old = p.pin_parent / journal["old"]["commit"]
                original = adapter.protected_path(p.original, 0o600).read_bytes()
                script = adapter.patch_script(original, p, old, old.name, journal["old"]["deadline"])
                need(adapter.sha(script) == journal["old_script_sha256"]
                     and adapter.sha(journal["old_writer"].encode()) == journal["old"]["writer_sha256"],
                     "The saved legacy configuration differs from the reviewed v1 installation.")
                upgrade.write_private(p.script, script, mode=0o700)
                upgrade.write_private(p.writer, journal["old_writer"].encode(), mode=0o644)
            else:
                self.check_v2_files(journal)
        if observed["schema_version"] == 2:
            self.start_writer(journal, pin)
            self.stage_zero(journal)
            return
        self.host.command("systemctl", "daemon-reload")
        self.host.start(adapter.WRITER)
        self.host.status(old, p.database, wait=True)
        verify_writer(self.host, p, old)
        upgrade.write_private(p.dropin, journal["baseline_dropin"].encode(), mode=0o644)
        self.host.command("systemctl", "daemon-reload")
        self.host.command("systemctl", "restart", adapter.APP, timeout=65)
        self.v1.check_installed(journal["old"], active=True)
        self.save(journal, "rolled-back-v1")

    def intake(self, stage):
        journal = self.journal()
        need(journal["phase"] in ("checkout-v2", "verified-v2", "intake-v2", "paused-v2", "changing-intake"),
             "Finish the archive cutover before changing v2 intake.")
        self.check_dropin(journal)
        current = journal.get("activation")
        pending = journal.get("pending_activation")
        # An older development journal must first be paused and verified under this policy.
        need(current is not None or stage == 0, "Pause and verify stage 0 under the staged recovery policy.")
        if not pending and current is not None and stage == current["stage"]:
            self.check_activation(journal)
            return
        if pending:
            need(stage <= pending["stage"], "Finish the pending intake transition before advancing.")
        if stage == 0 or (current is not None and stage <= current["stage"]):
            # A fail-safe reduction only touches the drop-in and the collector.
            # A running or failed System job or archive writer cannot block it.
            self.apply_intake(journal, stage)
            return

        need(stage == current["stage"] + 1, "Archive activation stages must advance one at a time.")
        proof = accepted_chain(journal, current["stage"])
        need(proof is not None and proof["activation"] == current,
             f"Stage {current['stage']} requires verified encrypted recovery before advancing.")
        with self.v1.system_lock():
            self.finalized()
            pin = self.candidate(journal)
            self.check_writer(journal, pin)
            if not pending:
                self.check_activation(journal)
            if stage >= 2:
                compatible(self.v1.installation.active_release(), 2, account=self.account)
            staged_runtime(compatible(pin, 2, account=self.account))
            self.apply_intake(journal, stage)

    def apply_intake(self, journal, stage):
        p = self.p
        pending = journal.get("pending_activation")
        if pending is None or pending["stage"] != stage:
            pending = activation_for(journal, stage, uuid.uuid4().hex)
            journal["pending_activation"] = pending
            journal["previous_dropin"] = p.dropin.read_text() if os.path.lexists(p.dropin) else ""
        desired = dropin_for(journal, stage, pending["epoch"])
        need(pending == activation_for(journal, stage, pending["epoch"]),
             "The pending activation does not match the reviewed configuration.")
        journal["target_dropin"] = desired
        self.save(journal, "changing-intake")
        if desired:
            upgrade.write_private(p.dropin, desired.encode(), mode=0o644)
        else:
            p.dropin.unlink(missing_ok=True)
            upgrade.sync_directory(p.dropin.parent)
        self.host.command("systemctl", "daemon-reload")
        self.host.command("systemctl", "restart", adapter.APP, timeout=65)
        verify_collector(self.host, desired)
        if stage == 0:
            self.stage_zero(journal)
            return
        self.v1.health()
        pin = self.candidate(journal)
        observed = runtime(pin, "mountain_service.forecast_archive", "identity", self.archive_path(journal), account=self.account)
        need(observed["schema_version"] == 2 and observed["archive_uuid"] == pending["archive_uuid"],
             "The archive identity changed while applying intake.")
        journal["activation"] = {**pending, "after_id": observed["last_sighting_id"],
                                 "started_us": time.time_ns() // 1000}
        for displaced in range(stage, 4):
            journal["checkpoints"].pop(f"stage-{displaced}", None)
        journal.pop("pending_activation")
        self.save(journal, "intake-v2")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--restic-password-file", type=Path)
    parser.add_argument("--restic-repository-file", type=Path)
    parser.add_argument("--rclone-config", type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("preflight", "prepare"):
        stage = commands.add_parser(name)
        stage.add_argument("--commit", required=True)
        stage.add_argument("--version", required=True)
        stage.add_argument("--checkpoint", required=True)
        stage.add_argument("--max-backup-age-hours", type=int, required=True)
        stage.add_argument("--monthly", action="store_true", help="prepare a direct transition to monthly segments")
    commands.add_parser("cutover")
    verify = commands.add_parser("verify")
    verify.add_argument("--snapshot", help="restore a named existing receipt instead of running the existing job")
    enable = commands.add_parser("intake")
    enable.add_argument("--gfs", action="store_true")
    enable.add_argument("--point-extras", action="store_true")
    commands.add_parser("pause")
    commands.add_parser("rollback")
    commands.add_parser("status")
    args = parser.parse_args()
    os.umask(0o077)

    def interrupted(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    try:
        need(os.geteuid() == os.getegid() == 0, "Use the reviewed migration tool as root:root.")
        paths = adapter.Layout()
        git = upgrade.GitRelease(args.repo)
        v1 = adapter.Adapter(paths, adapter.Host(), git, Path(__file__).with_name(adapter.WRITER))
        restic = upgrade.ResticBackup(None, None, None, None, args.restic_repository_file, args.restic_password_file,
                                args.rclone_config, system_tag=adapter.TAG, operator_uid=git.account.pw_uid)
        utility = Migration(v1, restic, pwd.getpwnam("whitewater-mountain"))
        if args.action == "verify":
            print(utility.verify(args.snapshot))
            return 0
        with v1.installation.lock():
            if args.action in ("preflight", "prepare"):
                need(args.restic_password_file is not None, "Supply the approved existing Restic credential paths.")
            if args.action == "pause":
                utility.intake(0)
            elif args.action == "intake":
                need(not args.point_extras or args.gfs, "Stage 3 requires both GFS and point extras.")
                utility.intake(3 if args.point_extras else 2 if args.gfs else 1)
            elif args.action == "status":
                state = utility.journal()
                print(json.dumps({"phase": state["phase"], "runtime": state["commit"],
                                  "stage": state.get("activation", {}).get("stage"),
                                  "pending_stage": state.get("pending_activation", {}).get("stage"),
                                  "checkpoints": {key: entry["snapshot_id"] for key, entry in
                                                  state["checkpoints"].items()}}, sort_keys=True))
            else:
                with v1.system_lock():
                    if args.action in ("preflight", "prepare"):
                        print(utility.preflight(args.commit, args.version, args.checkpoint, args.max_backup_age_hours,
                                                prepare=args.action == "prepare", monthly=args.monthly))
                    elif args.action == "cutover":
                        utility.cutover()
                    elif args.action == "rollback":
                        utility.rollback()
    except upgrade.UpgradeError as error:
        parser.exit(1, f"{error}\n")
    except (OSError, ValueError, TypeError, KeyError, IndexError, KeyboardInterrupt) as error:
        parser.exit(1, f"Archive migration stopped ({type(error).__name__}). Inspect the private journal.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
