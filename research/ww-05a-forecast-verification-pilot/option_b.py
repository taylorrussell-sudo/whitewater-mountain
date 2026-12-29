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


UTILITY_COMMIT = b"1724982bb75d56945974917da0bad5a0eb4ce558"
SUDO_UID = os.environ.get("SUDO_UID", "")  # sudo metadata only, cross-checked against --repo
ETC = Path("/etc")
SIMPLE = re.compile(r"/[A-Za-z0-9_./+-]+")
LOCATOR = re.compile(rb"rclone:([A-Za-z0-9_][A-Za-z0-9_.-]*):([A-Za-z0-9_./+-]+)")


def operator_input(path, account, *, role):
    """Narrower version of the pinned open_local. Hold and recheck the path chain."""
    need(role in ("checkout", "password", "rclone"), "binding")
    checkout = role == "checkout"
    rclone = role == "rclone"
    home = Path(account.pw_dir)
    need(home.is_absolute() and len(home.parts) >= 3 and path.is_relative_to(home)
         and ".." not in path.parts and path != home, "outside_home")
    if not checkout:
        need(path.is_relative_to(home/".config"), "outside_config")
    if rclone:
        need(path.parent.parent == home/".config", "outside_config")
    for parent in reversed(home.parents):
        node(parent, directory=True)
    with ExitStack() as stack:
        def opened(name, flags, parent=None):
            fd = os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            stack.callback(os.close, fd)
            return fd

        directory = os.O_RDONLY | os.O_DIRECTORY
        parent = opened(home.parent, directory)
        chain = []
        parts = (home.name, *path.relative_to(home).parts)
        for index, name in enumerate(parts):
            leaf = index == len(parts)-1 and not checkout
            st = os.stat(name, dir_fd=parent, follow_symlinks=False)
            # The pinned upgrader permits operator_owned for the password only.
            uid = 0 if leaf and rclone else account.pw_uid
            need(st.st_uid == uid and st.st_gid == account.pw_gid, "owner")
            if leaf:
                need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "file_type")
                modes = (0o600,) if rclone else (0o400, 0o600)
                need(stat.S_IMODE(st.st_mode) in modes and 0 < st.st_size <= MIB, "file_mode")
            else:
                private = index == 0 or (rclone and index == len(parts)-2)
                need(stat.S_ISDIR(st.st_mode) and not st.st_mode & 0o7022
                     and (not private or stat.S_IMODE(st.st_mode) == 0o700), "directory")
            fd = opened(name, os.O_RDONLY if leaf else directory, parent)
            opened_stat = os.fstat(fd)
            need(os.path.samestat(st, opened_stat) and st.st_ctime_ns == opened_stat.st_ctime_ns
                 and (opened_stat.st_uid, opened_stat.st_gid) == (uid, account.pw_gid), "substitution")
            chain.append((parent, name, st))
            parent = fd
        if not checkout:
            with os.fdopen(fd, "rb", closefd=False) as stream:
                data = stream.read(MIB+1)
            need(len(data) == st.st_size, "substitution")
        for parent, name, st in reversed(chain):
            after = os.stat(name, dir_fd=parent, follow_symlinks=False)
            need(os.path.samestat(st, after) and st.st_ctime_ns == after.st_ctime_ns, "substitution")
        return None if checkout else data


def operator_account(checkout):
    # The pinned GitRelease uses the trusted checkout owner. Never infer it from a secret.
    need(re.fullmatch("[0-9]{1,5}", SUDO_UID) and 1000 <= int(SUDO_UID) < 65534, "caller")
    account = pwd.getpwuid(int(SUDO_UID))
    need(account.pw_uid == int(SUDO_UID) and account.pw_gid > 0
         and account.pw_name != "whitewater-mountain", "caller")
    operator_input(checkout, account, role="checkout")
    return account


def drive_config(data, remote):
    """Only stage the selected Drive section from the root-owned config."""
    allowed = {b"type", b"scope", b"token", b"client_id", b"client_secret", b"team_drive",
               b"root_folder_id", b"shared_with_me", b"trashed_only", b"use_trash"}
    fields, selected, seen = {}, False, False
    for raw in data.splitlines():
        line = raw.strip()
        if not line or line.startswith((b";", b"#")):
            continue
        if line.startswith(b"["):
            selected = line == b"["+remote+b"]"
            need(not (selected and seen), "duplicate_remote")
            seen |= selected
        elif selected:
            key, sep, value = line.partition(b"=")
            key = key.strip()
            need(sep and key in allowed and key not in fields and b"\0" not in value, "drive_options")
            fields[key] = value.strip()
    need(fields.get(b"type") == b"drive" and fields.get(b"token"), "drive_profile")
    token = parse(fields[b"token"])
    need(isinstance(token, dict) and (token.get("access_token") or token.get("refresh_token")), "drive_token")
    return b"["+remote+b"]\n"+b"".join(k+b" = "+v+b"\n" for k, v in fields.items())


def script_bindings(text, wrapper):
    """Recognize literal assignments and simple references in fingerprinted source only."""
    # No execution, sourcing, shell expansion or substitute environment.
    source = re.sub(r"\\\n[ \t]*", " ", text)
    source = "\n".join(re.split(r"(?:^|[ \t])#", line, maxsplit=1)[0] for line in source.splitlines())
    assignments = {}
    for key, token in re.findall(r"(?m)^[ \t]*(?:(?:export|readonly|declare -r)[ \t]+)?"
                                 r"([A-Za-z_][A-Za-z0-9_]*)=([^\s]*)", source):
        assignments.setdefault(key, set()).add(token)
    found = []

    def emit(role, token):
        # A single directory reference plus a fixed installation filename is also safe.
        token = re.sub(r'^"(\$(?:\w+|\{\w+\}))"(/upgrade\.py|/release-template)$', r'\1\2', token)
        quoted = len(token) > 1 and token[0] in "\"'" and token[0] == token[-1]
        raw = token[1:-1] if quoted else token
        ref = re.fullmatch(r"\$(?:\{(\w+)\}|(\w+))(/upgrade\.py|/release-template)?", raw)
        shape = "literal"
        if ref and not token.startswith("'"):
            shape = "directory" if ref[3] else "reference"
            candidates = assignments.get(ref[1] or ref[2], set())
            if len(candidates) != 1:
                found.append((role, "ambiguous" if candidates else "indirect", None))
                return
            value, = candidates
            literal = value.startswith("'")
            if len(value) > 1 and value[0] in "\"'" and value[0] == value[-1]:
                value = value[1:-1]
            # A named tool variable may itself use the fixed sibling spelling.
            if not literal and role in ("utility", "template") and not ref[3]:
                sibling = re.fullmatch(r"\$(?:\{(\w+)\}|(\w+))(/upgrade\.py|/release-template)", value)
                if sibling:
                    directories = assignments.get(sibling[1] or sibling[2], set())
                    if len(directories) == 1:
                        directory, = directories
                        if len(directory) > 1 and directory[0] in "\"'" and directory[0] == directory[-1]:
                            directory = directory[1:-1]
                        value = directory + sibling[3]
                        shape = "directory"
            raw = value + (ref[3] or "")
        if role == "locator":
            valid = LOCATOR.fullmatch(raw.encode())
        else:
            valid = SIMPLE.fullmatch(raw) and str(Path(raw)) == raw and ".." not in Path(raw).parts
        if not valid:
            shape = ("computed" if "$(" in raw or chr(96) in raw else
                     "expansion" if re.search(r"\$\{[^}]*[:%#+/-]", raw) else
                     "path_join" if "$" in raw and "/" in raw else
                     "indirect" if "$" in raw else "unsupported")
        found.append((role, shape, raw if valid else None))

    names = {"RESTIC_REPOSITORY": "locator", "RESTIC_REPOSITORY_FILE": "repository",
             "RESTIC_PASSWORD_FILE": "password", "RCLONE_CONFIG": "rclone",
             "RCLONE_CONFIG_FILE": "rclone"}
    flags = {"restic-repository-file": "repository", "restic-password-file": "password",
             "rclone-config": "rclone"}
    if wrapper:
        names.update(TRUSTED_UPGRADER="utility", UPGRADER="utility", UPGRADE_PY="utility")
        flags.update(repo="checkout", **{"release-record-template": "template"})
    for key, tokens in assignments.items():
        for token in tokens:
            if key in names:
                emit(names[key], token)
            elif wrapper and token.rstrip("\"'").endswith("/upgrade.py"):
                emit("utility", token)
    for key, role in flags.items():
        for token in re.findall(r"(?:^|[ \t(])--"+key+r"(?:=|[ \t]+)(\S+)", source, re.M):
            emit(role, token)
    if wrapper:
        for token in re.findall(r"""(?:^|[ \t(])(\S*/upgrade\.py["']?)(?=\s|$)""", source, re.M):
            if "=" not in token:
                emit("utility", token)
        for token in re.findall(r"(?:^|\s)(?:/usr/bin/)?python3\s+(?:-[A-Za-z]+\s+)*(\S+)", source):
            if "upgrade.py" in token or token.startswith(("$", '"$')):
                emit("utility", token)
    external = bool(re.search(r"(?m)^[ \t]*(?:source|\.)[ \t]", source))
    return found, external


def credentials(wrapper, script):
    # Shapes and errors are a fixed vocabulary. Never return a token, UID, path or digest.
    groups, extra = {}, []
    for origin, text in (("wrapper", wrapper), ("job", script)):
        matches, external = script_bindings(text, origin == "wrapper")
        if external:
            extra.append(origin+"_source")
        for role, shape, value in matches:
            groups.setdefault(role, []).append((origin, shape, value))
    issues, report, bindings, values = [], {}, {}, {}
    for role in ("utility", "checkout", "template", "repository", "locator", "password", "rclone"):
        hits = groups.get(role, [])
        where = "+".join(sorted({h[0] for h in hits}))
        forms = {h[1] for h in hits}
        shapes = forms.pop() if len(forms) == 1 else "mixed"
        report[role] = where+"."+shapes if hits else "absent"
        candidates = {h[2] for h in hits}
        if not hits:
            if role in ("utility", "password", "rclone"):
                issues.append("missing_"+role)
        elif len(candidates) != 1 or None in candidates:
            issues.append(("ambiguous_" if len(candidates) > 1 else "unsupported_")+role)
        else:
            raw, = candidates
            bindings[role] = raw if role == "locator" else Path(raw)

    def check_role(role, action):
        try:
            result = action()
            report[role] += ".ok"
            return result
        except Stop as error:
            reason = error.args[0]
        except (OSError, KeyError, ValueError):
            reason = "unavailable"
        report[role] += "."+reason
        issues.append("access_"+role)
        return None

    def utility():
        p = bindings["utility"]
        need(p.name == "upgrade.py" and ARCHIVE not in p.parents and STATE not in p.parents
             and digest(protected(p)) == UPGRADE, "operator_pin")
        if p.is_relative_to(ETC) or "template" in bindings or "checkout" in bindings:
            need(p.is_relative_to(ETC) and bindings.get("template", p.parent/"release-template")
                 == p.parent/"release-template", "installation")
            commit = protected(p.parent/"utility-commit", limit=64)
            need(commit in (UTILITY_COMMIT, UTILITY_COMMIT+b"\n"), "commit")
            template = protected(p.parent/"release-template", limit=16384)
            need(stat.S_IMODE((p.parent/"release-template").lstat().st_mode) in (0o400, 0o600), "template_mode")
            fields = set(re.findall(rb"\{\{([^{}]*)\}\}", template))
            need(b"commit" in fields and fields <= {b"commit", b"version", b"target"}, "template")
        return True

    verified = "utility" in bindings and check_role("utility", utility)
    account = None
    if "checkout" in bindings:
        account = check_role("checkout", lambda: operator_account(bindings["checkout"]))
    if "repository" in groups and "locator" in groups:
        issues.append("ambiguous_repository")
    elif "locator" in bindings:
        values["repository"] = bindings["locator"].encode()
    elif "repository" in bindings and verified:
        def locator_file():
            p = bindings["repository"]
            need(ARCHIVE not in p.parents and STATE not in p.parents, "unsafe_path")
            data = protected(p, 0o600)
            need(data, "empty")
            return data
        data = check_role("repository", locator_file)
        if data:
            values["repository"] = data
    elif "locator" not in groups and "repository" not in groups:
        issues.append("missing_repository")
    remote = LOCATOR.fullmatch(values.get("repository", b"").removesuffix(b"\n"))
    if "repository" in values and (not remote or b".." in remote[2].split(b"/")
                                   or not remote[2].strip(b"./")):
        issues.append("backend")
        remote = None
    for role, name in (("password", "password"), ("rclone", "rclone.conf")):
        if role not in bindings:
            continue
        path = bindings[role]
        if not verified or ("checkout" in groups and account is None):
            report[role] += ".unchecked"
            continue

        def read():
            need(ARCHIVE not in path.parents and STATE not in path.parents, "unsafe_path")
            if account and path.is_relative_to(Path(account.pw_dir)):
                report[role] += ".operator"
                data = operator_input(path, account, role=role)
                if role == "rclone" and remote:
                    return drive_config(data, remote[1])
            else:
                report[role] += ".protected"
                data = protected(path, 0o600)
            need(data and (role != "rclone" or b"RCLONE_ENCRYPT_V" not in data), "format")
            return data
        values[name] = check_role(role, read)
    paths = [bindings[k] for k in ("repository", "password", "rclone") if k in bindings]
    if len(set(paths)) != len(paths):
        issues.append("aliased_inputs")
    match = re.findall(r'(?m)^STAGE="\$\(mktemp -d (/[^\s"]+)/russell-backup-stage\.XXXXXXXX\)"$', script)
    if len(match) != 1 or ".." in Path(match[0]).parts:
        issues.append("stage")
    if issues:
        summary = " ".join([*(k+"="+v for k,v in report.items()), *extra])
        raise Stop("local_binding_"+"_".join(issues)+" "+summary)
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
import os, sys
phase = "runtime_import"
saved = None
def mark(name):
    global phase
    phase = name
def save(text):
    global saved
    saved = text
try:
    import ctypes, sqlite3, hashlib, heapq, statistics, signal, resource, time
    import html.parser, dataclasses, json, tempfile, shutil, pathlib, urllib.parse, uuid, zoneinfo
    import decimal, zlib, encodings.ascii, encodings.utf_8, encodings.latin_1
    mark("timezone")
    zone = zoneinfo.ZoneInfo("America/Vancouver")
    mark("isolation")
    lib = ctypes.CDLL(None)
    os.chroot(".")
    os.chdir("/")
    mark("privilege")
    os.setgroups([])
    os.setresgid(65534,65534,65534)
    os.setresuid(65534,65534,65534)
    header = (ctypes.c_uint * 2)(0x20080522,0)
    caps = (ctypes.c_uint * 6)()
    if (lib.capset(header,caps) or lib.prctl(38,1,0,0,0) or lib.prctl(4,0,0,0,0)
            or os.getgroups() or os.getresuid() != (65534,)*3 or os.getresgid() != (65534,)*3):
        raise PermissionError
    mark("module_import")
    sys.path[:] = ["/modules/research/ww-05a-forecast-verification-pilot"]
    import diagnose
    probe = sys.argv[1] == "--probe"
    args = ["--detached", "/study/ww05a-detached", "--expanded" if probe else sys.argv[1]]
    output = diagnose.execute(args, mark=mark, save=save, probe=probe)
    mark("output")
    if probe:
        if "All tier crossings" not in output or "temperature_2m" not in output:
            raise ValueError
        output = "probe_ok"
    print(output, flush=True)
except BaseException as exc:
    reason = "other"
    if "diagnose" in globals() and isinstance(exc, diagnose.Stop):
        reason = {2:"arguments", 3:"handoff", 4:"integrity", 5:"history", 6:"limit",
                  7:"calculation", 8:"insufficient_matches"}.get(exc.args[0], "other")
        if len(exc.args) == 2 and exc.args[1] in ("wall","cpu"):
            reason = exc.args[1]
        if exc.__cause__ is not None:
            exc = exc.__cause__
    for cls, name in ((MemoryError,"memory"), (TimeoutError,"timeout"),
                      (ModuleNotFoundError,"module_missing"), (ImportError,"import"),
                      (PermissionError,"permission"), (FileNotFoundError,"missing"),
                      (OSError,"io"), (UnicodeError,"encoding"), (ArithmeticError,"arithmetic"),
                      (KeyError,"key"), (IndexError,"index"), (TypeError,"type"),
                      (ValueError,"value"), (RuntimeError,"runtime")):
        if isinstance(exc, cls):
            reason = name
            break
    if "sqlite3" in globals() and isinstance(exc, sqlite3.Error):
        reason = "sqlite"
    os.write(2, (phase+" "+reason).encode("ascii"))
    if (saved is not None and not probe and phase.startswith("expanded_")
            and reason in ("key","index","type","value","arithmetic")):
        print(saved, flush=True)
        sys.exit(13)
    sys.exit(12)
"""


# Only exact pairs from this vocabulary may cross the privilege boundary.
PHASES = frozenset(b"""
runtime_import timezone isolation privilege module_import arguments limits fixture fixture_check
handoff detached manifest verify database inventory decode eligibility reseal ordering ifs_history
hrdps_history calendar grid overnight day24 revisions nelson hourly serialize terminal_import
format_header format_ifs format_hrdps format_coverage format_overnight format_day24 format_change
format_nelson expanded_fields expanded_tiers expanded_hourly output
""".split())
REASONS = frozenset(b"""
arguments handoff integrity history limit calculation insufficient_matches wall cpu memory timeout
module_missing import permission missing io encoding arithmetic key index type value runtime sqlite other
""".split())


def analyst_result(child, probe):
    prefix = "selftest_" if probe else "analysis_"
    code = child.returncode
    if code < 0:
        label = {signal.SIGKILL:"kill", signal.SIGALRM:"alarm", signal.SIGXCPU:"cpu",
                 signal.SIGSEGV:"segv", signal.SIGABRT:"abort", signal.SIGTERM:"term",
                 signal.SIGBUS:"bus", signal.SIGILL:"illegal"}.get(-code, "other")
        raise Stop(prefix+"signal_"+label)
    partial = ""
    if code in (12, 13):
        need(len(child.stderr) <= 64, prefix+"invalid_status")
        phase, _, reason = child.stderr.partition(b" ")
        need(phase in PHASES and reason in REASONS, prefix+"invalid_status")
        label = prefix+phase.decode("ascii")+"_"+reason.decode("ascii")
        if code == 12:
            raise Stop(label)
        need(not probe and phase.startswith(b"expanded_")
             and reason in (b"key", b"index", b"type", b"value", b"arithmetic"), prefix+"invalid_status")
        partial = "WW05A incomplete "+label+" | summary only\n"
    else:
        need(code == 0, prefix+"interpreter_or_unreported_exit")
        need(not child.stderr, prefix+"unexpected_stderr")
    if probe:
        need(child.stdout == b"probe_ok\n", prefix+"output_invalid")
        return
    raw = child.stdout
    need(len(partial)+len(raw) <= 16384 and raw.startswith(b"Whitewater | archived through ")
         and raw.endswith(b"timed Lodge fresh board snow.\n") and re.fullmatch(rb"[ -~\n]+", raw),
         prefix+"output_invalid")
    return partial+raw.decode("ascii")


def analyze(scratch, bundle, files, proof, detail, *, probe=False):
    jail = scratch.mkdir(scratch.root/"jail", 0o711)
    # FileFinder lists the import root. Keep the jail search-only and list just public code.
    modules = scratch.mkdir(jail/"modules", 0o755)
    for name, text in files.items():
        p = modules/name
        need(modules in p.parents and ".." not in p.parts, "code")
        for parent in reversed(p.parents):
            if modules in parent.parents and not parent.exists():
                scratch.mkdir(parent, 0o755)
        scratch.create(p, text.encode(), 0o644)
    pair = scratch.mkdir(scratch.mkdir(jail/"study", 0o711)/"ww05a-detached")
    for name in (() if probe else (DB, META)):
        dest = pair/name
        with (bundle/name).open("rb") as src, dest.open("xb") as out:
            scratch.track(dest)
            shutil.copyfileobj(src, out, MIB)
            os.fchown(out.fileno(), *ANALYST)
    os.chown(pair, *ANALYST)
    mode = "--probe" if probe else "--expanded" if detail else "--summary"
    prefix = "selftest_" if probe else "analysis_"
    try:
        child = subprocess.run(["/usr/bin/python3", "-ISB", "-c", BOOT, mode],
                               input=b"" if probe else proof["evidence"], capture_output=True,
                               timeout=15 if probe else 130, cwd=jail, close_fds=True,
                               env={"LANG": "C.UTF-8", "HOME": "/study"})
    except subprocess.TimeoutExpired:
        raise Stop(prefix+"parent_timeout") from None
    except OSError:
        raise Stop(prefix+"interpreter_start") from None
    return analyst_result(child, probe)


def transaction(mode, files):
    global END
    with ExitStack() as finish:
        with locked() as (lockfd, binding):
            END = time.monotonic()+180
            proof, repository, secrets, stage = local(binding)
            need(time.monotonic() < END, "timeout")
            if mode == "preflight":
                return f"WW05A local gates passed ({proof['binding']}). Repository and recovery untested.\n"
            trial = Scratch(Path("/var/lib"))
            try:
                analyze(trial, None, files, None, True, probe=True)
            finally:
                trial.cleanup()
            need(time.monotonic() < END, "timeout")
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
        output = transaction(mode, files)
        print(output, end="")
        return 12 if output.startswith("WW05A incomplete ") else 0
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
