"""Run local x86_64 Chromium RPM comparisons using the published timing commits."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

from benchmark import sample
from prepare import evidence, receipt, run, work

items = {"T": "1724232c54a704e69fbc7e321d81f5cd5deaac23",
         "G": "d51652eb47a2e10766135ae5bc6e4e3df2304a34"}
repo = work / "chromium"
project = "tizen_unified_dev_standard"
base_prefix = "https://download.tizen.org/snapshots/TIZEN/Tizen"
profile = base_prefix + "/Tizen-Unified-Dev/tizen-unified-dev_20261127.020800/repos/standard/packages"
base = base_prefix + "/Tizen-Base-Dev/tizen-base-dev_20261214.053025/repos/standard/packages"
timing = re.compile(r"(?m)^(?:\[\s*\d+s\]\s+)?CHROMIUM_NINJA_TIMING_BEGIN v1\s*\n.*?CHROMIUM_NINJA_TIMING_END[^\n]*", re.S)


def build_conf():
    dest = work / "chromium-build.conf"
    metadata = urllib.request.urlopen(profile + "/repodata/repomd.xml", timeout=25).read()
    loc = next(node for node in ET.fromstring(metadata) if node.get("type") == "build")
    checksum = loc.find("{*}checksum")
    url = profile + "/" + loc.find("{*}location").get("href")
    packed = urllib.request.urlopen(url, timeout=25).read()
    if hashlib.new(checksum.get("type"), packed).hexdigest() != checksum.text:
        raise ValueError("Unified-Dev build.conf digest mismatch")
    body = gzip.decompress(packed)
    dest.write_bytes(body)
    receipt("chromium-repositories.json", {"profile": profile, "base": base, "build_conf": url,
            "build_conf_sha256": hashlib.sha256(body).hexdigest(), "source": items, "jobs": 6})
    return dest


def build(name, serial):
    revision = items[name]
    root = work / f"full-{serial}-{name}"
    for attempt in range(2, 1000):
        if not root.exists():
            break
        root = work / f"full-{serial}-{name}-attempt-{attempt}"
    root.mkdir()
    source = root / "source"
    run(["git", "clone", "--shared", "--no-checkout", "--no-tags", repo, source])
    run(["git", "-C", source, "sparse-checkout", "set", "packaging"])
    run(["git", "-C", source, "checkout", "--detach", revision])
    configuration = root / "gbs.conf"
    scratch = root / "tmp"
    scratch.mkdir()
    gbsroot = root / "gbs-root"
    conf = build_conf()
    overlay = work / "l3-llvm-overlay"
    state = json.loads((evidence / "state.json").read_text())
    use_l3 = name == "T" and state["full-variant"]["status"] == "L3"
    if use_l3 and not (overlay / "repodata" / "repomd.xml").is_file():
        raise ValueError("Selected L3 RPM overlay is missing its repository metadata")
    repository_order = "repo.e3,repo.profile,repo.base" if use_l3 else "repo.profile,repo.base"
    configuration.write_text(f"""[general]
profile = profile.{project}
buildroot = {gbsroot}
tmpdir = {scratch}

[profile.{project}]
buildconf = {conf}
repos = {repository_order}

[repo.profile]
url = {profile}

[repo.base]
url = {base}
""" + (f"\n[repo.e3]\nurl = file://{overlay}\n" if use_l3 else ""))
    before = sample(tuple(range(os.cpu_count() or 1)))
    start = time.monotonic()
    out = root / "gbs.log"
    cmd = ["gbs", "-c", configuration, "build", "-A", "x86_64", "-B", gbsroot,
           "-c", revision, "--threads=1", "--style=tar", "--no-patch-export",
           "--fallback-to-native", "--spec", "chromium-efl.spec",
           "--define", "jobs 6", "--define", "_smp_mflags -j6",
           "--define", "_costomized_smp_mflags -j6", source]
    with out.open("wb") as stream:
        res = sp.run([str(x) for x in cmd], cwd=source, stdout=stream, stderr=sp.STDOUT,
                     env={**os.environ, "TMPDIR": str(scratch), "XDG_CACHE_HOME": str(root / "cache")})
    after = sample(tuple(range(os.cpu_count() or 1)))
    found = []
    for path in gbsroot.glob("local/repos/**/chromium-efl*/log.txt"):
        text = path.read_text(errors="replace")
        if "started \"build chromium-efl.spec\"" in text:
            found.append((path, text))
    if found:
        log, text = max(found, key=lambda entry: entry[0].stat().st_mtime)
    else:
        log, text = out, out.read_text(errors="replace")
    match = timing.search(text)
    if match:
        (evidence / f"full-{serial}-{name}-timing.txt").write_text(match[0] + "\n")
    aux = [line for line in text.splitlines() if (
          any(mark in line for mark in (" cumulate ", " keeping ", " + ninja ", " + ./tizen_src/build/gn_chromiumefl.sh ", " finished \"build"))
          or ("clang version" in line) or ("LLD " in line))]
    (evidence / f"full-{serial}-{name}-worker-selection.txt").write_text("\n".join(aux) + "\n")
    worker_wall = re.findall(r'^\[\s*(\d+)s\].*finished "build chromium-efl\.spec"', text, re.M)
    ninja_target = next((line.partition(" + ninja ")[2] for line in aux if " + ninja " in line), "")
    result = {"status": "PASS" if res.returncode == 0 and match and worker_wall and ninja_target else "FAIL",
              "variant": name, "source": revision, "launcher_wall_seconds": time.monotonic() - start,
              "wall_seconds": int(worker_wall[-1]) if worker_wall else None, "ninja_argv": ninja_target,
              "argv": list(map(str, cmd)), "returncode": res.returncode, "worker_log": str(log),
              "timing": bool(match), "environment": {"before": before, "after": after}, "llvm_variant": "L3 RPM" if use_l3 else ("T3" if name == "T" else "G")}
    receipt(f"full-{serial}-{name}.json", result)
    if result["status"] != "PASS":
        raise RuntimeError(f"Full Chromium {name}: incomplete build or timing output ({log})")
    # GBS removes a successful %build tree when permitted by its existing
    # build-root rules. The unprivileged account removes only stage-owned
    # outputs that remain writable, preserving the successful timing receipt.
    leftovers = [path for path in gbsroot.glob("local/BUILD-ROOTS/*/home/abuild/rpmbuild/BUILD/*/out.chrome.*")
                 if path.is_dir() and not path.is_symlink()]
    for path in leftovers:
        if path.resolve().is_relative_to(root.resolve()) and path.stat().st_uid == os.getuid():
            try:
                shutil.rmtree(path)
            except PermissionError as err:
                print(f"Build output requires cleanup by its owner: {err}", flush=True)
    if any(path.exists() for path in leftovers):
        receipt(f"full-{serial}-{name}-cleanup.json", {"remaining": [str(x) for x in leftovers if x.exists()]})
        print("Previous stage output remains in its isolated GBS root; the next build will recheck available disk.", flush=True)
    return result


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
