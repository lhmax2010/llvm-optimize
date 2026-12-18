"""Prepare an isolated RPM payload root and the pinned LLVM tree."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess as sp
import tarfile
import urllib.request
import xml.etree.ElementTree as ET

work = Path(__file__).resolve().parent
workspace = work.parents[2]
evidence = work.parent / "report/tools/bolt/results/task240"
candidate = workspace / "archive/task217-supplement/candidate"
revision = "67192b4ef0f409fe1853cb4f503f40ac4acebda0"
root = work / "root"
source = work / "llvm-source"
inside = "/home/abuild/rpmbuild/BUILD/llvm-22.1.8"
helper = f"{inside}/packaging/clang-bolt-helper.py"
worker = workspace / "archive/task237/local/T3-llvm-worker.log"
published = workspace / "archive/keep-196/profiles"


def run(argv, **kwargs):
    return sp.run([str(a) for a in argv], check=True, **kwargs)


def sha(path, algorithm="sha256"):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def receipt(name, data):
    path = evidence / name
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    temp.replace(path)


def packages():
    plan = json.loads((work / "inputs-plan.json").read_text())
    chosen = plan["target"]
    packages = work / "rpms"
    packages.mkdir(exist_ok=True)
    wanted = {item.rsplit("-", 2)[0]: item for item in plan["requested"]}
    selected = {name: chosen[name] for name in sorted(wanted)}
    rows = {name: dict(row, worker_nevr=wanted[name]) for name, row in selected.items()}
    receipt("llvm-root-packages.json", rows)
    if (work / "root-ready").exists():
        return

    def fetch(item):
        name, package = item
        path = packages / package["url"].rsplit("/", 1)[1]
        if not path.exists() or sha(path, package["algorithm"]) != package["digest"]:
            partial = path.with_suffix(".part")
            run(["curl", "-fsSL", "--retry", "2", "--max-time", "150", "-o", partial, package["url"]])
            if sha(partial, package["algorithm"]) != package["digest"]:
                raise ValueError(f"RPM digest mismatch: {name}")
            partial.replace(path)
        return name, path

    with ThreadPoolExecutor(3) as pool:
        fetched = dict(pool.map(fetch, selected.items()))
    root.mkdir(exist_ok=True)
    # Only the private destination is writable during RPM payload extraction.
    for name in sorted(fetched, key=lambda pkg: (pkg != "filesystem", pkg != "setup", pkg)):
        for folder, _, _ in os.walk(root):
            os.chmod(folder, Path(folder).stat().st_mode | 0o700)
        with sp.Popen(["rpm2cpio", str(fetched[name])], stdout=sp.PIPE) as stream:
            run(["bwrap", "--unshare-user", "--ro-bind", "/", "/", "--dev", "/dev",
                 "--bind", root, root, "--chdir", root, "--", "/usr/bin/cpio", "-idum",
                 "--quiet", "--no-absolute-filenames", "--no-preserve-owner"], stdin=stream.stdout)
            if stream.wait():
                raise RuntimeError(f"rpm2cpio failed: {name}")
    for path in ("dev", "proc", "tmp", "home/abuild/rpmbuild/BUILD/llvm-22.1.8"):
        (root / path).mkdir(parents=True, exist_ok=True)
    (work / "root-ready").touch()


def instrumentation_runtime():
    if (work / "instrumentation-runtime-ready").exists():
        return
    base = ("https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/"
            "tizen-base-dev_20261214.053025/repos/standard/packages")
    plan = json.loads((work / "inputs-plan.json").read_text())
    meta = next(row for row in plan["metadata"] if row.get("snapshot") == "20261214.053025"
                and row.get("namespace") == "snapshots")
    blob = urllib.request.urlopen(meta["primary"], timeout=25).read()
    if hashlib.sha256(blob).hexdigest() != meta["digest"]:
        raise ValueError("Compiler runtime metadata SHA256 mismatch")
    row = next(row for row in ET.fromstring(gzip.decompress(blob))
               if row.findtext("{*}name") == "compiler-rt" and row.findtext("{*}arch") == "x86_64")
    url = f"{base}/{row.find('{*}location').get('href')}"
    rpm = work / "rpms" / url.rsplit("/", 1)[1]
    run(["curl", "-fsSL", "--max-time", "90", "-o", rpm, url])
    digest = row.find("{*}checksum")
    if sha(rpm, digest.get("type")) != digest.text:
        raise ValueError("Compiler runtime RPM SHA256 mismatch")
    support = work / "instrumentation-support"
    support.mkdir(exist_ok=True)
    shutil.copytree(root / "usr/lib64/clang/22", support / "usr/lib64/clang/22",
                    symlinks=True, dirs_exist_ok=True)
    with sp.Popen(["rpm2cpio", str(rpm)], stdout=sp.PIPE) as stream:
        run(["bwrap", "--unshare-user", "--ro-bind", "/", "/", "--dev", "/dev",
             "--bind", support, support, "--chdir", support, "--", "/usr/bin/cpio", "-idum",
             "--quiet", "--no-absolute-filenames", "--no-preserve-owner"], stdin=stream.stdout)
        if stream.wait():
            raise RuntimeError("Could not unpack compiler-rt")
    archive = support / "usr/lib64/clang/22/lib/x86_64-tizen-linux-gnu/libclang_rt.profile.a"
    legacy = archive.parent.parent / "linux/libclang_rt.profile-x86_64.a"
    if not archive.is_file() and legacy.is_file():
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.symlink_to("../linux/libclang_rt.profile-x86_64.a")
    if not archive.is_file():
        raise ValueError("compiler-rt has no x86_64 profiling runtime archive")
    receipt("instrumentation-runtime.json", {"rpm": rpm.name, "url": url, "rpm_sha256": sha(rpm),
            "archive_sha256": sha(archive), "archive_path": str(archive.relative_to(support)),
            "package_archive_path": str(legacy.relative_to(support)), "scope": "G1 only"})
    (work / "instrumentation-runtime-ready").touch()


def extract_source():
    if (work / "source-ready").exists():
        return
    source.mkdir(exist_ok=True)
    # The published packaging commit already carries the changes exported as
    # GBS patches. Archive the resulting tree from the verified revision.
    dirs = run(["git", "-C", candidate, "ls-tree", "-d", "--name-only", revision],
               stdout=sp.PIPE, text=True).stdout.splitlines()
    dirs = [name for name in dirs if not name.startswith(".")]
    with sp.Popen(["git", "-C", str(candidate), "archive", revision, "--", *dirs],
                  stdout=sp.PIPE) as archive:
        run(["tar", "-xf", "-", "-C", source], stdin=archive.stdout)
        if archive.wait():
            raise RuntimeError("LLVM source archive failed")
    assets = source / "mlgo_verify_assets"
    assets.mkdir(exist_ok=True)
    for name in ("inliner", "regalloc", "runtime"):
        with tarfile.open(source / f"packaging/mlgo_{name}_x86_64.tar.gz") as archive:
            archive.extractall(assets, filter="data")
    run(["python3", "-B", source / "packaging/verify-mlgo-inputs.py", "--arch", "x86_64",
         "--checksums", source / "packaging/mlgo-input-checksums.json", assets])
    (work / "source-ready").touch()


def sandbox(cwd, *binds):
    runtime_overlay = []
    if str(cwd).endswith("/build-g1"):
        if not (work / "instrumentation-runtime-ready").is_file():
            raise ValueError("Prepare the snapshot compiler-rt before configuring G1")
        runtime_overlay = ["--ro-bind", work / "instrumentation-support/usr/lib64/clang/22", "/usr/lib64/clang/22"]
    return ["bwrap", "--unshare-user", "--unshare-pid", "--unshare-net", "--die-with-parent",
            "--clearenv", "--setenv", "LC_ALL", "C", "--setenv", "PATH", "/usr/bin:/bin",
            "--setenv", "HOME", "/tmp", "--setenv", "TMPDIR", "/tmp",
            "--ro-bind", root, "/", "--bind", source, inside,
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", *runtime_overlay, *binds,
            "--chdir", cwd, "--"]


def argv():
    line = next(line for line in worker.read_text().splitlines() if "+ cmake -G Ninja -DTIZEN=1 " in line)
    return shlex.split(line.split("+ ", 1)[1])


if __name__ == "__main__":
    packages()
    extract_source()
    info = {}
    for program in ("clang", "ld.lld", "cmake", "ninja", "llvm-profdata", "python3"):
        info[program] = run([*sandbox(inside), program, "--version"], stdout=sp.PIPE,
                            stderr=sp.STDOUT, text=True).stdout.splitlines()[0]
    info["bootstrap_clang_sha256"] = sha(root / "usr/bin/clang-22")
    info["source"] = revision
    info["qb_cmake_argv"] = argv()
    receipt("llvm-root-tools.json", info)
    print(json.dumps({key: value for key, value in info.items() if key != "qb_cmake_argv"}, indent=2))
