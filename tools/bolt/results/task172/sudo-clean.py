"""Prune expendable build output of the completed local profile runs."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

ARCHIVE = Path(__file__).resolve().parent
WORK = ARCHIVE.parents[1]
BOLT = WORK.with_name(WORK.name + "-bolt")
G4 = WORK / "archive/task160/run/G4"
ROOT_REL = Path("gbs-root/local/BUILD-ROOTS/scratch.x86_64.0")
ROOTS = (
    G4 / ROOT_REL,
    G4 / "tmp",
    WORK / "archive/task150/preview-1" / ROOT_REL,
    WORK / "archive/task150/preview-2" / ROOT_REL,
    WORK / "archive/task151/G4" / ROOT_REL,
    WORK / "archive/task148/N2" / ROOT_REL,
    WORK / "archive/task148/G4" / ROOT_REL,
    WORK / "archive/task148/resume/N2" / ROOT_REL,
    WORK / "archive/task149-run/G4" / ROOT_REL,
    WORK / "archive/task149-run/resume/G4" / ROOT_REL,
    WORK / "archive/task149-run/resume/N2" / ROOT_REL,
)
KEEP = {
    "SOURCES", "SPECS", "RPMS", "SRPMS", "evidence", ".git", "logs",
    ".ninja_log", ".ninja_deps", "build.ninja", "CMakeCache.txt",
    "CMakeConfigureLog.yaml", "llvm-profiles.manifest", "initial-profile",
}
KEEP_SUFFIXES = (".rpm", ".log", ".log.gz", ".json", ".jsonl", ".profdata", ".profraw", ".fdata")
REPORT = ARCHIVE / "cleanup.json"


def kept(path):
    return path.name in KEEP or path.name.endswith(KEEP_SUFFIXES)


def available():
    return int(subprocess.check_output(["/usr/bin/df", "-B1", "--output=avail", "/home"],
                                       text=True).splitlines()[-1])


def verify_rpms():
    rows = json.loads((G4 / "rpm-identities.json").read_text())
    for row in rows:
        path = Path(row["path"])
        if path.resolve(strict=True) != path or not path.is_relative_to(G4 / "gbs-driver"):
            raise RuntimeError(f"Unexpected retained RPM path: {path}")
        with path.open("rb") as rpm:
            digest = hashlib.file_digest(rpm, "sha256").hexdigest()
        if path.stat().st_size != row["bytes"] or digest != row["sha256"]:
            raise RuntimeError(f"Retained RPM failed identity check: {path}")
    return rows


def mount_targets():
    return {Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), l.split()[4]))
            for l in Path("/proc/self/mountinfo").read_text().splitlines()}


def preflight(path):
    scope = next((root for root in (WORK, BOLT) if path.is_relative_to(root) and path != root), None)
    if scope is None or scope.resolve(strict=True) != scope or path.resolve(strict=True) != path:
        raise ValueError(f"Path outside workspace or has an aliased component: {path}")
    info = path.lstat()
    if info.st_dev != scope.stat().st_dev or not stat.S_ISDIR(info.st_mode):
        raise ValueError(f"Path is not a same-device directory: {path}")
    if any(target.is_relative_to(path) for target in mount_targets()):
        raise ValueError(f"Mount below build directory: {path}")
    return info


def open_paths(paths):
    result = subprocess.run(["/usr/bin/lsof", "-nP", "-Ffn"], capture_output=True,
                            text=True, errors="replace", timeout=90)
    if result.returncode not in (0, 1) or not result.stdout:
        raise RuntimeError("lsof did not return usable open-file results")
    found = set()
    for row in result.stdout.splitlines():
        if not row.startswith("n/"):
            continue
        name = Path(row[1:].removesuffix(" (deleted)"))
        if any(name.is_relative_to(root) for root in paths):
            found.add(str(name))
    return sorted(found)


def prune(path, device, allowed_uid, allow_blocked_descendants=False):
    removed = 0
    bytes_removed = 0
    skipped = []
    def remember(p, reason):
        if len(skipped) < 40:
            skipped.append({"path":str(p), "reason":str(reason)})
    def visit(p):
        nonlocal removed, bytes_removed
        try:
            info = p.lstat()
            if info.st_dev != device or kept(p):
                return
            is_dir = stat.S_ISDIR(info.st_mode)
            if is_dir:
                with os.scandir(p) as entries:
                    for entry in entries:
                        visit(Path(entry.path))
            elif not (stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)):
                return
            can_delete = info.st_uid == allowed_uid
            if allow_blocked_descendants and not is_dir:
                can_delete = can_delete or p.parent.stat().st_uid == allowed_uid
            if not can_delete:
                remember(p, "different owner")
                return
            if is_dir:
                p.rmdir()
            else:
                p.unlink()
            removed += 1
            if is_dir or info.st_nlink == 1:
                bytes_removed += info.st_blocks * 512
        except OSError as exc:
            remember(p, exc)
    visit(path)
    return {"path":str(path), "entries_removed":removed, "allocated_bytes_removed":bytes_removed,
            "leftovers":skipped, "remaining":path.exists()}


def clean():
    if os.geteuid() == 0:
        raise SystemExit("This phase runs without privilege")
    receipt = ARCHIVE / "G4-retained-rpms.json"
    retained = json.loads(receipt.read_text()) if receipt.exists() else verify_rpms()
    (ARCHIVE / "G4-retained-rpms.json").write_text(json.dumps(retained, indent=2) + "\n")
    paths = [p for p in ROOTS if p.exists()]
    for path in paths:
        preflight(path)
    opened = open_paths(paths)
    previous = json.loads(REPORT.read_text())["cleanup"] if REPORT.exists() else []
    done = {row["path"] for row in previous}
    measurements = previous.copy()
    for path in paths:
        if str(path) in done:
            continue
        if any(Path(item).is_relative_to(path) for item in opened):
            measurements.append({"path":str(path), "status":"OPEN", "open":opened})
            continue
        before = available()
        row = prune(path, preflight(path).st_dev, os.getuid())
        measurements.append({**row, "before_available":before, "after_available":available()})
    manifest = []
    for p in paths:
        if p.exists():
            info = preflight(p)
            manifest.append({"path":str(p), "device":info.st_dev, "inode":info.st_ino})
    raw = json.dumps(manifest, indent=2) + "\n"
    (ARCHIVE / "sudo-residuals.json").write_text(raw)
    REPORT.write_text(json.dumps({"cleanup":measurements,"retained_rpms":len(retained),
                                 "sudo_manifest_sha256":hashlib.sha256(raw.encode()).hexdigest()},
                                indent=2) + "\n")


def root_cleanup(expected_digest):
    if os.geteuid() != 0:
        raise SystemExit("The user must explicitly run this residual cleanup as root")
    raw = (ARCHIVE / "sudo-residuals.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_digest:
        raise SystemExit("Residual manifest changed")
    for row in json.loads(raw):
        p = Path(row["path"])
        try:
            if p not in ROOTS:
                raise ValueError("Entry is outside this cleanup's exact path list")
            info = preflight(p)
            if (info.st_dev, info.st_ino) != (row["device"], row["inode"]):
                raise ValueError("Residual identity changed")
            if open_paths([p]):
                raise ValueError("Residual build directory contains open files")
            print(json.dumps(prune(p, info.st_dev, 0, allow_blocked_descendants=True)), flush=True)
        except (ValueError, OSError) as exc:
            print(f"SKIP {p}: {exc}", flush=True)
    print(f"/home available bytes: {available()}")


if __name__ == "__main__":
    root_cleanup('404dbf27cb20f7592e1abfdd1d4e687616240304cfdf12ec4e9213b866d5db5d')
