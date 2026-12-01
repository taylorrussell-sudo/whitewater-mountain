#!/usr/bin/env python3
"""Upgrade the existing private Pi deployment to a reviewed, compatible release."""

import argparse
import base64
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import datetime
import fcntl
import hashlib
import ipaddress
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from urllib.parse import urlsplit


APP = "whitewater-mountain.service"
EDGE = "whitewater-mountain-edge.service"
FIREWALL = "whitewater-mountain-firewall.service"
UNITS = (APP, EDGE, FIREWALL)
REPOSITORY = "https://github.com/taylorrussell-sudo/whitewater-mountain"
RUNTIME_PATHS = ("index.html", "mountain_service", "poc")
LAN_NETWORKS = tuple(map(ipaddress.IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
SHA = re.compile(r"[0-9a-f]{40}")
RESTIC_ID = re.compile(r"[0-9a-f]{64}")
RESTIC_EXECUTABLE = "/usr/bin/restic"
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
RECORD_FIELD = re.compile(rb"\{\{([^{}]*)\}\}")


class UpgradeError(Exception):
    """A fixed operator-facing error that contains no private values."""


class BackupMismatch(UpgradeError):
    """The exact snapshot cannot recover the expected installation."""


def require(condition, message):
    if not condition:
        raise UpgradeError(message)


def recovery_label(name):
    if name.startswith("config/ingress/"):
        return "a Mountain ingress file"
    if name.startswith("units/") and "/" in name.removeprefix("units/"):
        return "a Mountain unit drop-in"
    return name


def digest(path, checksum=None):
    if checksum is None:
        checksum = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(128 * 1024), b""):
            checksum.update(block)
        return checksum.hexdigest()


def protected(path, *, directory=False, private=False):
    info = path.lstat()
    file_type = stat.S_ISDIR if directory else stat.S_ISREG
    forbidden = 0o077 if private else 0o022
    require(file_type(info.st_mode) and info.st_uid == os.geteuid()
            and not info.st_mode & forbidden, "A required path has unsafe ownership or permissions.")
    return path


def sync_directory(path):
    fd = os.open(path, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_private(path, data, *, mode=0o600, group=None):
    with tempfile.TemporaryDirectory(prefix=".write-", dir=path.parent) as staging:
        staged = Path(staging) / path.name
        with staged.open("xb") as file:
            if group is not None:
                os.fchown(file.fileno(), -1, group)
            os.fchmod(file.fileno(), mode)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(staged, path)
        sync_directory(path.parent)


def write_json(path, data):
    write_private(path, (json.dumps(data, sort_keys=True, indent=2) + "\n").encode("utf-8"))


def read_json(path):
    return json.loads(protected(path, private=True).read_text(encoding="utf-8"))


def run(command, *, timeout, cwd=None, stdout=subprocess.PIPE, account=None, environment=None,
        operation="Local command"):
    env = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C"}
    if environment:
        env.update(environment)
    identity = {}
    if account is not None:
        env["HOME"] = account.pw_dir
        if os.geteuid() == 0:
            identity = {"user": account.pw_uid, "group": account.pw_gid, "extra_groups": ()}
        else:
            require(account.pw_uid == os.geteuid(), "The command account does not match the operator.")
    try:
        with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=subprocess.DEVNULL,
                              cwd=cwd, env=env, start_new_session=True, **identity) as process:
            try:
                output, _ = process.communicate(timeout=timeout)
            except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
                if isinstance(error, KeyboardInterrupt):
                    raise
                raise UpgradeError(f"{operation} timed out after {timeout} seconds.") from None
            require(process.returncode == 0, f"{operation} failed (exit {process.returncode}).")
            return output
    except OSError:
        raise UpgradeError(f"{operation} could not start.") from None


def open_local(path, owners, label, *, backup_lock=False):
    """Open an existing regular file by descriptor without following path symlinks."""
    require(path.is_absolute() and ".." not in path.parts, f"{label}: use an absolute local path.")
    directory = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    sticky_lock_parent = False
    try:
        for index, part in enumerate(path.parts[1:-1], start=1):
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = child
            info = os.fstat(directory)
            root_sticky = info.st_uid == 0 and bool(info.st_mode & stat.S_ISVTX)
            parent = index == len(path.parts) - 2
            # A shared sticky directory protects a root-owned lock from
            # operator replacement. Credentials still need a trusted parent.
            sticky_lock_parent = parent and backup_lock and root_sticky and bool(info.st_mode & 0o022)
            require(info.st_uid in owners | {0} and (not info.st_mode & 0o022
                    or (root_sticky and not parent) or sticky_lock_parent),
                    f"{label}: an ancestor directory is unsafe.")
        fd = os.open(path.name, (os.O_RDWR if backup_lock else os.O_RDONLY) | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=directory)
        info = os.fstat(fd)
        file_owners = {0} if sticky_lock_parent else owners
        forbidden = 0o022 if backup_lock and not sticky_lock_parent else 0o077
        if not (stat.S_ISREG(info.st_mode) and info.st_uid in file_owners and not info.st_mode & forbidden):
            os.close(fd)
            raise UpgradeError(f"{label}: unsafe file owner, type or permissions.")
        return fd
    except OSError:
        raise UpgradeError(f"{label}: could not open the local path.") from None
    finally:
        os.close(directory)


def credential_bytes(path, label, operator_uid, *, operator_owned=False):
    owners = {os.geteuid(), operator_uid}
    with os.fdopen(open_local(path, owners, label), "rb") as source:
        require(operator_owned or os.fstat(source.fileno()).st_uid == os.geteuid(),
                f"{label}: root ownership is required.")
        data = source.read(1024 * 1024 + 1)
    require(0 < len(data) <= 1024 * 1024, f"{label}: invalid file length.")
    return data


@dataclass(frozen=True)
class ResticBackup:
    snapshot: str | None
    config_prefix: str | None
    unit_prefix: str | None
    release_path: str | None
    repository_file: Path | None
    password_file: Path
    rclone_config: Path | None = None
    metadata_timeout: int = 120
    restore_timeout: int = 300
    system_tag: str = "System"
    operator_uid: int = 0

    @property
    def input_files(self):
        return tuple(path for path in (self.repository_file, self.password_file, self.rclone_config)
                     if path is not None)

    def command(self, *args, timeout=None, stdout=subprocess.PIPE):
        action = " ".join(args[:2]) if args[0] == "cat" else args[0]
        label = f"Restic {action} (System snapshot)"
        # Rclone can update its config by rename. Give it a short-lived private
        # copy and keep the approved credential paths and permissions intact.
        with tempfile.TemporaryDirectory(prefix="mountain-restic-",
                                         dir="/run" if os.geteuid() == 0 else None) as scratch:
            secure = Path(scratch)
            password = secure / "password"
            password.write_bytes(credential_bytes(self.password_file, "Restic password file", self.operator_uid,
                                                  operator_owned=True))
            password.chmod(0o600)
            command = [RESTIC_EXECUTABLE, "--no-cache", "--password-file", str(password)]
            environment = {"HOME": pwd.getpwuid(os.geteuid()).pw_dir}
            if self.repository_file is not None:
                locator_file = secure / "repository"
                locator_file.write_bytes(credential_bytes(self.repository_file, "Restic repository locator file",
                                                          self.operator_uid))
                locator_file.chmod(0o600)
                command.extend(("--repository-file", str(locator_file)))
            else:
                locator = os.environ.get("RESTIC_REPOSITORY")
                require(locator, "Supply the existing Restic repository locator or repository file.")
                environment["RESTIC_REPOSITORY"] = locator
            if self.rclone_config is not None:
                config = secure / "rclone.conf"
                config.write_bytes(credential_bytes(self.rclone_config, "Rclone configuration file",
                                                    self.operator_uid))
                config.chmod(0o600)
                environment["RCLONE_CONFIG"] = str(config)
            config_password = os.environ.get("RCLONE_CONFIG_PASS")
            if config_password:
                environment["RCLONE_CONFIG_PASS"] = config_password
            return run([*command, *args], timeout=timeout or self.metadata_timeout, stdout=stdout,
                       environment=environment, operation=label)

    def snapshots(self):
        records = json.loads(self.command("snapshots", "--json", "--tag", self.system_tag))
        require(isinstance(records, list), "Restic snapshots returned an unexpected result.")
        for entry in records:
            require(RESTIC_ID.fullmatch(entry.get("id", "")), "Restic snapshots returned an invalid ID.")
        return sorted(records, key=lambda entry: datetime.fromisoformat(entry["time"].replace("Z", "+00:00")),
                      reverse=True)

    def repository_id(self):
        repository_id = json.loads(self.command("cat", "config")).get("id")
        require(isinstance(repository_id, str) and RESTIC_ID.fullmatch(repository_id),
                "Restic config returned an invalid repository identity.")
        return repository_id

    def verify_snapshot(self):
        require(isinstance(self.snapshot, str) and RESTIC_ID.fullmatch(self.snapshot),
                "Supply the full lowercase Restic snapshot ID.")
        for path in (self.config_prefix, self.unit_prefix, self.release_path):
            if path is not None:
                self.literal_path(path)
        repository_id = self.repository_id()
        self.command("cat", "snapshot", self.snapshot, stdout=subprocess.DEVNULL)
        return {"repository_id": repository_id, "snapshot_id": self.snapshot,
                "config_prefix": self.config_prefix, "unit_prefix": self.unit_prefix,
                "release_path": self.release_path}

    @staticmethod
    def literal_path(value):
        path = PurePosixPath(value)
        require(path.is_absolute() and path.anchor == "/" and str(path) == value
                and ".." not in path.parts and not any(char in value for char in "*?[]\\\r\n\0"),
                "Use canonical, literal absolute paths within the Restic snapshot.")
        return path

    def listing(self, paths=()):
        require(isinstance(self.snapshot, str) and RESTIC_ID.fullmatch(self.snapshot),
                "Supply the full lowercase Restic snapshot ID.")
        records = (json.loads(line) for line in self.command("ls", "--json", self.snapshot, *paths).splitlines())
        snapshot = next(records, {})
        require(snapshot.get("id") == self.snapshot, "Restic listing returned a different snapshot.")
        return list(records)

    def discover_paths(self, files):
        if self.config_prefix is not None and self.unit_prefix is not None:
            return self
        nodes = {node["path"] for node in self.listing() if node.get("type") == "file"}

        def infer(group):
            relatives = [name.split("/", 1)[1] for name in files if name.startswith(group + "/")
                         and name != "config/release.txt"]
            if not relatives:
                return "/"
            matches = {path[:-len(relatives[0])].rstrip("/") or "/" for path in nodes
                       if path.endswith("/" + relatives[0])}
            matches = {prefix for prefix in matches
                       if all(str(PurePosixPath(prefix) / part) in nodes for part in relatives)}
            if not matches:
                raise BackupMismatch(f"System snapshot is missing the Mountain {group} layout.")
            require(len(matches) == 1, f"System snapshot has ambiguous Mountain {group} paths. Supply an exact prefix.")
            return matches.pop()

        config = self.config_prefix or infer("config")
        units = self.unit_prefix or infer("units")
        record = self.release_path
        if record is None and str(PurePosixPath(config) / "release.txt") not in nodes:
            matches = [path for path in nodes if path.endswith("/release.txt")]
            if not matches:
                raise BackupMismatch("System snapshot is missing Mountain release.txt.")
            require(len(matches) == 1, "System snapshot has ambiguous release.txt paths. Supply its exact path.")
            record = matches[0]
        return replace(self, config_prefix=config, unit_prefix=units, release_path=record)

    def selected_files(self, names):
        prefixes = {"config": self.literal_path(self.config_prefix), "units": self.literal_path(self.unit_prefix)}
        selected = {}
        for name in sorted(names):
            group, relative = name.split("/", 1)
            source = str(prefixes[group] / relative)
            if name == "config/release.txt" and self.release_path is not None:
                source = self.release_path
            selected[name] = str(self.literal_path(source))
        require(len(set(selected.values())) == len(selected), "The Restic paths select the same file more than once.")
        return selected

    def restore_configuration(self, target, selected, files):
        expected = {path: (name, files[name]["size"]) for name, path in selected.items()}
        found = {}
        for node in self.listing(expected):
            path = node["path"]
            require(path not in found and node["type"] == "file",
                    "A selected Restic path is duplicated or is not a regular file.")
            found[path] = node["size"]
        for path, (name, size) in expected.items():
            if found.get(path) != size:
                raise BackupMismatch(f"System snapshot is missing or differs at {recovery_label(name)}.")
        require(set(found) == set(expected), "Restic listed files outside the exact selection.")
        includes = [f"--include={path}" for path in expected]
        self.command("restore", self.snapshot, "--target", str(target), "--verify", *includes,
                     timeout=self.restore_timeout, stdout=subprocess.DEVNULL)


@dataclass(frozen=True)
class ReleaseRecordTemplate:
    content: bytes

    @classmethod
    def read(cls, path, operator_uid=None):
        content = credential_bytes(path, "Recovery record template",
                                   os.geteuid() if operator_uid is None else operator_uid)
        fields = set(RECORD_FIELD.findall(content))
        require(len(content) <= 16384 and b"commit" in fields and fields <= {b"commit", b"version", b"target"},
                "The release record template needs a commit field and supported optional fields.")
        return cls(content)

    def render(self, identity):
        return RECORD_FIELD.sub(lambda match: os.fsencode(identity[match[1].decode("ascii")]), self.content)

    def parse(self, content):
        fields = {b"commit": rb"[0-9a-f]{40}", b"version": rb"[0-9]+[.][0-9]+[.][0-9]+",
                  b"target": rb"[^\r\n]+"}
        parts = RECORD_FIELD.split(self.content)
        seen = set()
        pattern = [re.escape(parts[0])]
        for field, literal in zip(parts[1::2], parts[2::2]):
            if field in seen:
                pattern.append(b"(?P=" + field + b")")
            else:
                pattern.append(b"(?P<" + field + b">" + fields[field] + b")")
                seen.add(field)
            pattern.append(re.escape(literal))
        match = re.fullmatch(b"".join(pattern), content)
        require(match is not None, "The installed release.txt does not match the approved record template.")
        return {key: os.fsdecode(value) for key, value in match.groupdict().items()}

    def digest(self):
        return hashlib.sha256(self.content).hexdigest()


class GitRelease:
    def __init__(self, checkout):
        self.checkout = checkout.resolve(strict=True)
        self.account = pwd.getpwuid(self.checkout.stat().st_uid)
        require(self.account.pw_uid != 0, "Use a trusted checkout owned by the unprivileged operator.")

    def git(self, *args, stdout=subprocess.PIPE):
        return run(["git", "--no-replace-objects", "-c", "core.fsmonitor=false", "-C", str(self.checkout), *args],
                   timeout=60, stdout=stdout, account=self.account, operation=f"Git {args[0]}")

    def stage(self, sha, version, destination):
        require(SHA.fullmatch(sha), "Supply an explicitly approved full lowercase Git commit SHA.")
        require(VERSION.fullmatch(version), "Supply the reviewed application version.")
        resolved = self.git("rev-parse", "--verify", sha + "^{commit}")
        require(resolved.decode("ascii").strip() == sha, "The approved revision is unavailable.")
        tree = self.git("ls-tree", "-r", "-z", "--full-tree", sha, "--", *RUNTIME_PATHS)
        expected = {}
        for item in tree.rstrip(b"\0").split(b"\0"):
            fields, filename = item.split(b"\t", 1)
            mode, kind, oid = fields.split()
            require(mode in (b"100644", b"100755") and kind == b"blob",
                    "The reviewed runtime tree contains a non-regular file.")
            expected[os.fsdecode(filename)] = (mode, oid.decode("ascii"))
        destination.mkdir(mode=0o755)
        destination.chmod(0o755)
        with tempfile.TemporaryFile() as archive:
            self.git("archive", "--format=tar", sha, *RUNTIME_PATHS, stdout=archive)
            archive.seek(0)
            with tarfile.open(fileobj=archive, mode="r:") as package:
                for member in package:
                    name = Path(member.name)
                    require(not name.is_absolute() and ".." not in name.parts and name.parts
                            and name.parts[0] in RUNTIME_PATHS,
                            "The approved archive contains an unexpected path.")
                    target = destination / name
                    if member.isdir():
                        target.mkdir(mode=0o755)
                        target.chmod(0o755)
                    else:
                        require(member.isfile(), "The approved archive contains a non-regular file.")
                        mode, oid = expected.pop(name.as_posix(), (None, None))
                        with package.extractfile(member) as source, target.open("xb") as file:
                            shutil.copyfileobj(source, file)
                            file.flush()
                            os.fsync(file.fileno())
                        blob = hashlib.sha1(f"blob {member.size}\0".encode("ascii"))
                        require(oid == digest(target, blob), "The archive differs from the approved Git tree.")
                        target.chmod(0o755 if mode == b"100755" else 0o644)
        require(not expected, "The archive omits files from the approved Git tree.")
        output = run(["/usr/bin/python3", "-EsB", "-m", "mountain_service", "--version"],
                     timeout=15, cwd=destination, account=self.account)
        require(output.decode("ascii").strip() == version, "The archived CLI version did not match.")
        for path in reversed(sorted(destination.rglob("*"))):
            if path.is_dir():
                sync_directory(path)
        sync_directory(destination)


@dataclass(frozen=True)
class Unit:
    active: str
    enabled: str
    fragment: str
    dropins: tuple


class Services:
    def units(self):
        result = {}
        for name in UNITS:
            props = ("ActiveState", "UnitFileState", "FragmentPath", "DropInPaths")
            fields = dict(line.split("=", 1) for line in
                          self.show(name, *props).splitlines() if "=" in line)
            result[name] = Unit(fields["ActiveState"], fields["UnitFileState"],
                                fields["FragmentPath"], tuple(shlex.split(fields["DropInPaths"])))
        return result

    def show(self, name, *props):
        args = [f"--property={prop}" for prop in props]
        return run(["systemctl", "show", "--all", *args, name], timeout=10,
                   operation="Inspect systemd service state").decode()

    def state(self, name):
        return self.show(name, "ActiveState").strip().removeprefix("ActiveState=")

    def stop(self, name):
        run(["systemctl", "stop", name], timeout=65, stdout=subprocess.DEVNULL, operation=f"Stop {name}")
        require(self.state(name) == "inactive", "A Mountain service did not stop.")

    def start(self, name):
        run(["systemctl", "start", name], timeout=65, stdout=subprocess.DEVNULL, operation=f"Start {name}")

    def backup_idle(self, name):
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9@_.-]*[.]service", name) and name not in UNITS,
                "Specify the existing System backup service.")
        fields = dict(line.split("=", 1) for line in self.show(
            name, "LoadState", "Type", "RemainAfterExit", "ActiveState", "Job").splitlines() if "=" in line)
        require(fields.get("LoadState") == "loaded" and fields.get("Type") == "oneshot"
                and fields.get("RemainAfterExit") == "no",
                "The existing System backup service must be a loaded, repeatable oneshot.")
        require(fields.get("ActiveState") in ("inactive", "failed") and fields.get("Job") in (None, "", "0", "0 /"),
                "The System backup service is still running or queued. Retry after it finishes.")

    def backup(self, name, timeout):
        self.backup_idle(name)
        run(["systemctl", "start", name], timeout=timeout, stdout=subprocess.DEVNULL,
            operation="Start existing System backup service")

    def reset_failed(self, name):
        run(["systemctl", "reset-failed", name], timeout=10, stdout=subprocess.DEVNULL)

    def check_firewall(self, expected):
        require(self.state(FIREWALL) == expected,
                "The Mountain firewall runtime state changed during the release operation.")
        if expected == "active":
            run(["nft", "list", "table", "inet", "whitewater_mountain"], timeout=10,
                stdout=subprocess.DEVNULL)

    def serving_release(self, release):
        pid = self.show(APP, "MainPID").strip().removeprefix("MainPID=")
        try:
            return pid.isdecimal() and int(pid) > 0 and (Path("/proc") / pid / "cwd").resolve(
                strict=True) == release
        except OSError:
            return False

    def healthy(self, unit, origin, release=None):
        for attempt in range(10):
            if (self.state(unit) == "active" and (release is None or self.serving_release(release))
                    and self.http_ok(origin)):
                return
            if attempt != 9:
                time.sleep(2)
        raise UpgradeError("A Mountain health check failed within its retry budget.")

    @staticmethod
    def http_ok(origin):
        try:
            result = run(["curl", "-q", "--noproxy", "*", "--silent", "--connect-timeout", "1",
                          "--max-time", "3", "--max-filesize", "128", "--write-out",
                          "\n%{http_code}", origin + "/healthz"], timeout=4)
            body, status = result.rsplit(b"\n", 1)
            return status == b"200" and json.loads(body) == {"status": "ok"}
        except (UpgradeError, ValueError):
            return False


def file_tree(root):
    protected(root, directory=True)
    files = {}
    for path in sorted(root.rglob("*")):
        if path.is_dir() and not path.is_symlink():
            protected(path, directory=True)
        else:
            protected(path)
            files[path.relative_to(root).as_posix()] = (digest(path), stat.S_IMODE(path.stat().st_mode))
    return files


class Installation:
    def __init__(self, app, config, unit_dir, services):
        self.root = protected(app, directory=True).resolve(strict=True)
        self.releases = protected(self.root / "releases", directory=True)
        self.config = protected(config, directory=True).resolve(strict=True)
        self.unit_dir = protected(unit_dir, directory=True).resolve(strict=True)
        self.current = self.root / "current"
        self.metadata = self.config / "release.txt"
        self.pending = self.root / ".pending-upgrade.json"
        self.services = services

    @contextmanager
    def lock(self):
        flags = os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW
        lock = self.root / ".upgrade.lock"
        fd = os.open(lock, flags, 0o600)
        try:
            protected(lock, private=True)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise UpgradeError("Another Mountain release operation is running.") from None
            yield
        finally:
            os.close(fd)

    def active_release(self):
        require(self.current.is_symlink(), "The active release pointer must be a symlink.")
        require(self.current.lstat().st_uid == os.geteuid(), "The active pointer must be operator-owned.")
        release = self.current.resolve(strict=True)
        require(release.parent == self.releases, "The active release must be in the release directory.")
        return protected(release, directory=True)

    def switch(self, target):
        with tempfile.TemporaryDirectory(prefix=".pointer-", dir=self.root) as staging:
            staged = Path(staging) / "current"
            staged.symlink_to(target)
            os.replace(staged, self.current)
            sync_directory(self.root)

    def files(self, units):
        installed = {"config/service.env": protected(self.config / "service.env", private=True),
                     "config/release.txt": protected(self.metadata)}
        if units[EDGE].fragment:
            for name in ("nginx.conf", "proxy.conf"):
                installed["config/" + name] = protected(self.config / name)
            ingress = self.config / "ingress"
            for name in file_tree(ingress):
                installed["config/ingress/" + name] = ingress / name
        if units[FIREWALL].fragment:
            installed["config/firewall.nft"] = protected(self.config / "firewall.nft")
        for name, unit in units.items():
            if unit.fragment:
                fragment = self.unit_dir / name
                require(Path(unit.fragment) == fragment, "A Mountain unit is outside the supported layout.")
                installed["units/" + name] = protected(fragment)
            for item in unit.dropins:
                path = Path(item)
                # Host-wide service defaults are outside the app backup.
                if path.parent.name == "service.d":
                    continue
                require(path.parent == self.unit_dir / (name + ".d"),
                        "A Mountain unit has a drop-in outside the supported layout.")
                protected(path.parent, directory=True)
                installed["units/" + path.relative_to(self.unit_dir).as_posix()] = protected(path)
        return installed

    def baseline(self, lan_origin=None):
        units = self.services.units()
        require(units[APP].active == "active" and units[APP].fragment,
                "The previously approved backend must be installed and active.")
        require(all(unit.active in ("active", "inactive") for unit in units.values()),
                "A Mountain unit is in an unexpected runtime state.")
        require(units[EDGE].active != "active" or units[EDGE].fragment,
                "The active edge must have an installed unit.")
        port, edge_args = self.settings()
        origin = None
        if units[EDGE].active == "active":
            origin = check_lan_origin(lan_origin, edge_args)
        return units, f"http://127.0.0.1:{port}", origin

    def settings(self):
        content = protected(self.config / "service.env", private=True).read_text(encoding="utf-8")
        return self.parse_settings(content)

    @staticmethod
    def parse_settings(content):
        values = {}
        for line in content.splitlines():
            key, sep, val = line.strip().partition("=")
            if sep and key in ("MOUNTAIN_API_PORT", "MOUNTAIN_EDGE_ARGS"):
                parts = shlex.split(val)
                values[key] = " ".join(parts)
        port = values.get("MOUNTAIN_API_PORT", "")
        require(re.fullmatch("[1-9][0-9]{0,4}", port) and int(port) <= 65535,
                "The existing backend port could not be read.")
        return port, shlex.split(values.get("MOUNTAIN_EDGE_ARGS", ""))

    def identity(self, sha, version, release):
        require(isinstance(sha, str) and SHA.fullmatch(sha)
                and isinstance(version, str) and VERSION.fullmatch(version),
                "The release identity must include a full Git SHA and an application version.")
        return {"repository": REPOSITORY, "commit": sha, "version": version, "target": str(release)}

    def recover_snapshot(self, restic, files, scratch_dir, snapshot_ids=None):
        if snapshot_ids is None:
            snapshot_ids = ([restic.snapshot] if restic.snapshot else
                            [entry["id"] for entry in restic.snapshots()[:5]])
        require(snapshot_ids, "No matching System snapshot is available.")
        last_mismatch = None
        for snapshot in snapshot_ids:
            require(isinstance(snapshot, str) and RESTIC_ID.fullmatch(snapshot),
                    "Supply the full lowercase Restic snapshot ID.")
            try:
                selected_backup = replace(restic, snapshot=snapshot).discover_paths(files)
                proof = selected_backup.verify_snapshot()
                selected = selected_backup.selected_files(files)
                with tempfile.TemporaryDirectory(prefix=".restore-",
                                                 dir="/run" if os.geteuid() == 0 else scratch_dir) as scratch:
                    restored = Path(scratch)
                    selected_backup.restore_configuration(restored, selected, files)
                    self.verify_restored(restored, selected, files)
                return proof
            except BackupMismatch as mismatch:
                if len(snapshot_ids) == 1:
                    raise
                last_mismatch = mismatch
        raise UpgradeError(f"No compatible Mountain configuration was found. {last_mismatch}")

    def verify_backup(self, git, restic, template, receipt, sha, version):
        self.check_backup_paths(receipt, *restic.input_files)
        units = self.services.units()
        active = self.active_release()
        identity = self.identity(sha, version, active)
        self.verify_record(template, identity)
        self.verify_release(git, identity, active)
        files = self.file_manifest(units)
        proof = self.recover_snapshot(restic, files, receipt.parent)
        self.verify_baseline(units)
        require(self.active_release() == active and self.file_manifest(units) == files,
                "Installed configuration or the active release changed during backup verification.")
        enabled = {name: unit.enabled for name, unit in units.items() if unit.fragment}
        write_json(receipt, {"restic": proof, "files": files, "release": identity, "enablement": enabled,
                             "record_template_sha256": template.digest()})
        return proof

    @staticmethod
    def verify_restored(restored, selected, installed):
        protected(restored, directory=True, private=True)
        recovered = {}
        for path in restored.rglob("*"):
            info = path.lstat()
            if not stat.S_ISDIR(info.st_mode):
                require(stat.S_ISREG(info.st_mode), "The private restore contains a non-regular file.")
                recovered["/" + path.relative_to(restored).as_posix()] = path
        require(set(recovered) == set(selected.values()),
                "The private restore does not match the configuration backup allowlist.")
        for name, source in selected.items():
            path = protected(recovered[source])
            expected = installed[name]
            info = path.stat()
            if (info.st_size != expected["size"] or digest(path) != expected["sha256"]
                    or stat.S_IMODE(info.st_mode) != expected["mode"] or info.st_gid != expected["group"]):
                raise BackupMismatch(f"Restored content or permissions differ at {recovery_label(name)}.")

    def verify_record(self, template, identity):
        record = protected(self.metadata)
        rendered = template.render(identity)
        require(record.stat().st_size == len(rendered) and record.read_bytes() == rendered,
                "The release record template does not match the installed release.txt.")

    def check_backup_paths(self, receipt, *inputs):
        paths = (receipt, *inputs)
        require(all(path.is_absolute() for path in paths), "Use absolute paths for the backup inputs and receipt.")
        resolved = [path.resolve() for path in paths]
        require(len(set(resolved)) == len(paths), "Use separate paths for the backup inputs and receipt.")
        for real_path in resolved:
            require(not any(real_path.is_relative_to(directory)
                            for directory in (self.root, self.config, self.unit_dir)),
                    "Keep the backup and receipt outside installed app, configuration and unit directories.")
        protected(receipt.parent, directory=True, private=True)
        if receipt.exists() or receipt.is_symlink():
            protected(receipt, private=True)

    def file_manifest(self, units):
        manifest = {}
        for name, path in self.files(units).items():
            info = path.stat()
            manifest[name] = {"sha256": digest(path), "mode": stat.S_IMODE(info.st_mode), "size": info.st_size,
                              "group": info.st_gid}
        return manifest

    def verify_release(self, git, identity, release):
        with tempfile.TemporaryDirectory(prefix=".verify-", dir=self.releases) as scratch:
            Path(scratch).chmod(0o755)
            staged = Path(scratch) / "candidate"
            git.stage(identity["commit"], identity["version"], staged)
            require(file_tree(staged) == file_tree(release),
                    "The current runtime files do not match the restored reviewed commit.")

    def validate_receipt(self, receipt, template, units, active, restic_proof):
        evidence = read_json(receipt)
        identity = evidence["release"]
        require(identity == self.identity(identity["commit"], identity["version"], active),
                "The backup receipt is for another active release.")
        require(evidence.get("restic") == restic_proof,
                "The verified Restic repository, snapshot or layout does not match the receipt.")
        require(evidence.get("record_template_sha256") == template.digest(),
                "The release record template changed since the backup drill.")
        enabled = {name: unit.enabled for name, unit in units.items() if unit.fragment}
        require(evidence["enablement"] == enabled, "Boot enablement changed since the backup drill.")
        require(evidence["files"] == self.file_manifest(units),
                "Installed configuration changed since the backup drill.")
        self.verify_record(template, identity)
        return identity

    def verify_baseline(self, units):
        require(self.services.units() == units,
                "Mountain runtime state or boot enablement differs from the preflight baseline.")

    def start_release(self, release, backend, lan, units):
        self.services.start(APP)
        self.services.healthy(APP, backend, release)
        if lan:
            self.services.check_firewall(units[FIREWALL].active)
            self.services.start(EDGE)
            self.services.healthy(EDGE, lan)

    def transaction(self):
        return read_json(self.pending) if self.pending.exists() or self.pending.is_symlink() else None

    def clear_transaction(self):
        self.pending.unlink()
        sync_directory(self.root)

    def config_changes(self, plan_path, identity, installed):
        if plan_path is None:
            return {}
        plan = json.loads(credential_bytes(plan_path, "Reviewed configuration plan", os.geteuid()))
        require(set(plan) == {"commit", "files"} and plan["commit"] == identity["commit"]
                and isinstance(plan["files"], dict) and plan["files"],
                "The configuration plan must name the reviewed commit and exact changes.")
        changes = {}
        for name, entry in plan["files"].items():
            relative = name.removeprefix("config/")
            supported = relative in {"service.env", "nginx.conf", "proxy.conf"} or re.fullmatch(
                r"ingress/[A-Za-z0-9_.-]+[.]conf", relative)
            require(name.startswith("config/") and supported and name in installed
                    and set(entry) == {"source", "sha256"}, "The plan contains an unsupported config target.")
            source = entry["source"]
            require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", source)
                    and re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]),
                    "The plan needs a private sibling file and its SHA-256.")
            data = credential_bytes(plan_path.with_name(source), "Reviewed configuration payload", os.geteuid())
            require(hashlib.sha256(data).hexdigest() == entry["sha256"],
                    "A reviewed configuration payload differs from its digest.")
            path = installed[name]
            old = path.read_bytes()
            if relative == "service.env":
                self.check_environment_change(old.decode(), data.decode())
            changes[name] = self.file_change(path, old, data)
        return changes

    @staticmethod
    def check_environment_change(old, new):
        allowed = {"MOUNTAIN_EDGE_ARGS", "MOUNTAIN_COLLECT_ARGS", "MOUNTAIN_WHITEWATER_WEBCAMS"}

        def assignments(text):
            values = {}
            for line in text.splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                key, sep, value = line.partition("=")
                require(sep and re.fullmatch(r"[A-Z_][A-Z0-9_]*", key) and key not in values
                        and not value.endswith("\\"), "Use single-line, unique service.env assignments.")
                shlex.split(value)
                values[key] = value
            return values

        previous, candidate = assignments(old), assignments(new)
        require({k: v for k, v in previous.items() if k not in allowed}
                == {k: v for k, v in candidate.items() if k not in allowed},
                "The plan cannot alter the database, backend port or other environment entries.")

    @staticmethod
    def file_change(path, old, new):
        info = path.stat()
        return {"old": base64.b64encode(old).decode(), "new": base64.b64encode(new).decode(),
                "mode": stat.S_IMODE(info.st_mode), "group": info.st_gid}

    def write_change(self, name, change, direction):
        path = protected(self.config / name.removeprefix("config/"))
        data = base64.b64decode(change[direction], validate=True)
        write_private(path, data, mode=change["mode"], group=change["group"])

    def apply_changes(self, changes, direction):
        for name, change in changes.items():
            self.write_change(name, change, direction)

    def stop_release(self, units):
        if units[EDGE].fragment and self.services.state(EDGE) not in ("inactive", "failed"):
            self.services.stop(EDGE)
        if self.services.state(APP) not in ("inactive", "failed"):
            self.services.stop(APP)

    @staticmethod
    def transaction_units(transaction):
        return {name: Unit(**{**info, "dropins": tuple(info["dropins"])})
                for name, info in transaction["units"].items()}

    def rollback(self, transaction):
        units = self.transaction_units(transaction)
        old_release = Path(transaction["previous"]["target"])
        require(self.active_release() in (old_release, Path(transaction["candidate"]["target"])),
                "The active release differs from both journaled releases.")
        current = self.file_manifest(units)
        allowed = transaction["after"]
        old = transaction["before"]
        new_record = base64.b64decode(transaction["record"]["new"])
        published = {**old["config/release.txt"], "sha256": hashlib.sha256(new_record).hexdigest(),
                     "size": len(new_record)}
        require(current.keys() == old.keys() and all(
            info in (old[name], allowed[name]) or (name == "config/release.txt" and info == published)
            for name, info in current.items()
        ), "Configuration changed outside the transaction. Resolve it before rollback.")
        self.stop_release(units)
        self.apply_changes(transaction["changes"], "old")
        self.write_change("config/release.txt", transaction["record"], "old")
        self.switch(transaction["old_target"])
        self.services.reset_failed(APP)
        if transaction["lan"]:
            self.services.reset_failed(EDGE)
        self.services.check_firewall(units[FIREWALL].active)
        self.start_release(old_release, transaction["backend"], transaction["lan"], units)
        self.verify_baseline(units)
        require(self.active_release() == old_release and self.file_manifest(units) == transaction["before"],
                "The previous installation did not match the recovery journal.")

    def reject(self):
        transaction = self.transaction()
        require(transaction is not None, "No pending deployment exists.")
        if transaction.get("backup_service"):
            self.services.backup_idle(transaction["backup_service"])
        transaction["phase"] = "rejecting"
        write_json(self.pending, transaction)
        self.rollback(transaction)
        self.clear_transaction()

    def upgrade(self, git, sha, version, restic, template, receipt, lan_origin, preflight, plan=None,
                *, verified_proof=None, backup_service=None, backup_lock_path=None):
        require(self.transaction() is None, "A deployment is pending. Finalize or reject it first.")
        self.check_backup_paths(receipt, *restic.input_files)
        units, backend, lan = self.baseline(lan_origin)
        old_target = os.readlink(self.current)
        old_release = self.active_release()
        restic_proof = verified_proof if verified_proof is not None else restic.verify_snapshot()
        previous = self.validate_receipt(receipt, template, units, old_release, restic_proof)
        require(sha != previous["commit"], "The approved revision is already active.")
        self.verify_release(git, previous, old_release)
        identity = self.identity(sha, version, self.releases / f"v{version}-{sha[:12]}")
        candidate = Path(identity["target"])
        changes = self.config_changes(plan, identity, self.files(units))
        if lan and "config/service.env" in changes:
            new_env = base64.b64decode(changes["config/service.env"]["new"]).decode()
            _, edge_args = self.parse_settings(new_env)
            check_lan_origin(lan, edge_args)
        with tempfile.TemporaryDirectory(prefix=".stage-", dir=self.releases) as scratch:
            Path(scratch).chmod(0o755)
            staged = Path(scratch) / "candidate"
            git.stage(sha, version, staged)
            if candidate.exists() or candidate.is_symlink():
                require(file_tree(candidate) == file_tree(staged),
                        "An existing staged release differs from the approved revision.")
            self.services.healthy(APP, backend, old_release)
            if lan:
                self.services.healthy(EDGE, lan)
            self.services.check_firewall(units[FIREWALL].active)
            self.verify_baseline(units)
            self.validate_receipt(receipt, template, units, old_release, restic_proof)
            require(os.readlink(self.current) == old_target, "The active release pointer changed during staging.")
            if preflight:
                return
            if not candidate.exists():
                staged.rename(candidate)
                sync_directory(self.releases)
        before = self.file_manifest(units)
        receipt_sha = digest(protected(receipt, private=True))
        after = before.copy()
        for name, change in changes.items():
            payload = base64.b64decode(change["new"])
            after[name] = {**before[name], "sha256": hashlib.sha256(payload).hexdigest(), "size": len(payload)}
        record = self.file_change(self.metadata, self.metadata.read_bytes(), template.render(identity))
        transaction = {"phase": "activating", "previous": previous, "candidate": identity,
                       "old_target": old_target, "units": {name: asdict(unit) for name, unit in units.items()},
                       "backend": backend, "lan": lan, "changes": changes, "record": record,
                       "before": before, "after": after, "restic": restic_proof, "system_tag": restic.system_tag,
                       "record_template_sha256": template.digest()}
        if backup_service is not None:
            transaction["backup_service"] = backup_service
            transaction["backup_lock_path"] = str(backup_lock_path)
        write_json(self.pending, transaction)
        try:
            self.stop_release(units)
            self.services.check_firewall(units[FIREWALL].active)
            self.apply_changes(changes, "new")
            self.switch(candidate)
            self.start_release(candidate, backend, lan, units)
            self.verify_baseline(units)
            require(digest(protected(receipt, private=True)) == receipt_sha,
                    "Backup verification evidence changed during activation.")
            require(self.active_release() == candidate and self.file_manifest(units) == after,
                    "The activated installation differs from the reviewed transaction.")
            transaction["phase"] = "acceptance"
            write_json(self.pending, transaction)
        except (Exception, KeyboardInterrupt) as activation:
            try:
                self.reject()
            except (Exception, KeyboardInterrupt):
                raise UpgradeError("Activation and automatic rollback failed. The journal remains pending for manual rollback.") from None
            detail = f" {activation}" if isinstance(activation, UpgradeError) else ""
            raise UpgradeError("Activation failed. The previous release was restored and passed health checks." + detail) from None

    def finalize(self, git, restic, template, backup_service, backup_timeout, backup_lock,
                 *, result_snapshot=None, retry_backup=False):
        with backup_lock():
            transaction = self.transaction()
            require(transaction is not None and transaction["phase"] in ("acceptance", "finalizing"),
                    "No deployment is ready for acceptance. Reject an interrupted activation first.")
            require(transaction["record_template_sha256"] == template.digest(),
                    "The recovery record template differs from the staged transaction.")
            require(restic.system_tag == transaction["system_tag"],
                    "The System snapshot selector differs from the staged transaction.")
            expected_repository = transaction["restic"]["repository_id"]
            require(restic.repository_id() == expected_repository,
                    "The Restic repository differs from the staged transaction.")
            self.services.backup_idle(backup_service)
            units = self.transaction_units(transaction)
            candidate = Path(transaction["candidate"]["target"])
            require(self.active_release() == candidate, "The active pointer differs from the accepted release.")
            self.verify_release(git, transaction["candidate"], candidate)
            self.verify_baseline(units)
            self.services.healthy(APP, transaction["backend"], candidate)
            if transaction["lan"]:
                self.services.healthy(EDGE, transaction["lan"])
            self.services.check_firewall(units[FIREWALL].active)
            current = self.file_manifest(units)
            expected = transaction["after"].copy()
            record = base64.b64decode(transaction["record"]["new"])
            expected["config/release.txt"] = {**expected["config/release.txt"],
                                             "sha256": hashlib.sha256(record).hexdigest(), "size": len(record)}
            require(current == transaction["after"] or (transaction["phase"] == "finalizing" and current == expected),
                    "The accepted configuration or recovery record changed outside the transaction.")
            current_ids = {entry["id"] for entry in restic.snapshots()}
            if transaction["phase"] == "acceptance" or retry_backup:
                require(result_snapshot is None, "Select a result only for an existing finalization attempt.")
                require(transaction.get("backup_service", backup_service) == backup_service,
                        "The System backup service differs from the pending attempt.")
                transaction.update(phase="finalizing", backup_service=backup_service,
                                   snapshots_before=sorted(current_ids))
                write_json(self.pending, transaction)
            require(transaction["backup_service"] == backup_service,
                    "The System backup service differs from the pending attempt.")
            self.write_change("config/release.txt", transaction["record"], "new")
            created = current_ids - set(transaction["snapshots_before"])
            if result_snapshot is not None:
                require(result_snapshot in created, "The specified result is outside this finalization attempt.")
                created = {result_snapshot}
        if not created:
            # The existing oneshot owns the same lock. Let it acquire the lock
            # itself while this process retains the Mountain release lock.
            self.services.backup(backup_service, backup_timeout)
        with backup_lock():
            self.services.backup_idle(backup_service)
            if not created:
                created = {entry["id"] for entry in restic.snapshots()} - set(transaction["snapshots_before"])
            require(len(created) == 1,
                    "Finalization needs one new System snapshot. Resolve ambiguity with --result-snapshot.")
            proof = self.recover_snapshot(restic, expected, self.root, list(created))
            require(proof["repository_id"] == expected_repository,
                    "The verified System snapshot is in a different repository.")
            self.verify_baseline(units)
            require(self.active_release() == candidate and self.file_manifest(units) == expected,
                    "The accepted installation changed during finalization.")
            write_json(self.root / ".last-finalized.json", {"release": transaction["candidate"], "restic": proof,
                                                          "files": expected})
            self.clear_transaction()


def check_lan_origin(origin, edge_args):
    try:
        parsed = urlsplit(origin or "")
        host = ipaddress.IPv4Address(parsed.hostname)
        expected = "http://" + str(host)
        if parsed.port is not None and parsed.port != 80:
            require(parsed.port > 0, "The LAN port is invalid.")
            expected += ":" + str(parsed.port)
        allowed = [value for flag, value in zip(edge_args, edge_args[1:]) if flag == "--allow-origin"]
        require(origin == expected and origin in allowed and any(host in net for net in LAN_NETWORKS),
                "Supply the installed, approved private IPv4 LAN origin for the active edge.")
        return origin
    except (TypeError, ValueError):
        raise UpgradeError("Supply the installed, approved private IPv4 LAN origin for the active edge.") from None


class QuietParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid arguments. Use --help for the supported options.\n")


@contextmanager
def system_backup_lock(path, operator_uid):
    require(path is not None, "Supply the existing System backup flock path.")
    fd = open_local(path, {os.geteuid(), operator_uid}, "Existing System backup lock", backup_lock=True)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise UpgradeError("The existing System backup lock is held. Retry when idle.") from None
        yield
    finally:
        os.close(fd)


def bounded_seconds(value):
    seconds = int(value)
    if not 1 <= seconds <= 3600:
        raise argparse.ArgumentTypeError("time budget must be between 1 and 3600 seconds")
    return seconds


def main():
    parser = QuietParser(description=__doc__)
    parser.add_argument("--repo", type=Path, help="trusted operator-owned Git checkout")
    parser.add_argument("--app-root", type=Path, default=Path("/opt/whitewater-mountain"))
    parser.add_argument("--config-dir", type=Path, default=Path("/etc/whitewater-mountain"))
    parser.add_argument("--unit-dir", type=Path, default=Path("/etc/systemd/system"))
    parser.add_argument("--restic-snapshot", help="optional full ID of the existing System snapshot")
    parser.add_argument("--restic-config-prefix", help="exact archived config directory when discovery is ambiguous")
    parser.add_argument("--restic-unit-prefix", help="exact archived unit directory when discovery is ambiguous")
    parser.add_argument("--restic-release-path", help="exact archived release.txt path when discovery is ambiguous")
    parser.add_argument("--restic-system-tag", default="System", help="existing System snapshot tag")
    parser.add_argument("--restic-repository-file", type=Path, help="existing private Restic repository locator file")
    parser.add_argument("--restic-password-file", type=Path, help="existing private Restic repository password file")
    parser.add_argument("--rclone-config", type=Path, help="existing private root-owned Rclone configuration")
    parser.add_argument("--metadata-timeout", type=bounded_seconds, default=120)
    parser.add_argument("--restore-timeout", type=bounded_seconds, default=300)
    parser.add_argument("--backup-timeout", type=bounded_seconds, default=900)
    parser.add_argument("--backup-lock", type=Path, help="existing local flock shared with the System backup")
    parser.add_argument("--backup-service", help="existing System backup oneshot service")
    parser.add_argument("--release-record-template", type=Path, help="protected template matching release.txt")
    parser.add_argument("--receipt", type=Path, help="optional retained private verification receipt")
    commands = parser.add_subparsers(dest="command", required=True)
    record = commands.add_parser("verify-backup", help="verify and save recovery evidence without activation")
    record.add_argument("--active-sha", required=True, help="reviewed full SHA of the installed release")
    record.add_argument("--active-version", required=True)
    upgrade = commands.add_parser("upgrade", help="verify recovery, stage and activate a reviewed release")
    upgrade.add_argument("--sha", required=True, help="approved full Git commit SHA")
    upgrade.add_argument("--version", required=True, help="reviewed application version")
    upgrade.add_argument("--active-sha", help="explicit installed SHA if the template cannot identify it")
    upgrade.add_argument("--active-version", help="installed version if the template omits it")
    upgrade.add_argument("--config-plan", type=Path, help="private digest-pinned configuration plan for this SHA")
    upgrade.add_argument("--lan-origin", help="approved existing LAN origin, required when edge is active")
    upgrade.add_argument("--preflight", action="store_true", help="verify without changes to the running installation")
    finalize = commands.add_parser("finalize", help="accept physically, publish recovery record and verify System backup")
    retry = finalize.add_mutually_exclusive_group()
    retry.add_argument("--result-snapshot", help="select the exact newly produced snapshot when results are ambiguous")
    retry.add_argument("--retry-backup", action="store_true", help="start a new backup attempt for the accepted release")
    commands.add_parser("reject", help="restore the previous release, configuration and recovery record")
    commands.add_parser("status", help="show the durable deployment phase")
    args = parser.parse_args()

    def context_file(option, name):
        value = os.environ.get(name)
        return option or (Path(value) if value else None)

    def interrupted(signum, frame):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    try:
        require(os.geteuid() == 0, "Run the reviewed utility with operator-authorized root access.")
        os.umask(0o077)
        install = Installation(args.app_root, args.config_dir, args.unit_dir, Services())
        with install.lock():
            if args.command == "status":
                pending = install.transaction()
                print("Pending phase: " + pending["phase"] if pending else "No pending deployment.")
                return 0
            require(args.repo is not None, "Supply the trusted operator checkout with --repo.")
            git = GitRelease(args.repo)

            def backup_lock():
                pending = install.transaction()
                if pending and "backup_lock_path" in pending:
                    require(pending["backup_lock_path"] == str(args.backup_lock),
                            "Use the existing System backup lock from the pending deployment.")
                return system_backup_lock(args.backup_lock, git.account.pw_uid)

            if args.command == "reject":
                with backup_lock():
                    install.reject()
                print("Previous release, configuration and recovery record restored.")
                return 0
            if args.command in ("verify-backup", "upgrade"):
                require(install.transaction() is None, "A deployment is pending. Finalize or reject it first.")
            password_file = context_file(args.restic_password_file, "RESTIC_PASSWORD_FILE")
            require(password_file is not None, "Supply the existing Restic password file.")
            require(args.release_record_template is not None, "Supply the protected recovery record template.")
            restic = ResticBackup(args.restic_snapshot, args.restic_config_prefix, args.restic_unit_prefix,
                                  args.restic_release_path, context_file(args.restic_repository_file,
                                  "RESTIC_REPOSITORY_FILE"), password_file, context_file(args.rclone_config,
                                  "RCLONE_CONFIG"), args.metadata_timeout, args.restore_timeout,
                                  args.restic_system_tag, git.account.pw_uid)
            template = ReleaseRecordTemplate.read(args.release_record_template, git.account.pw_uid)
            if args.command in ("upgrade", "finalize"):
                require(args.backup_service, "Supply the existing System backup service.")
            if args.command == "finalize":
                install.finalize(git, restic, template, args.backup_service, args.backup_timeout, backup_lock,
                                 result_snapshot=args.result_snapshot, retry_backup=args.retry_backup)
                print("Deployment finalized and its new System snapshot verified.")
                return 0
            with tempfile.TemporaryDirectory(prefix="mountain-preflight-", dir="/run") as scratch, backup_lock():
                if args.command == "verify-backup":
                    require(args.receipt is not None, "Supply a private receipt destination.")
                receipt = args.receipt or Path(scratch) / "receipt.json"
                install.check_backup_paths(receipt, *restic.input_files, args.release_record_template)
                if args.command == "upgrade":
                    install.services.backup_idle(args.backup_service)
                sha, version = args.active_sha, args.active_version
                if not sha or not version:
                    recorded = template.parse(protected(install.metadata).read_bytes())
                    sha, version = sha or recorded.get("commit"), version or recorded.get("version")
                proof = install.verify_backup(git, restic, template, receipt, sha, version)
                if args.command == "verify-backup":
                    print("Backup verification receipt recorded.")
                else:
                    selected = replace(restic, snapshot=proof["snapshot_id"], config_prefix=proof["config_prefix"],
                                       unit_prefix=proof["unit_prefix"], release_path=proof["release_path"])
                    install.upgrade(git, args.sha, args.version, selected, template, receipt,
                                    args.lan_origin, args.preflight, args.config_plan, verified_proof=proof,
                                    backup_service=args.backup_service, backup_lock_path=args.backup_lock)
                    print("Release preflight passed." if args.preflight else "Release active. Physical acceptance is pending.")
    except UpgradeError as exc:
        print(exc, file=sys.stderr)
        return 1
    except (Exception, KeyboardInterrupt):
        print("Release operation stopped before completion. Check status and the private runbook.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
