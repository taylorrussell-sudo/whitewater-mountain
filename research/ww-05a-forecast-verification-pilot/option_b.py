"""Single-use, digest-gated System recovery. No CLI for paths, IDs, programs or secrets."""
from contextlib import contextmanager, ExitStack
from datetime import datetime, timezone
import fcntl
import grp
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import resource
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import uuid

APP = Path("/opt/whitewater-mountain")
STATE = Path("/var/lib/whitewater-forecast-system")
ARCHIVE = Path("/var/lib/whitewater-forecast-archive")  # snapshot namespace ONLY
SYSTEM_LOCK = Path("/run/lock/russell-pi-backup.lock")
WRAPPER = Path("/usr/local/sbin/mountain-upgrade")
UNITS = Path("/etc/systemd/system")
JOB = "russell-pi-backup.service"
CONFIG = {"writer": (UNITS/"whitewater-forecast-archive.service", 0o644, "writer_sha256"),
          "opt_in": (UNITS/"whitewater-mountain.service.d/60-forecast-archive.conf", 0o644, "dropin_sha256"),
          "system_job": (Path("/usr/local/sbin/russell-pi-backup"), 0o700, "patched_sha256")}
BASE = "d114cfc567e660edf4edf35c2a7982280dad5a2c"
PIN = "6f99edd726585a3a8de4254bbc2ab0b97497cb21"
WRITER_TREE = "afe83a6305012e3243a9c82caa6606516f1466a5f70806e0956db85daa695911"
APP_TREE = "cfe994ddf69be790a93c6de36bd6a54e54c6b2dcbf787948e360763b48437927"
UPGRADE = "ccc2478ab948257b04c46f5eee4fc650b670f1029ee6305cf98d8beccc2a33af"
TAG = "raspberry-pi-system"
DB, META = "forecast-archive.sqlite", "forecast-archive.json"
RESTIC = "/usr/bin/restic"
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "TZ": "UTC"}
MIB = 1024**2
ROOT = (0, 0)
ANALYST = (65534, 65534)
FULL = re.compile("[0-9a-f]{64}")
END = 0


class Stop(Exception):
    pass


def need(condition, label="evidence"):
    if not condition:
        raise Stop(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def native(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()


def parse(data):
    def unique(items):
        need(len(dict(items)) == len(items))
        return dict(items)
    return json.loads(data, object_pairs_hook=unique)


def node(path, mode=None, directory=False, ids=ROOT, limit=MIB):
    s = path.lstat()
    need((stat.S_ISDIR(s.st_mode) if directory else
          stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= limit)
         and (s.st_uid, s.st_gid) == ids and
         (stat.S_IMODE(s.st_mode) == mode if mode else not s.st_mode & 0o7022), "permissions")
    return s


def protected(path, mode=None, limit=MIB):
    need(path.is_absolute() and ".." not in path.parts, "path")
    for p in reversed(path.parents):
        node(p, directory=True)
    node(path, mode, limit=limit)
    return path.read_bytes()


def tree(path):
    node(path, directory=True)
    entries = {}
    for index, p in enumerate(path.rglob("*")):
        need(index < 256, "tree_size")
        if stat.S_ISDIR(p.lstat().st_mode):
            node(p, directory=True)
        else:
            data = protected(p, limit=8*MIB)
            entries[p.relative_to(path).as_posix()] = (digest(data), stat.S_IMODE(p.stat().st_mode))
    return digest(json.dumps(entries, sort_keys=True).encode())


def configuration(files):
    runtime = APP/"archive-releases"/PIN
    record = dict(runtime=dict(commit=PIN, version="0.5.1", path=str(runtime),
                               application_id=0x574D4641, schema_version=1, handoff_contract=1),
                  files=files, writer_at_boot=True)
    return dict(record, path="/"+TAG+"/mountain-archive", record_sha256=digest(native(dict(record, format=1))))


def installation(journal, final):
    release = APP/"releases"/("v0.6.0-" + BASE[:12])
    runtime = APP/"archive-releases"/PIN
    link = APP/"current"
    need(journal["phase"] == "active-verified" and journal["commit"] == PIN
         and journal["version"] == "0.5.1" and journal["pin_tree_sha256"] == WRITER_TREE
         and final["release"] == dict(repository="https://github.com/taylorrussell-sudo/whitewater-mountain",
                                      commit=BASE, target=str(release), version="0.6.0")
         and link.is_symlink() and link.lstat().st_uid == ROOT[0] and link.resolve(strict=True) == release
         and tree(runtime) == WRITER_TREE and tree(release) == APP_TREE, "installation_pin")
    proof = final["restic"]
    need(FULL.fullmatch(proof["repository_id"]) and FULL.fullmatch(proof["snapshot_id"]))
    files = {}
    for key, (p, mode, label) in CONFIG.items():
        content = protected(p, mode)
        if key != "system_job":
            need(digest(content) == journal[label], "installation_files")
        files[key] = dict(installed_path=str(p), file=dict(sha256=digest(content), mode=mode, uid=0, gid=0))
        if key == "system_job":
            script = content.decode()
    wrapper = protected(WRAPPER)
    need(digest(wrapper) == journal["wrapper_sha256"], "wrapper_pin")
    # The System job is independently bound in local() before any script-derived path is used.
    return configuration(files), proof["repository_id"], wrapper.decode(), script


def instant(t):
    date = datetime.fromisoformat(t.replace("Z", "+00:00"))
    need(date.tzinfo is not None)
    return date


def select(status, journal, config, ids):
    need(status["status"] == "verified", "deferred_backup_state")
    receipt = status.get("last_verified")
    need(receipt and FULL.fullmatch(receipt["snapshot_id"]), "missing_receipt")
    active = journal["active_receipt"]
    m = receipt["manifest"]
    first = active["manifest"]
    need(str(uuid.UUID(m["archive_uuid"])) == m["archive_uuid"] == first["archive_uuid"]
         == journal["empty_receipt"]["manifest"]["archive_uuid"]
         and not journal["empty_receipt"]["manifest"]["source_watermarks"]
         and set(m) == {"archive_uuid", "sha256", "application_id", "schema_version",
                        "captured_at", "source_watermarks"}
         and FULL.fullmatch(m["sha256"]) and m["application_id"] == 0x574D4641
         and m["schema_version"] == 1 and type(m["schema_version"]) is int
         and type(m["application_id"]) is int, "archive_identity")
    # Only the installed job's byte digest and the derived record digest may differ.
    original = journal.get("patched_sha256")
    need(isinstance(original, str) and FULL.fullmatch(original), "historical_fingerprint")
    historical = parse(native(config["files"]))
    historical["system_job"]["file"]["sha256"] = original
    need(native(active["configuration"]) == native(configuration(historical))
         and (active["archive_uid"], active["archive_gid"]) == ids, "historical_fingerprint")
    need(native(receipt["configuration"]) == native(config)
         and (receipt["archive_uid"], receipt["archive_gid"]) == ids, "current_configuration")
    at, checked = instant(m["captured_at"]), instant(status["checked_at"])
    need(instant(first["captured_at"]) <= at <= checked <= datetime.now(timezone.utc)
         and at.utcoffset().total_seconds() == 0 and 2026 <= at.year <= 2035, "clock")
    water = m["source_watermarks"]
    need(set(water) == {"ifs", "hrdps"} and sum(w["captures"] for w in water.values()) <= 3000, "history")
    for key, w in water.items():
        a = first["source_watermarks"][key]
        need(set(w) == {"captures", "first_retrieved_us", "last_retrieved_us", "last_write_us", "cadence_gaps"}
             and all(type(v) is int for v in w.values()) and 2 <= w["captures"] <= 3000
             and 0 < w["first_retrieved_us"] <= w["last_retrieved_us"] <= at.timestamp()*1e6
             and 0 < w["last_write_us"] <= at.timestamp()*1e6 and 0 <= w["cadence_gaps"] < w["captures"]
             and a["captures"] > 0 and w["first_retrieved_us"] <= a["first_retrieved_us"]
             and all(w[k] >= a[k] for k in ("captures", "last_retrieved_us", "last_write_us", "cadence_gaps")),
             "history")
    paths = receipt["paths"]
    folder = Path(paths[0]).parent
    need(folder.parent == ARCHIVE and re.fullmatch(r"\.system-archive-[a-z0-9_-]{8}", folder.name)
         and sorted(paths) == sorted(str(folder/name) for name in (DB, META)), "source_paths")
    expected = native(m)
    return dict(sid=receipt["snapshot_id"], folder=folder, ids=ids, expected=expected,
                evidence=(digest(expected)+"\n"+first["archive_uuid"]+"\n").encode(),
                sha=m["sha256"], at=at, checked=checked)


def credentials(wrapper, script):
    # Literal private paths from already fingerprinted scripts only. No shell evaluation.
    values, issues = {}, []
    wrapper = "\n".join(line.split("#", 1)[0] for line in wrapper.splitlines())
    for name, flag, aliases in (
            ("operator", None, ("TRUSTED_UPGRADER", "UPGRADER", "UPGRADE_PY")),
            ("repository", "restic-repository-file", ("RESTIC_REPOSITORY_FILE",)),
            ("password", "restic-password-file", ("RESTIC_PASSWORD_FILE",)),
            ("rclone.conf", "rclone-config", ("RCLONE_CONFIG", "RCLONE_CONFIG_FILE"))):
        parts = [r"^\s*(?:(?:export|readonly) )?(?:"+"|".join(aliases)+")="]
        if flag:
            parts.append(r"(?:^|\s)--"+flag+r"(?:=|\s+)")
        else:
            parts.append(r"(?:^|\s)/usr/bin/python3\s+(?:-[A-Za-z]+\s+)*")
        pattern = r"(?:"+"|".join(parts)+r""")["']?(/[a-zA-Z0-9_./+-]+)["']?(?=\s|$)"""
        candidates = set(re.findall(pattern, wrapper if not flag else wrapper+"\n"+script, re.M))
        label = name.split(".")[0]
        if len(candidates) != 1:
            issues.append(("missing_" if not candidates else "ambiguous_") + label)
            continue
        p = Path(candidates.pop())
        need(ARCHIVE not in p.parents and STATE not in p.parents, "local_binding_path")
        try:
            data = protected(p, None if not flag else 0o600)
        except (Stop, OSError):
            issues.append("access_" + label)
            continue
        if not flag:
            need(digest(data) == UPGRADE, "operator_pin")
        else:
            need(data, "empty_credential")
            values[name] = data
    match = re.findall(r'(?m)^STAGE="\$\(mktemp -d (/[^\s"]+)/russell-backup-stage\.XXXXXXXX\)"$', script)
    if len(match) != 1 or ".." in Path(match[0]).parts:
        issues.append("stage")
    need(not issues, "local_binding_" + "_".join(issues))
    need(re.fullmatch(rb"rclone:[^\s]+", values["repository"].strip())
         and b"RCLONE_ENCRYPT_V" not in values["rclone.conf"], "local_binding_backend")
    return values, match[0]


def guard():
    # WD-00 qualification.enroll writes this exact drop-in. No root argument or discovery scan.
    path = UNITS/(JOB+".d")/"wd00.conf"
    try:
        path.lstat()
    except FileNotFoundError:
        return None
    raw = protected(path, 0o644)
    match = re.fullmatch(rb"\[Service\]\nExecStart=\nExecStart=(/[a-zA-Z0-9_./+-]+)/program/wd00\.py"
                         rb" --root \1 --socket (/[a-zA-Z0-9_./+-]+) guard backup\n", raw)
    need(match, "unsupported_guard")
    root = Path(match[1].decode())
    need(str(root) == match[1].decode() and root != Path("/") and ".." not in root.parts
         and ARCHIVE not in (root, *root.parents), "unsupported_guard")
    node(root, 0o700, True)
    need(protected(root/"backup.conf", 0o600) == raw, "guard_mismatch")
    return root, raw.decode().split("ExecStart=")[-1].strip()


def deployment(binding, job_hash, timer, status):
    """Require an independent, already recovered WD-00 deployment for the current job."""
    root, _ = binding

    def record(name):
        raw = protected(root/name, 0o600, limit=2*MIB)
        data = parse(raw)
        # WD-00 artifacts.atomic_json uses Python's default separators, unlike Mountain.
        need(raw == (json.dumps(data, sort_keys=True, allow_nan=False)+"\n").encode(), "deployment_encoding")
        return data, digest(raw)

    site, fingerprint = record("site.json")
    proof, _ = record("system-proof.json")
    program, _ = record("program/revision.json")
    need(proof["site"] == fingerprint and FULL.fullmatch(proof["snapshot"])
         and FULL.fullmatch(proof["system"]) and proof["revision"] == program["revision"]
         and re.fullmatch("[0-9a-f]{40}", proof["revision"]), "stale_deployment_proof")
    job = str(CONFIG["system_job"][0])
    inputs = site["recovery_inputs"]
    need(site["backup_unit"] == JOB and site["backup_timer"] == timer
         and site["dropin"] == str(UNITS/(JOB+".d")/"wd00.conf")
         and site["shared_lock"] == str(SYSTEM_LOCK)
         and isinstance(inputs, list) and inputs.count(job) == 1 and len(set(inputs)) == len(inputs)
         and isinstance(site["backup_argv"], list) and site["backup_argv"].count(job) == 1
         and site["backup_inputs"].get(job) == job_hash, "current_script_binding")
    directory = root/"program"
    node(directory, 0o700, True)
    modules = program["files"]
    need("wd00.py" in modules and len(modules) <= 128
         and {p.name for p in directory.iterdir()} == set(modules) | {"revision.json"}, "guard_program")
    for name, expected in modules.items():
        need(re.fullmatch(r"[a-z][a-z0-9_]*\.py", name)
             and digest(protected(directory/name, 0o700 if name == "wd00.py" else 0o600)) == expected,
             "guard_program")
    latest, _ = record("backup-receipt.json")
    state = [None, None]
    try:
        (root/"transaction.json").lstat()
    except FileNotFoundError:
        pass
    else:
        txn, _ = record("transaction.json")
        need(txn["phase"] in ("accepted", "rolled_back"), "deferred_transaction")
        state = [txn["plan"]["run"], txn["phase"]]
        need(native(txn["plan"]["deployment"]) == native(site) and txn["backup"] == latest,
             "deployment_transaction")
    need(proof["transaction"] == state, "stale_deployment_proof")
    # Proof qualifies the deployment. Its snapshot may predate later guarded backups.
    r = status["last_verified"]
    need(FULL.fullmatch(latest["system"]) and
         (proof["snapshot"] != r["snapshot_id"] or proof["system"] == latest["system"])
         and 0 < latest["started"] <= instant(r["manifest"]["captured_at"]).timestamp()
         <= instant(status["checked_at"]).timestamp() <= latest["ended"] <= time.time(),
         "stale_guarded_receipt")


@contextmanager
def locked():
    with ExitStack() as scope:
        binding = guard()
        locks = [APP/".upgrade.lock"]
        if binding:
            locks.append(binding[0]/"lock")
        for p in (*locks, SYSTEM_LOCK):
            for parent in reversed(p.parents):
                if parent == Path("/run/lock") and parent.lstat().st_mode & stat.S_ISVTX:
                    node(parent, stat.S_IMODE(parent.lstat().st_mode), directory=True)
                else:
                    node(parent, directory=True)
            st = node(p, 0o600)
            fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            scope.callback(os.close, fd)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Stop("deferred_busy") from None
            need(os.path.samestat(st, os.fstat(fd)) and os.path.samestat(st, node(p, 0o600)), "lock")
        need(not os.path.lexists(APP/".pending-upgrade.json"), "deferred_upgrade")
        need(guard() == binding, "guard_mismatch")
        yield fd, binding


def schedule(binding=None):
    def read(*args):
        return subprocess.check_output(args, env=ENV, stdin=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, timeout=4).decode().strip()

    def props(unit, keys):
        data = read("/usr/bin/systemctl", "show", "--no-pager", "-p", keys, unit)
        return dict(s.split("=", 1) for s in data.splitlines())

    state = props(JOB, "ActiveState,Result,Job,TriggeredBy,ExecStart,NeedDaemonReload")
    timers = state["TriggeredBy"].split()
    need(state["ActiveState"] == "inactive" and state["Result"] == "success" and not state.get("Job")
         and len(timers) == 1 and re.fullmatch(r"[A-Za-z0-9-]+\.timer", timers[0]), "deferred_service")
    timer = timers[0]
    raw = state.get("ExecStart", "")
    commands = re.findall(r"argv\[\]=(.*?) ;", raw)
    expected = binding[1] if binding else str(CONFIG["system_job"][0])
    need(commands == [expected] and re.findall(r"\bpath=(.*?) ;", raw) == [expected.split()[0]]
         and "ignore_errors=no" in raw and state.get("NeedDaemonReload") == "no",
         "unsupported_guard")
    state = props(timer, "ActiveState,UnitFileState,SubState")
    need(state == dict(ActiveState="active", UnitFileState="enabled", SubState="waiting"), "deferred_timer")
    unit = timer.replace("-", "_2d").replace(".", "_2e")
    delays = []
    for suffix, clock in (("Realtime", time.time), ("Monotonic", time.monotonic)):
        raw = read("/usr/bin/busctl", "--system", "get-property", "org.freedesktop.systemd1",
                   "/org/freedesktop/systemd1/unit/"+unit, "org.freedesktop.systemd1.Timer",
                   "NextElapseUSec"+suffix)
        need(re.fullmatch("t [0-9]+", raw), "deferred_timer")
        at = int(raw[2:])
        if at not in (0, 2**64-1):
            delays.append(at/1e6-clock())
    need(delays and min(delays) > 300, "deferred_timer")
    return timer


def local(binding=None):
    node(STATE, 0o700, directory=True)
    journal = parse(protected(STATE/"adapter.json", 0o600))
    final = parse(protected(APP/".last-finalized.json", 0o600))
    config, repository, wrapper, script = installation(journal, final)
    account = pwd.getpwnam("whitewater-mountain")
    ids = (account.pw_uid, grp.getgrnam("whitewater-mountain").gr_gid)
    need(all(v not in (0, 65534) for v in ids) and account.pw_gid == ids[1], "identity")
    status = parse(protected(STATE/"backup-status.json", 0o600))
    need(status["status"] == "verified", "deferred_backup_state")
    need(status.get("last_verified"), "missing_receipt")
    timer = platform(binding)
    job_hash = config["files"]["system_job"]["file"]["sha256"]
    changed = job_hash != journal.get("patched_sha256")
    issues = []
    try:
        proof = select(status, journal, config, ids)
    except Stop as error:
        issues.append(error.args[0])
    try:
        if binding:
            deployment(binding, job_hash, timer, status)
        else:
            need(not changed, "missing_deployment_evidence")
            need("historical_fingerprint" not in issues, "current_script_binding")
    except FileNotFoundError:
        issues.append("missing_deployment_evidence")
    except Stop as error:
        if error.args[0].startswith("deferred"):
            raise
        issues.append(error.args[0])
    else:
        # No script-derived path access on an unbound job. Independent failures can coexist.
        try:
            files, stage = credentials(wrapper, script)
        except Stop as error:
            issues.append(error.args[0])
    if shutil.disk_usage("/var/lib").free < 400*MIB or shutil.disk_usage("/run").free < 16*MIB:
        issues.append("space")
    need(not issues, " ".join(issues))
    proof["binding"] = "wd00_evidenced_change" if changed else "activation_match"
    return proof, repository, files, stage


def platform(binding):
    need(sys.version_info >= (3, 11), "python")
    for binary in (RESTIC, "/usr/bin/rclone", "/usr/bin/python3"):
        path = Path(binary).resolve(strict=True)
        need(path.parent == Path("/usr/bin") and node(path, limit=512*MIB).st_mode & 0o111, "binary")
    return schedule(binding)


class Scratch:
    """Finite allowlist, no walk or recursive unlink. Parents inaccessible to the analyst."""
    def __init__(self, parent):
        need(parent.resolve(strict=True) == parent, "scratch_parent")
        for p in reversed(parent.parents):
            node(p, directory=True)
        node(parent, directory=True)
        self.entries = {}
        self.root = Path(tempfile.mkdtemp(prefix=".ww05a-", dir=parent))
        self.track(self.root, True)
        node(self.root, 0o700, True)

    def track(self, path, directory=False):
        st = path.lstat()
        need(st.st_dev == self.root.lstat().st_dev and
             (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode) and st.st_nlink == 1),
             "unsafe_scratch")
        self.entries[path] = st

    def mkdir(self, p, mode=0o700):
        p.mkdir(mode=0o700)
        self.track(p, True)
        p.chmod(mode)
        return p

    def create(self, path, data, mode=0o600):
        with path.open("xb") as out:
            self.track(path)
            out.write(data)
        path.chmod(mode)
        return path

    def cleanup(self):
        try:
            # A token refresh may atomically replace this one newly created, private copy.
            # It is never handed to the analyst. Require a safe parent and replacement.
            refresh = self.root/"rclone.conf"
            if refresh in self.entries:
                need(os.path.samestat(node(self.root, 0o700, True), self.entries[self.root]))
                self.entries[refresh] = node(refresh, 0o600)
            for p, st in self.entries.items():
                now = p.lstat()
                need(os.path.samestat(st, now) and
                     (stat.S_ISDIR(st.st_mode) or now.st_nlink == 1))
            for p, st in reversed(self.entries.items()):
                p.rmdir() if stat.S_ISDIR(st.st_mode) else p.unlink()
        except Exception:
            raise Stop("cleanup_required") from None


def restic_client(scratch, secrets, lockfd):
    for name, data in secrets.items():
        scratch.create(scratch.root/name, data)
    cmd = [RESTIC, "--no-cache", "--repository-file", str(scratch.root/"repository"),
           "--password-file", str(scratch.root/"password")]
    env = dict(ENV, HOME=str(scratch.root), RCLONE_CONFIG=str(scratch.root/"rclone.conf"),
               TMPDIR=str(scratch.root), GOMAXPROCS="2", GOMEMLIMIT="192MiB")

    def run(*args):
        # Only the four fixed calls in recover. No shell, inherited client flags or debug output.
        need(time.monotonic() < END, "timeout")
        with subprocess.Popen([*cmd, *args], env=env, cwd=scratch.root, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, pass_fds=(lockfd,),
                              start_new_session=True) as child:
            try:
                data = bytearray()
                with selectors.DefaultSelector() as watch:
                    watch.register(child.stdout, selectors.EVENT_READ)
                    while True:
                        need(time.monotonic() < END and watch.select(END-time.monotonic()), "timeout")
                        block = os.read(child.stdout.fileno(), 65536)
                        if not block:
                            break
                        data.extend(block)
                        need(len(data) <= MIB, "oversized_metadata")
                child.wait(timeout=max(0, END-time.monotonic()))
            except BaseException:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                raise
            need(child.returncode == 0, "repository_read")
            return bytes(data)
    return run


def metadata(run, proof, repository, stage):
    sid, folder = proof["sid"], proof["folder"]
    cfg = parse(run("cat", "config"))
    need(cfg["id"] == repository and cfg["version"] in (1, 2), "repository_identity")
    rows = parse(run("snapshots", "--json", sid))
    need(type(rows) is list and len(rows) == 1 and rows[0]["id"] == sid
         and rows[0]["tags"] == [TAG], "snapshot_selection")
    snap = rows[0]
    paths = {str(folder/DB), str(folder/META)}
    system = set(snap["paths"])-paths
    need(len(snap["paths"]) == 3 and len(system) == 1
         and re.fullmatch(re.escape(stage)+r"/russell-backup-stage\.[A-Za-z0-9]{8}/"+TAG, system.pop())
         and proof["at"] <= instant(snap["time"]) <= proof["checked"], "snapshot_scope")
    head, *nodes = map(parse, run("ls", "--json", sid, str(folder)).splitlines())
    need(head["id"] == sid and len(nodes) == 3 and {n["path"] for n in nodes} == paths | {str(folder)},
         "snapshot_layout")
    for item in nodes:
        p = Path(item["path"])
        need(item["name"] == p.name and (item["uid"], item["gid"]) == proof["ids"]
             and item["permissions"] == ("drwx------" if p == folder else "-rw-------")
             and item["type"] == ("dir" if p == folder else "file"), "source_permissions")
        if p.name == DB:
            need(4096 <= item["size"] <= 64*MIB, "size")
        if p.name == META:
            need(item["size"] == len(proof["expected"]), "manifest_size")


def recover(run, proof, repository, stage, scratch):
    metadata(run, proof, repository, stage)
    target = scratch.mkdir(scratch.root/"restore")
    bundle = target/proof["folder"].name
    try:
        run("restore", proof["sid"]+":"+str(ARCHIVE), "--verify", "--target", str(target),
            "--include", f"/{bundle.name}/{DB}", "--include", f"/{bundle.name}/{META}")
    finally:
        # Admit only the deterministic outputs of this child, including a partial regular file.
        need(os.path.samestat(target.lstat(), scratch.entries[target]), "unsafe_target")
        if os.path.lexists(bundle):
            scratch.track(bundle, True)
            for p in (bundle/DB, bundle/META):
                if os.path.lexists(p):
                    scratch.track(p)
    node(bundle, 0o700, True, proof["ids"])
    need(set(target.iterdir()) == {bundle} and set(bundle.iterdir()) == {bundle/DB, bundle/META}, "layout")
    node(bundle/META, 0o600, ids=proof["ids"], limit=16384)
    node(bundle/DB, 0o600, ids=proof["ids"], limit=64*MIB)
    need((bundle/META).read_bytes() == proof["expected"], "manifest")
    with (bundle/DB).open("rb") as db:
        header = db.read(100)
        need(header[:16] == b"SQLite format 3\0" and header[16:20] == b"\x10\0\1\1"
             and int.from_bytes(header[60:64], "big") == 1
             and int.from_bytes(header[68:72], "big") == 0x574D4641, "sqlite_header")
        db.seek(0)
        need(hashlib.file_digest(db, "sha256").hexdigest() == proof["sha"], "database_digest")
    return bundle


# A fresh interpreter sees no parent memory, lock, credential directory or checkout.
# Load standard library extensions and the timezone before removing the host filesystem.
BOOT = r"""
import os, sys, ctypes, sqlite3, hashlib, heapq, statistics, signal, resource, time
import html.parser, dataclasses, json, tempfile, shutil, pathlib, urllib.parse, uuid, zoneinfo
import decimal, zlib, encodings.ascii, encodings.utf_8, encodings.latin_1
zone = zoneinfo.ZoneInfo("America/Vancouver")
lib = ctypes.CDLL(None)
os.chroot(".")
os.chdir("/")
os.setgroups([])
os.setresgid(65534,65534,65534)
os.setresuid(65534,65534,65534)
header = (ctypes.c_uint * 2)(0x20080522,0)
caps = (ctypes.c_uint * 6)()
if (lib.capset(header,caps) or lib.prctl(38,1,0,0,0) or lib.prctl(4,0,0,0,0)
        or os.getgroups() or os.getresuid() != (65534,)*3 or os.getresgid() != (65534,)*3):
    sys.exit(9)
sys.path[:] = ["/research/ww-05a-forecast-verification-pilot"]
import diagnose
sys.exit(diagnose.main(["--detached","/study/ww05a-detached",sys.argv[1]]))
"""


def analyze(scratch, bundle, files, proof, detail):
    jail = scratch.mkdir(scratch.root/"jail", 0o711)
    for name, text in files.items():
        p = jail/name
        need(jail in p.parents and ".." not in p.parts, "code")
        for parent in reversed(p.parents):
            if jail in parent.parents and not parent.exists():
                scratch.mkdir(parent, 0o755)
        scratch.create(p, text.encode(), 0o644)
    pair = scratch.mkdir(scratch.mkdir(jail/"study", 0o711)/"ww05a-detached")
    for name in (DB, META):
        dest = pair/name
        with (bundle/name).open("rb") as src, dest.open("xb") as out:
            scratch.track(dest)
            shutil.copyfileobj(src, out, MIB)
            os.fchown(out.fileno(), *ANALYST)
    os.chown(pair, *ANALYST)
    mode = "--expanded" if detail else "--summary"
    child = subprocess.run(["/usr/bin/python3", "-ISB", "-c", BOOT, mode],
                           input=proof["evidence"], capture_output=True, timeout=130, cwd=jail,
                           close_fds=True, env={"LANG": "C.UTF-8", "HOME": "/study"})
    if child.returncode:
        raise Stop({3: "handoff", 4: "integrity", 5: "history", 6: "limits",
                    8: "insufficient_matches", 9: "privilege_drop"}.get(child.returncode, "analysis"))
    need(not child.stderr and 0 < len(child.stdout) <= 16384, "output")
    return child.stdout.decode("ascii")


def transaction(mode, files):
    global END
    with ExitStack() as finish:
        with locked() as (lockfd, binding):
            END = time.monotonic()+180
            proof, repository, secrets, stage = local(binding)
            need(time.monotonic() < END, "timeout")
            if mode == "preflight":
                return f"WW05A local gates passed ({proof['binding']}). Repository and recovery untested.\n"
            scratch = Scratch(Path("/var/lib"))
            finish.callback(scratch.cleanup)
            keydir = Scratch(Path("/run"))
            try:
                run = restic_client(keydir, secrets, lockfd)
                bundle = recover(run, proof, repository, stage, scratch)
                need(time.monotonic() < END, "timeout")
            finally:
                keydir.cleanup()
        return analyze(scratch, bundle, files, proof, mode == "detail")


def interrupt(*_):
    if _:
        for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, signal.SIG_IGN)
    raise Stop("interrupted")


def main(mode, files):
    os.chdir("/")
    os.environ.clear()
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, interrupt)
    try:
        need(os.getresuid() == os.getresgid() == (0, 0, 0)
             and mode in ("preflight", "run", "detail"), "identity_or_mode")
        print(transaction(mode, files), end="")
        return 0
    except Stop as err:
        label = err.args[0]
    except (TimeoutError, subprocess.TimeoutExpired):
        label = "timeout"
    except KeyboardInterrupt:
        label = "interrupted"
    except FileNotFoundError:
        label = "missing_local_evidence_or_tool"
    except (MemoryError, OSError):
        label = "local_input_or_io"
    except Exception:
        label = "invalid_or_incomplete"
    print("WW05A", label, file=sys.stderr)
    return 11 if label == "cleanup_required" else 10 if label.startswith("deferred") else 9
