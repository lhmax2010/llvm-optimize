"""Package the qualified D profile pair in an isolated LLVM candidate."""
import json
import os
import shutil
import subprocess as sp
from pathlib import Path

from prepare import candidate, evidence, receipt, revision, run, sha, source, work, workspace

sysroot = work / "l3-rpm"
checkout = sysroot / "checkout"
export = sysroot / "export"
gbsroot = sysroot / "gbs-root"
snap = ("https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/"
        "tizen-base-dev_20261214.053025/repos/standard/")
profile = "tizen_base_dev_standard"


def main():
    sysroot.mkdir(exist_ok=True)
    import sys
    sys.path.insert(0, str(workspace / "archive/task239/report/tools/skills/tizen-llvm-offline-profile/scripts"))
    from prepare_host import repodata
    conf_receipt = repodata(snap, sysroot)
    export.mkdir(exist_ok=True)
    tmp = sysroot / "tmp"
    tmp.mkdir(exist_ok=True)
    if not checkout.exists():
        run(["git", "clone", "--shared", "--no-tags", "--no-checkout", candidate, checkout])
        run(["git", "-C", checkout, "sparse-checkout", "set", "packaging"])
        run(["git", "-C", checkout, "checkout", "--detach", revision])
    package = checkout / "packaging"
    assets = source / "build-l3" / "experiment-manifest"
    doc = json.loads((assets / "llvm-profiles.manifest").read_text())
    for row in doc["profiles"]:
        if row["project"] == "D":
            for key, old in (("profdata", "D-clang.profdata.xz"), ("bolt_profile", "D-clang.fdata.xz")):
                if key not in row:
                    continue
                item = row[key]
                shutil.copyfile(assets / item["file"], package / old)
                item["file"] = old
    (package / "llvm-profiles.manifest").write_text(json.dumps(doc, indent=2) + "\n")
    git = ["git", "-C", checkout, "-c", "maintenance.auto=false", "-c", "gc.auto=0",
           "-c", "user.name=Hao Lin", "-c", "user.email=hao.lin@samsung.com"]
    expected = sorted(["packaging/D-clang.fdata.xz", "packaging/D-clang.profdata.xz", "packaging/llvm-profiles.manifest"])
    if sp.check_output([str(a) for a in [*git,"rev-parse","HEAD"]], text=True).strip() == revision:
        run([*git, "add", *expected])
        run([*git, "commit", "-m", "Use Chromium training data in the Base-Dev experiment"])
    commit = run([*git, "rev-parse", "HEAD"], stdout=sp.PIPE, text=True).stdout.strip()
    delta = run([*git, "diff", "--name-only", revision, commit], stdout=sp.PIPE, text=True).stdout.splitlines()
    if sorted(delta) != expected:
        raise ValueError(f"L3 packaging includes unexpected changes: {delta}")
    configuration = sysroot / "gbs.conf"
    configuration.write_text(f"""[general]
profile = profile.{profile}
buildroot = {gbsroot}
tmpdir = {tmp}

[profile.{profile}]
buildconf = {sysroot / 'build.conf'}
repos = repo.base

[repo.base]
url = {snap}packages/
""")
    gbs = ["gbs", "-c", configuration]
    with (sysroot / "build.log").open("wb") as log:
        run([*gbs, "export", "--outdir-directly", "-o", export, "-c", commit,
             "--no-patch-export", "--fallback-to-native", "--spec", "llvm.spec"], stdout=log,
            stderr=sp.STDOUT, cwd=checkout)
        sources = gbsroot / "local" / "sources" / profile / "llvm-22.1.8-1"
        sources.mkdir(parents=True, exist_ok=True)
        for item in export.iterdir():
            if item.is_file() and not (sources / item.name).exists():
                os.link(item, sources / item.name)
        run([*gbs, "build", "-A", "x86_64", "-B", gbsroot, "-c", commit, "--style=tar",
             "--no-patch-export", "--fallback-to-native", "--spec", "llvm.spec", "--release", "1.240",
             "--threads=1", "--define", "jobs 6", "--define", "_smp_mflags -j6", checkout],
            stdout=log, stderr=sp.STDOUT, cwd=checkout,
            env={**os.environ, "TMPDIR": str(tmp), "XDG_CACHE_HOME": str(sysroot / "cache")})
    packages = sorted(gbsroot.glob("local/repos/*/x86_64/RPMS/*.rpm"))
    if not any(p.name.startswith("clang-22.1.8-") for p in packages):
        raise ValueError("L3 GBS build had no clang output in its RPM repo")
    overlay = work / "l3-llvm-overlay"
    overlay.mkdir(exist_ok=True)
    for path in packages:
        if not (overlay / path.name).exists():
            os.link(path, overlay / path.name)
    run(["createrepo_c", "--workers", "1", overlay])
    receipt("l3-rpms.json", {"source": commit, "build_conf": conf_receipt, "overlay": str(overlay),
            "packages": {path.name: sha(path) for path in packages}})


if __name__ == "__main__":
    main()
