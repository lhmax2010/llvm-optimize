"""Validate the E3 assets before removing its three regenerable build trees."""
import os
from pathlib import Path
import re
import shutil

from common import evidence, free, keep, now, old, prior, read, run, save, sha, source, workspace

keep.mkdir(exist_ok=True)
builds = [source / name for name in ("build-g1", "build-pgo", "build-l3")]
l0 = read(prior, "L0-compiler.json")
l3 = read(prior, "L3-compiler.json")
g3 = read(prior, "G2-G3.json")
required = [
    ("L0-clang", old / "compilers/L0/clang", l0["sha256"]),
    ("L3-clang", old / "compilers/L3/clang", l3["sha256"]),
    ("L3-clang-with-relocs", builds[2] / "experiment-clang-relocs", l3["rewrite"]["input_sha256"]),
    ("E3-clang.profdata", old / "train/E3-clang.profdata", g3["profdata"]["sha256"]),
    ("E3-clang.fdata", old / "train/E3-clang.fdata", l3["rewrite"]["profile_sha256"]),
    ("G-clang", workspace / "archive/task237/local/bin-G/clang", "b8af43dd56616b3eddc5c218833cabf4281c3ebfca63c8cb3a31ad694436dca5"),
    ("product-g4-compdb.json", builds[1] / "experiment-reference-compdb.json", None),
    ("L3-final-manifest.json", builds[2] / "experiment-manifest/llvm-profiles.manifest",
     l3["rewrite"]["profile_manifest_sha256"]),
]
proof = {}
for name, original, expected in required:
    dest = keep / name
    if not dest.exists():
        os.link(original, dest)
    digest = sha(dest)
    if (expected and digest != expected) or (original.exists() and sha(original) != digest):
        raise ValueError(f"Retained identity mismatch: {name}")
    proof[name] = {"path": str(dest.relative_to(workspace)), "source": str(original.relative_to(workspace)),
                   "bytes": dest.stat().st_size, "sha256": digest}
for ref, field in [(prior / "chromium-training-inputs.json", None),
                   (workspace / "archive/task237/local/chromium-inputs.json", None),
                   (workspace / "archive/task229/report/tools/bolt/results/task229/manifest.json", "inputs")]:
    rows = read(ref.parent, ref.name)
    if field:
        rows = rows[field]
    if any(sha(row["path"]) != row["sha256"] for row in rows):
        raise ValueError(f"Changed input in {ref}")
    proof[ref.name + ":" + str(len(rows))] = {"path": str(ref.relative_to(workspace)), "count": len(rows), "sha256": sha(ref)}
save("preserved.json", proof)

mounts = run("findmnt", "-rn", "-o", "TARGET", capture_output=True, text=True).stdout.splitlines()
before = free()
removed = []
for path in builds:
    if not path.exists():
        continue
    actual = path.resolve(strict=True)
    if actual != path or actual.parent != source or any(Path(m).is_relative_to(actual) for m in mounts):
        raise ValueError(f"Unsafe cleanup target: {path}")
    if os.stat(path).st_uid != os.getuid():
        raise ValueError(f"Cleanup target belongs to a different user: {path}")
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            for item in (proc / "cwd", *list((proc / "fd").iterdir())):
                try:
                    out = Path(os.readlink(item).removesuffix(" (deleted)"))
                    if out.is_absolute() and out.is_relative_to(path):
                        raise ValueError(f"Cleanup target in use: {path}, PID {proc.name}")
                except OSError:
                    continue
        except OSError:
            continue
    size = int(run("du", "-sx", "-B1", path, capture_output=True, text=True).stdout.split()[0])
    row = {"path": str(path.relative_to(workspace)), "allocated_bytes": size, "before_bytes": free()}
    run("rm", "-rf", "--one-file-system", "--", path)
    row["after_bytes"] = free()
    removed.append(row)
save("cleanup.json", {"at": now(), "before_bytes": before, "after_bytes": free(), "removed": removed,
                      "task240_complete_through": "E3 result",
                      "task240_controller": "disk-only wait stopped to serialize task 241"})
print(f"Cleanup {before} -> {free()} bytes")
