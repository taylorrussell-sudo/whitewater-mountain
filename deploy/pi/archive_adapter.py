"""Install the forecast archive into the reviewed Russell Pi backup structure."""

import argparse
import hashlib
import json
import grp
import os
import pwd
import re
import shlex
import signal
import stat
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

# The operator installs this tool and its sibling helpers from one reviewed tree.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import upgrade

APP = upgrade.APP
WRITER = "whitewater-forecast-archive.service"
JOB = "russell-pi-backup.service"
ALERT = "russell-pi-backup-alert.service"
TAG = "raspberry-pi-system"
ABI = {"application_id": 0x574D4641, "schema_version": 1, "handoff_contract": 1}
LAUNCH = """import os, sys
pin, prepared, published = sys.argv[1:4]
sys.path[0] = pin
del sys.argv[1:4]
from mountain_service import archive_system
if archive_system.__file__ != os.path.join(pin, "mountain_service/archive_system.py"):
    raise RuntimeError("Archive callout did not load from the pin")
main = archive_system.main
if not callable(main):
    raise RuntimeError("Archive callout has no entry point")
# Publishing marks the point after which the shell cannot retry System.
os.rename(prepared, published)
raise SystemExit(main())
"""
ORIGINAL = '    ( cd "$STAGE" && restic backup --tag "$category" "$category" )'
LOCK = '''exec 9>"$LOCK_FILE"

if ! flock -n 9; then
  log "Another backup is already running"
  exit 1
fi'''
LOOP = '''  local category
  local categories=(
    music-assistant
    home-assistant
    russell-calendar
    raspberry-pi-system
  )

  for category in "${categories[@]}"; do
    log "Uploading encrypted snapshot: $category"

''' + ORIGINAL + '''

    log "Encrypted snapshot complete: $category"
  done

  log "All four encrypted snapshots completed"'''


@dataclass(frozen=True)
class Layout:
    app: Path = Path("/opt/whitewater-mountain")
    config: Path = Path("/etc/whitewater-mountain")
    units: Path = Path("/etc/systemd/system")
    script: Path = Path("/usr/local/sbin/russell-pi-backup")
    wrapper: Path = Path("/usr/local/sbin/mountain-upgrade")
    lock: Path = Path("/run/lock/russell-pi-backup.lock")
    state: Path = Path("/var/lib/whitewater-forecast-archive")
    private: Path = Path("/var/lib/whitewater-forecast-system")

    @property
    def writer(self):
        return self.units / WRITER

    @property
    def dropin(self):
        return self.units / (APP + ".d") / "60-forecast-archive.conf"

    @property
    def database(self):
        return self.state / "archive.sqlite"

    @property
    def journal(self):
        return self.private / "adapter.json"

    @property
    def original(self):
        return self.private / "original-system-script"

    @property
    def pin_parent(self):
        return self.app / "archive-releases"


def need(condition, message):
    upgrade.require(condition, message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def protected(path, mode=None, directory=False):
    upgrade.protected(path, private=mode in (0o600, 0o700), directory=directory)
    info = path.lstat()
    need(mode is None or stat.S_IMODE(info.st_mode) == mode, "Unexpected protected path mode.")
    need(path == path.resolve() and (directory or info.st_nlink == 1),
         "Use canonical protected files and directories.")
    return info


def fingerprint(path, mode=None):
    info = protected(path, mode)
    return {"sha256": upgrade.digest(path), "uid": info.st_uid, "gid": info.st_gid,
            "mode": stat.S_IMODE(info.st_mode)}


def anchor(text, pattern, label):
    matches = list(re.finditer(pattern, text, re.M))
    need(len(matches) == 1, f"The installed backup script differs at the {label} anchor.")
    return matches[0]


def patch_script(original, layout, pin, commit, seconds, *, expanded=False, monthly=False):
    text = original.decode("utf-8")
    need("\r" not in text and "\0" not in text, "Unsupported backup script encoding.")
    anchor(text, r"^set -Eeuo pipefail\numask 077$", "shell options")
    anchor(text, rf'^LOCK_FILE="{re.escape(str(layout.lock))}"$', "lock path")
    anchor(text, r'^STAGE=""$', "stage variable")
    lock = anchor(text, r"^" + re.escape(LOCK) + "$", "inherited fd 9")
    randomized = anchor(text, r'^STAGE="\$\(mktemp -d /[^\s"]+/russell-backup-stage\.XXXXXXXX\)"$',
                        "randomized stage")
    anchor(text, r'^stage_system_configuration\(\) \{\n'
           r'  log "Staging Raspberry Pi system configuration"\n\n'
           r'  local target="\$STAGE/raspberry-pi-system"$', "System stage header")
    stage = anchor(text, r"^[ \t]*stage_system_configuration$", "System staging invocation")
    upload = anchor(text, r"^[ \t]*backup_to_drive$", "upload invocation")
    # Accept the shown body or the same body with two spaces of function
    # indentation. Each line must match the reviewed shape byte for byte.
    loop_body = "\n".join(line[2:] for line in LOOP.split("\n"))
    loop = anchor(text, r"^(?:" + re.escape(LOOP) + "|" + re.escape(loop_body) + ")$",
                  "four-category loop")
    need(lock.start() < randomized.start() < stage.start() < upload.start(),
         "The backup locking and staging order differs from the reviewed structure.")

    def quote(path):
        return shlex.quote(str(path))

    # The normal category path and credentials retain the caller's cwd and
    # environment. Load the pinned callout before publishing the configuration.
    launch = "@ARCHIVE_LAUNCH@"
    if monthly and not expanded:
        raise ValueError("The monthly layout requires the expanded runtime.")
    database = layout.state / "monthly" / "forecast-archive.catalog.json" if monthly else layout.database
    schema_flag = (" --schema 2" if expanded else "") + (" --layout monthly" if monthly else "")
    block = f'''    if [[ "$category" == {TAG} ]]; then
      (
        cd "$STAGE"
        archive_boot="$(systemctl is-enabled {WRITER} 2>/dev/null || :)"
        archive_flags=()
        if [[ "$archive_boot" == enabled ]]; then
          archive_flags=(--writer-at-boot)
        fi
        if [[ "$archive_boot" == enabled || "$archive_boot" == disabled ]] &&
           [[ "$(type -t restic)" == file ]] &&
           [[ -r {quote(pin / "mountain_service/archive_system.py")} ]] &&
           ( cd {quote(pin)} &&
             /usr/bin/timeout --kill-after=2s 15s /usr/bin/python3 -EsB -m mountain_service.archive_install record \\
               "$STAGE/.mountain-archive" --commit {commit}{schema_flag} \\
               --writer {quote(layout.writer)} --opt-in {quote(layout.dropin)} \\
               --system-job {quote(layout.script)} "${{archive_flags[@]}}" ) &&
           [[ ! -e "$STAGE/$category/mountain-archive" && ! -L "$STAGE/$category/mountain-archive" ]]
        then
          archive_rc=0
          /usr/bin/python3 -EsB -c {launch} {quote(pin)} \\
            "$STAGE/.mountain-archive" "$STAGE/$category/mountain-archive" \\
            --relative-system-root --configuration-root "$STAGE/$category" \\
            --source {quote(database)} --scratch {quote(layout.private)} \\
            --lock "$LOCK_FILE" --lock-fd 9 --timeout {seconds} --tag "$category" --restic "$(command -v restic)" \\
            -- --tag "$category" "$category" || archive_rc=$?
          if [[ -d "$STAGE/$category/mountain-archive" ]]; then
            exit "$archive_rc"
          fi
        fi
        restic backup --tag "$category" "$category"
        log "Forecast archive preparation failed; base System snapshot completed"
        exit 3
      )
    else
{ORIGINAL}
    fi'''
    upload_line = ORIGINAL if loop.group() == LOOP else ORIGINAL[2:]
    if upload_line != ORIGINAL:
        block = "\n".join(line[2:] for line in block.split("\n"))
    block = block.replace(launch, quote(LAUNCH))
    offset = len(text[:loop.start() + loop.group().index(upload_line)].encode("utf-8"))
    return original[:offset] + block.encode("utf-8") + original[offset + len(upload_line):]


class Host(upgrade.Services):
    def command(self, *args, timeout=30):
        return upgrade.run(args, timeout=timeout)

    def show_value(self, unit, prop):
        return self.show(unit, prop).strip().partition("=")[2]

    def enabled(self, unit):
        return self.show_value(unit, "UnitFileState") == "enabled"

    def check_backup(self):
        self.backup_idle(JOB)
        timers = [name for name in self.show_value(JOB, "TriggeredBy").split() if name.endswith(".timer")]
        need(self.show_value(JOB, "TimeoutStartUSec") == "30min"
             and self.show_value(JOB, "OnFailure").split() == [ALERT]
             and any(self.enabled(timer) and self.state(timer) == "active" for timer in timers),
             "The existing backup timeout, timer or failure notification differs from the reviewed setup.")

    def environment(self, expected):
        pid = self.show_value(APP, "MainPID")
        need(pid.isdecimal() and int(pid) > 0, "The dashboard process is unavailable.")
        key = b"MOUNTAIN_FORECAST_ARCHIVE_SOCKET="
        actual = [item[len(key):] for item in (Path("/proc") / pid / "environ").read_bytes().split(b"\0")
                  if item.startswith(key)]
        need(actual == [os.fsencode(expected)] if expected else not any(actual),
             "Dashboard archive opt-in does not match the intended state.")

    def status(self, pin, database, *, wait):
        account = pwd.getpwnam("whitewater-mountain")
        group = grp.getgrnam("whitewater-mountain")
        need(account.pw_gid == group.gr_gid, "Archive account and group do not match.")
        for attempt in range(11 if wait else 1):
            try:
                result = upgrade.run([sys.executable, "-EsB", "-m", "mountain_service.forecast_archive",
                                      "status", str(database)], account=account, cwd=pin, timeout=3)
                return json.loads(result)
            except upgrade.UpgradeError:
                if not wait or attempt == 10:
                    raise upgrade.UpgradeError("Forecast archive writer is not ready.") from None
                time.sleep(1)


class Adapter:
    def __init__(self, layout, host, git, template):
        self.paths = layout
        self.host = host
        self.git = git
        self.template = template
        self.installation = upgrade.Installation(layout.app, layout.config, layout.units, host)

    def system_lock(self):
        info = protected(self.paths.lock, 0o600)
        need(info.st_gid == os.getegid(), "Unexpected System lock group.")
        return upgrade.system_backup_lock(self.paths.lock, self.git.account.pw_uid)

    def script(self):
        info = protected(self.paths.script, 0o700)
        need(info.st_gid == os.getegid() and info.st_size <= 1024**2, "Unexpected backup script group or size.")
        return self.paths.script.read_bytes()

    def inspect(self):
        original = self.script()
        patch_script(original, self.paths, Path("/unused"), "0" * 40, 300)
        self.host.check_backup()
        release = self.installation.active_release()
        final = upgrade.read_json(self.paths.app / ".last-finalized.json")
        need(not os.path.lexists(self.installation.pending) and final["release"]["target"] == str(release),
             "Finish pending application work and verify its finalized recovery first.")
        return {"script_sha256": sha(original), "wrapper_sha256": fingerprint(self.paths.wrapper)["sha256"],
                "app_sha": final["release"]["commit"], "finalized_snapshot": final["restic"]["snapshot_id"]}

    def compatible(self, directory, version=None, *, account=None):
        command = [sys.executable, "-EsB", "-m", "mountain_service.forecast_archive", "compatibility"]
        data = json.loads(upgrade.run(command, timeout=10, cwd=directory, account=account))
        need(all(data.get(key) == value for key, value in ABI.items())
             and (version is None or data.get("runtime_version") == version),
             "The runtime version, archive schema or handoff contract is incompatible.")

    def prepare(self, plan, *, install):
        p = self.paths
        observed = self.inspect()
        need(all(observed[key] == plan[key] for key in ("script_sha256", "wrapper_sha256")),
             "The installed script or permanent wrapper differs from the reviewed digest.")
        need(upgrade.SHA.fullmatch(plan["commit"]) and upgrade.RESTIC_ID.fullmatch(plan["checkpoint"]),
             "Provide full approved Git and verified Restic snapshot IDs.")
        need(0 < plan["reserve"] < plan["wrapper_wait"] and 1 <= plan["deadline"] <= 3600
             and plan["deadline"] + plan["reserve"] <= min(1800, plan["wrapper_wait"]),
             "The archive deadline and measured outer work do not fit both existing timeouts.")
        need(all(not os.path.lexists(path) for path in (p.journal, p.writer, p.dropin, p.database)),
             "Archive files or an installation journal already exist. Inspect or roll back before proceeding.")
        need(self.host.show_value(WRITER, "LoadState") == "not-found",
             "A writer unit already exists in the systemd search path.")
        self.host.environment(None)
        self.compatible(self.installation.active_release(), account=self.git.account)
        pin = p.pin_parent / plan["commit"]
        need(not os.path.lexists(pin), "The desired pin directory is already present.")
        writer = self.template.read_bytes()
        need(writer.count(b"@APPROVED_ARCHIVE_SHA@") == 1, "Unexpected writer unit template.")
        writer = writer.replace(b"/opt/whitewater-mountain/archive-releases/@APPROVED_ARCHIVE_SHA@",
                                os.fsencode(pin))
        need(b"@APPROVED_ARCHIVE_SHA@" not in writer, "The writer pin could not be rendered.")
        original = self.script()
        patched = patch_script(original, p, pin, plan["commit"], plan["deadline"])
        dropin = f"[Service]\nEnvironment=MOUNTAIN_FORECAST_ARCHIVE_SOCKET={p.state / 'ingest.sock'}\n".encode()
        with TemporaryDirectory(prefix=".archive-review-", dir=p.app) as staging:
            root = Path(staging)
            root.chmod(0o755)
            runtime = root / "runtime"
            self.git.stage(plan["commit"], plan["version"], runtime)
            self.compatible(runtime, plan["version"], account=self.git.account)
            help_text = upgrade.run([sys.executable, "-EsB", "-m", "mountain_service.archive_system", "--help"],
                                    cwd=runtime, account=self.git.account, timeout=10)
            need(b"--relative-system-root" in help_text, "The pinned runtime lacks the mixed-layout System adapter.")
            script = root / "backup"
            script.write_bytes(patched)
            unit = root / WRITER
            unit.write_bytes(writer)
            self.host.command("/bin/bash", "-n", str(script))
            self.host.command("systemd-analyze", "verify", str(unit))
            if not install:
                print("Preflight passed. No services or backup script changed.")
                return

            prepare_directory(p.pin_parent, 0o755)
            prepare_directory(p.private, 0o700)
            upgrade.write_private(p.original, original)
            runtime_tree = upgrade.file_tree(runtime)
            journal = {**plan, "phase": "installing", "pin_tree_sha256": tree_digest(runtime_tree),
                       "patched_sha256": sha(patched), "writer_sha256": sha(writer), "dropin_sha256": sha(dropin)}
            upgrade.write_json(p.journal, journal)
            os.rename(runtime, pin)
            upgrade.sync_directory(p.pin_parent)
            upgrade.write_private(p.writer, writer, mode=0o644)
            upgrade.write_private(p.script, patched, mode=0o700)
            self.host.command("systemctl", "daemon-reload")
            self.host.start(WRITER)
            self.host.status(pin, p.database, wait=True)
            need(self.host.show_value(WRITER, "UnitFileState") == "disabled", "The writer unexpectedly starts at boot.")
            self.save(journal, "installed")
            print("Writer installed and running with dashboard handoff off and writer boot disabled.")

    def save(self, journal, phase):
        journal["phase"] = phase
        upgrade.write_json(self.paths.journal, journal)

    def journal(self):
        protected(self.paths.private, 0o700, directory=True)
        return upgrade.read_json(protected_path(self.paths.journal, 0o600))

    def check_installed(self, journal, *, active):
        p = self.paths
        pin = p.pin_parent / journal["commit"]
        need(not os.path.lexists(self.installation.pending), "An application upgrade is pending.")
        need(sha(self.script()) == journal["patched_sha256"]
             and fingerprint(p.wrapper)["sha256"] == journal["wrapper_sha256"]
             and fingerprint(p.writer, 0o644)["sha256"] == journal["writer_sha256"],
             "An installed archive file or the permanent wrapper has changed.")
        need(tree_digest(upgrade.file_tree(pin)) == journal["pin_tree_sha256"],
             "The installed archive runtime differs from its verified Git tree.")
        need(self.host.show_value(WRITER, "UnitFileState") == ("enabled" if active else "disabled")
             and self.host.state(WRITER) == "active",
             "Writer service or boot policy differs from the verified milestone.")
        if active:
            need(fingerprint(p.dropin, 0o644)["sha256"] == journal["dropin_sha256"],
                 "The installed application opt-in has changed.")
        else:
            need(not os.path.lexists(p.dropin), "The application opt-in must be absent.")
        self.host.environment(p.state / "ingest.sock" if active else None)
        self.compatible(self.installation.active_release(), account=self.git.account)
        return pin

    def health(self):
        port, _ = self.installation.settings()
        self.host.healthy(APP, f"http://127.0.0.1:{port}", self.installation.active_release())

    def activate(self):
        p = self.paths
        journal = self.journal()
        need(journal["phase"] == "empty-verified", "Verify the empty encrypted archive before activating.")
        self.check_installed(journal, active=False)
        self.save(journal, "activating")
        if not os.path.lexists(p.dropin.parent):
            prepare_directory(p.dropin.parent, 0o755)
        protected(p.dropin.parent, directory=True)
        dropin = f"[Service]\nEnvironment=MOUNTAIN_FORECAST_ARCHIVE_SOCKET={p.state / 'ingest.sock'}\n".encode()
        upgrade.write_private(p.dropin, dropin, mode=0o644)
        self.host.command("systemctl", "enable", WRITER)
        self.host.command("systemctl", "daemon-reload")
        self.host.command("systemctl", "restart", APP, timeout=65)
        self.health()
        self.check_installed(journal, active=True)
        self.save(journal, "active")
        print("Handoff enabled. Wait for naturally due IFS and HRDPS captures before verify active.")

    def receipt(self):
        status = self.paths.private / "backup-status.json"
        if not status.exists():
            return {}
        return upgrade.read_json(protected_path(status, 0o600))

    def verify(self, milestone):
        p = self.paths
        active = milestone == "active"
        with self.system_lock():
            journal = self.journal()
            expected_phase = "active" if active else "installed"
            need(journal["phase"] == expected_phase, "The installation is not at that verification milestone.")
            pin = self.check_installed(journal, active=active)
            state = self.host.status(pin, p.database, wait=False)
            if active:
                need(all(state["sources"].get(key, {}).get("captures", 0) > 0 for key in ("ifs", "hrdps")),
                     "Wait for the existing collector to archive both IFS and HRDPS.")
            before = self.receipt().get("last_verified") or {}
            self.host.check_backup()
        # Keep the release lock held, and let the existing job acquire its own fd 9.
        self.host.backup(JOB, journal["wrapper_wait"])
        with self.system_lock():
            self.check_installed(journal, active=active)
            status = self.receipt()
            evidence = status.get("last_verified") or {}
            need(status.get("status") == "verified" and upgrade.RESTIC_ID.fullmatch(evidence.get("snapshot_id", ""))
                 and evidence["snapshot_id"] != before.get("snapshot_id"),
                 "The System job did not produce new verified archive evidence.")
            config = evidence["configuration"]
            entries = config["files"]
            exact = {"writer": fingerprint(p.writer), "system_job": fingerprint(p.script),
                     "opt_in": fingerprint(p.dropin) if active else None}
            need(config["path"] == f"/{TAG}/mountain-archive"
                 and config["runtime"]["commit"] == journal["commit"] and config["runtime"]["path"] == str(pin)
                 and config["writer_at_boot"] == active
                 and all(entries[k]["file"] == value for k, value in exact.items()),
                 "The restored System configuration differs from this milestone.")
            manifest = evidence["manifest"]
            sources = manifest["source_watermarks"]
            if active:
                need(manifest["archive_uuid"] == journal["empty_receipt"]["manifest"]["archive_uuid"]
                     and all(sources.get(key, {}).get("captures", 0) > 0 for key in ("ifs", "hrdps")),
                     "The activated snapshot must contain both sources in the verified archive.")
            else:
                need(sources == {}, "The initial encrypted archive snapshot must be empty.")
            journal[milestone + "_receipt"] = evidence
            self.save(journal, milestone + "-verified")
            print(f"Verified {milestone} System snapshot {evidence['snapshot_id']}.")

    def rollback(self):
        p = self.paths
        journal = self.journal()
        need(journal["phase"] != "rolled-back", "This installation is already rolled back.")
        need(not os.path.lexists(self.installation.pending), "Resolve pending application activation before rollback.")
        original = protected_path(p.original, 0o600).read_bytes()
        script_sha = sha(self.script())
        need(sha(original) == journal["script_sha256"]
             and script_sha in {journal["script_sha256"], journal["patched_sha256"]},
             "Backup script or rollback copy has drifted. Preserve and review the files.")
        for path, key in ((p.writer, "writer_sha256"), (p.dropin, "dropin_sha256")):
            if os.path.lexists(path):
                need(fingerprint(path, 0o644)["sha256"] == journal[key],
                     "An archive unit or drop-in has drifted. Preserve and review the file.")
        restart = journal["phase"] in {"activating", "active", "active-verified", "rollback-app"}
        self.save(journal, "rollback-app" if restart else "rollback")
        self.host.backup_idle(JOB)
        with TemporaryDirectory(dir=p.private) as temp:
            staged = Path(temp) / "original"
            staged.write_bytes(original)
            self.host.command("/bin/bash", "-n", str(staged))
        if script_sha != journal["script_sha256"]:
            upgrade.write_private(p.script, original, mode=0o700)
        if os.path.lexists(p.dropin):
            p.dropin.unlink()
            upgrade.sync_directory(p.dropin.parent)
        if os.path.lexists(p.writer):
            # An interrupted install may have published the unit before reload.
            self.host.command("systemctl", "daemon-reload")
            self.host.command("systemctl", "disable", "--now", WRITER)
            p.writer.unlink()
            upgrade.sync_directory(p.units)
        self.host.command("systemctl", "daemon-reload")
        if restart:
            self.host.command("systemctl", "restart", APP, timeout=65)
            self.health()
            self.host.environment(None)
        self.save(journal, "rolled-back")
        print("Original backup script restored. Archive pin, data and verified snapshots retained.")


def prepare_directory(path, mode):
    try:
        path.mkdir(mode)
    except FileExistsError:
        pass
    else:
        path.chmod(mode)
        upgrade.sync_directory(path.parent)
    protected(path, mode, directory=True)


def tree_digest(tree):
    return sha(json.dumps(tree, sort_keys=True).encode())


def protected_path(path, mode):
    protected(path, mode)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="trusted operator-owned Git checkout")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("inspect")
    for action in ("preflight", "install"):
        cmd = commands.add_parser(action)
        for flag in ("script-sha256", "wrapper-sha256", "commit", "version", "checkpoint"):
            cmd.add_argument("--" + flag, required=True)
        for flag in ("deadline", "wrapper-wait", "reserve"):
            cmd.add_argument("--" + flag, type=int, required=True)
    commands.add_parser("activate")
    commands.add_parser("verify").add_argument("milestone", choices=("empty", "active"))
    commands.add_parser("rollback")
    args = parser.parse_args()
    os.umask(0o077)

    def interrupted(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    try:
        need(os.geteuid() == os.getegid() == 0,
             "Run the reviewed adapter as root:root on the approved installation.")
        adapter = Adapter(Layout(), Host(), upgrade.GitRelease(args.repo),
                          Path(__file__).with_name(WRITER))
        with adapter.installation.lock():
            if args.action == "verify":
                adapter.verify(args.milestone)
            else:
                with adapter.system_lock():
                    if args.action == "inspect":
                        if os.path.lexists(adapter.paths.journal):
                            journal = adapter.journal()
                            report = {key: journal[key] for key in ("phase", "commit", "checkpoint")}
                            report["script_sha256"] = sha(adapter.script())
                            for milestone in ("empty", "active"):
                                receipt = journal.get(milestone + "_receipt")
                                if receipt:
                                    report[milestone + "_snapshot"] = receipt["snapshot_id"]
                        else:
                            report = adapter.inspect()
                        print(json.dumps(report, sort_keys=True))
                    elif args.action in {"preflight", "install"}:
                        plan = {key: value for key, value in vars(args).items() if key not in {"repo", "action"}}
                        adapter.prepare(plan, install=args.action == "install")
                    elif args.action == "activate":
                        adapter.activate()
                    else:
                        adapter.rollback()
    except upgrade.UpgradeError as exc:
        print(exc, file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, KeyboardInterrupt) as exc:
        print(f"Archive adapter stopped ({type(exc).__name__}). Check the private journal before retrying.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
