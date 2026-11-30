#!/usr/bin/env python3
"""Upgrade the existing private Pi deployment to a reviewed, compatible release."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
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


def require(condition, message):
    if not condition:
        raise UpgradeError(message)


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


def run(command, *, timeout, cwd=None, stdout=subprocess.PIPE, account=None, environment=None):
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
        return subprocess.run(command, check=True, stdin=subprocess.DEVNULL, stdout=stdout,
                              stderr=subprocess.DEVNULL, timeout=timeout, cwd=cwd, env=env,
                              **identity).stdout
    except (OSError, subprocess.SubprocessError):
        raise UpgradeError("A required local command failed or timed out.") from None


@dataclass(frozen=True)
class ResticBackup:
    snapshot: str
    config_prefix: str
    unit_prefix: str
    release_path: str | None
    repository_file: Path | None
    password_file: Path
    rclone_config: Path | None = None

    @property
    def input_files(self):
        return tuple(path for path in (self.repository_file, self.password_file, self.rclone_config)
                     if path is not None)

    def command(self, *args, timeout=30, stdout=subprocess.PIPE):
        command = [RESTIC_EXECUTABLE, "--no-cache", "--password-file", str(self.password_file)]
        environment = {"HOME": pwd.getpwuid(os.geteuid()).pw_dir}
        if self.repository_file is not None:
            command.extend(("--repository-file", str(self.repository_file)))
        else:
            locator = os.environ.get("RESTIC_REPOSITORY")
            require(locator, "Supply the existing Restic repository locator or repository file.")
            environment["RESTIC_REPOSITORY"] = locator
        if self.rclone_config is not None:
            environment["RCLONE_CONFIG"] = str(self.rclone_config)
        config_password = os.environ.get("RCLONE_CONFIG_PASS")
        if config_password:
            environment["RCLONE_CONFIG_PASS"] = config_password
        try:
            return run([*command, *args], timeout=timeout, stdout=stdout, environment=environment)
        except UpgradeError:
            raise UpgradeError("Restic failed or timed out. Check the private repository and snapshot.") from None

    def verify_snapshot(self):
        require(RESTIC_ID.fullmatch(self.snapshot), "Supply the full lowercase Restic snapshot ID.")
        self.literal_path(self.config_prefix)
        self.literal_path(self.unit_prefix)
        if self.release_path is not None:
            self.literal_path(self.release_path)
        repository_id = json.loads(self.command("cat", "config")).get("id")
        require(isinstance(repository_id, str) and RESTIC_ID.fullmatch(repository_id),
                "Restic returned an invalid repository identity.")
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
        expected = {path: files[name]["size"] for name, path in selected.items()}
        records = (json.loads(line) for line in self.command("ls", "--json", self.snapshot, *expected).splitlines())
        snapshot = next(records, {})
        require(snapshot.get("id") == self.snapshot, "Restic listed a different snapshot.")
        found = {}
        for node in records:
            path = node["path"]
            require(path not in found and node["type"] == "file",
                    "A selected Restic path is duplicated or is not a regular file.")
            found[path] = node["size"]
        require(found == expected, "The selected Restic files do not match the configuration backup allowlist.")
        includes = [f"--include={path}" for path in expected]
        self.command("restore", self.snapshot, "--target", str(target), "--verify", *includes,
                     timeout=120, stdout=subprocess.DEVNULL)


@dataclass(frozen=True)
class ReleaseRecordTemplate:
    content: bytes

    @classmethod
    def read(cls, path):
        with protected(path, private=True).open("rb") as file:
            content = file.read(16385)
        fields = set(RECORD_FIELD.findall(content))
        require(len(content) <= 16384 and b"commit" in fields and fields <= {b"commit", b"version", b"target"},
                "The release record template needs a commit field and supported optional fields.")
        return cls(content)

    def render(self, identity):
        return RECORD_FIELD.sub(lambda match: os.fsencode(identity[match[1].decode("ascii")]), self.content)

    def digest(self):
        return hashlib.sha256(self.content).hexdigest()


class GitRelease:
    def __init__(self, checkout):
        self.checkout = checkout.resolve(strict=True)
        self.account = pwd.getpwuid(self.checkout.stat().st_uid)
        require(self.account.pw_uid != 0, "Use a trusted checkout owned by the unprivileged operator.")

    def git(self, *args, stdout=subprocess.PIPE):
        return run(["git", "--no-replace-objects", "-c", "core.fsmonitor=false", "-C", str(self.checkout), *args],
                   timeout=60, stdout=stdout, account=self.account)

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
        return run(["systemctl", "show", "--all", *args, name], timeout=10).decode()

    def state(self, name):
        return self.show(name, "ActiveState").strip().removeprefix("ActiveState=")

    def stop(self, name):
        run(["systemctl", "stop", name], timeout=65, stdout=subprocess.DEVNULL)
        require(self.state(name) == "inactive", "A Mountain service did not stop.")

    def start(self, name):
        run(["systemctl", "start", name], timeout=65, stdout=subprocess.DEVNULL)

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
            files[path.relative_to(root).as_posix()] = digest(path)
    return files


class Installation:
    def __init__(self, app, config, unit_dir, services):
        self.root = protected(app, directory=True).resolve(strict=True)
        self.releases = protected(self.root / "releases", directory=True)
        self.config = protected(config, directory=True).resolve(strict=True)
        self.unit_dir = protected(unit_dir, directory=True).resolve(strict=True)
        self.current = self.root / "current"
        self.metadata = self.config / "release.txt"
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
            installed["config/firewall.nft"] = protected(self.config / "firewall.nft", private=True)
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

    def verify_backup(self, git, restic, template, receipt, sha, version):
        self.check_backup_paths(receipt, *restic.input_files)
        units = self.services.units()
        active = self.active_release()
        identity = self.identity(sha, version, active)
        self.verify_record(template, identity)
        self.verify_release(git, identity, active)
        files = self.file_manifest(units)
        selected = restic.selected_files(files)
        proof = restic.verify_snapshot()
        with tempfile.TemporaryDirectory(prefix=".restore-", dir=receipt.parent) as scratch:
            restored = Path(scratch)
            restic.restore_configuration(restored, selected, files)
            self.verify_restored(restored, selected, files)
        self.verify_baseline(units)
        require(self.active_release() == active and self.file_manifest(units) == files,
                "Installed configuration or the active release changed during backup verification.")
        enabled = {name: unit.enabled for name, unit in units.items() if unit.fragment}
        write_json(receipt, {"restic": proof, "files": files, "release": identity, "enablement": enabled,
                             "record_template_sha256": template.digest()})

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
            require(info.st_size == expected["size"] and digest(path) == expected["sha256"]
                    and stat.S_IMODE(info.st_mode) == expected["mode"] and info.st_gid == expected["group"],
                    "A restored configuration file or its permissions differs.")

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
        for path in inputs:
            protected(path.parent, directory=True)
            require(protected(path, private=True).stat().st_size > 0, "A required backup input is empty.")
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

    def rollback(self, old_target, old_release, units, backend, lan):
        if units[EDGE].fragment and self.services.state(EDGE) not in ("inactive", "failed"):
            self.services.stop(EDGE)
        if self.services.state(APP) not in ("inactive", "failed"):
            self.services.stop(APP)
        self.switch(old_target)
        self.services.reset_failed(APP)
        if lan:
            self.services.reset_failed(EDGE)
        self.services.check_firewall(units[FIREWALL].active)
        self.start_release(old_release, backend, lan, units)
        self.verify_baseline(units)

    def upgrade(self, git, sha, version, restic, template, receipt, lan_origin, preflight):
        self.check_backup_paths(receipt, *restic.input_files)
        units, backend, lan = self.baseline(lan_origin)
        old_target = os.readlink(self.current)
        old_release = self.active_release()
        # Resolve the verified immutable snapshot before service downtime.
        restic_proof = restic.verify_snapshot()
        previous = self.validate_receipt(receipt, template, units, old_release, restic_proof)
        require(sha != previous["commit"], "The approved revision is already active.")
        self.verify_release(git, previous, old_release)
        identity = self.identity(sha, version, self.releases / f"v{version}-{sha[:12]}")
        new_record = template.render(identity)
        candidate = Path(identity["target"])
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
        old_record = self.metadata.read_bytes()
        old_stat = self.metadata.stat()
        record_permissions = {"mode": stat.S_IMODE(old_stat.st_mode), "group": old_stat.st_gid}
        publishing = False
        try:
            if lan:
                self.services.stop(EDGE)
            self.services.stop(APP)
            self.services.check_firewall(units[FIREWALL].active)
            self.switch(candidate)
            self.start_release(candidate, backend, lan, units)
            self.verify_baseline(units)
            self.validate_receipt(receipt, template, units, old_release, restic_proof)
            require(self.active_release() == candidate,
                    "The active release pointer changed before publication.")
            publishing = True
            write_private(self.metadata, new_record, **record_permissions)
        except (Exception, KeyboardInterrupt):
            try:
                try:
                    self.rollback(old_target, old_release, units, backend, lan)
                finally:
                    if publishing and os.readlink(self.current) == old_target:
                        write_private(self.metadata, old_record, **record_permissions)
            except (Exception, KeyboardInterrupt):
                raise UpgradeError("Activation and automatic rollback failed. Follow the manual rollback runbook.") from None
            raise UpgradeError("Activation failed. The previous release was restored and passed health checks.") from None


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


def main():
    parser = QuietParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="trusted operator-owned Git checkout")
    parser.add_argument("--app-root", type=Path, default=Path("/opt/whitewater-mountain"))
    parser.add_argument("--config-dir", type=Path, default=Path("/etc/whitewater-mountain"))
    parser.add_argument("--unit-dir", type=Path, default=Path("/etc/systemd/system"))
    parser.add_argument("--restic-snapshot", required=True, help="full ID of the existing System snapshot")
    parser.add_argument("--restic-config-prefix", required=True, help="absolute Mountain config directory in snapshot")
    parser.add_argument("--restic-unit-prefix", required=True, help="absolute staging directory for units in snapshot")
    parser.add_argument("--restic-release-path", help="absolute snapshot path if release.txt is staged separately")
    parser.add_argument("--restic-repository-file", type=Path, help="existing private Restic repository locator file")
    parser.add_argument("--restic-password-file", type=Path, help="existing private Restic repository password file")
    parser.add_argument("--rclone-config", type=Path, help="existing private Rclone config file if non-default")
    parser.add_argument("--release-record-template", type=Path, required=True,
                        help="protected template matching the installed release.txt")
    parser.add_argument("--receipt", type=Path, required=True, help="private backup verification receipt")
    commands = parser.add_subparsers(dest="command", required=True)
    record = commands.add_parser("verify-backup", help="verify a private configuration backup restore")
    record.add_argument("--active-sha", required=True, help="approved full Git SHA of the installed release")
    record.add_argument("--active-version", required=True, help="reviewed version of the installed release")
    upgrade = commands.add_parser("upgrade", help="preflight or install the reviewed release")
    upgrade.add_argument("--sha", required=True, help="approved full Git commit SHA")
    upgrade.add_argument("--version", required=True, help="reviewed application version")
    upgrade.add_argument("--lan-origin", help="approved existing LAN origin, required when edge is active")
    upgrade.add_argument("--preflight", action="store_true", help="stage in scratch and check without activation")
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
        password_file = context_file(args.restic_password_file, "RESTIC_PASSWORD_FILE")
        require(password_file is not None, "Supply the existing private Restic password file.")
        restic = ResticBackup(args.restic_snapshot, args.restic_config_prefix, args.restic_unit_prefix,
                              args.restic_release_path,
                              context_file(args.restic_repository_file, "RESTIC_REPOSITORY_FILE"), password_file,
                              context_file(args.rclone_config, "RCLONE_CONFIG"))
        install = Installation(args.app_root, args.config_dir, args.unit_dir, Services())
        git = GitRelease(args.repo)
        with install.lock():
            install.check_backup_paths(args.receipt, *restic.input_files, args.release_record_template)
            template = ReleaseRecordTemplate.read(args.release_record_template)
            if args.command == "verify-backup":
                install.verify_backup(git, restic, template, args.receipt, args.active_sha, args.active_version)
                print("Backup verification receipt recorded.")
            else:
                install.upgrade(git, args.sha, args.version, restic, template, args.receipt,
                                args.lan_origin, args.preflight)
                print("Release preflight passed." if args.preflight else "Reviewed release activated and verified.")
    except UpgradeError as exc:
        print(exc, file=sys.stderr)
        return 1
    except (Exception, KeyboardInterrupt):
        print("Release operation stopped before completion. Check the private runbook and local state.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
