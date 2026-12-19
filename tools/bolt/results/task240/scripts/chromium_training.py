"""Recover the fixed Chromium graph and prepare independent training inputs."""
import collections
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys

from prepare import evidence, receipt, run, work, workspace

old = workspace / "archive/task237/local"
source = work / "chromium"
revision = "93b0402cf7960845e1696727c4f23e8eee712a6f"
test_head = "d51652eb47a2e10766135ae5bc6e4e3df2304a34"
remote = "ssh://lhmax2025@review.tizen.org:29418/platform/framework/web/chromium-efl"
ref = "refs/heads/sandbox/lhmax2025/chromium-timing-20261215"


def checkout():
    if not (source / ".git").exists():
        run(["git", "init", "-q", source])
    git = ["git", "-C", source, "-c", "gc.auto=0", "-c", "maintenance.auto=false"]
    if sp.run([*git, "cat-file", "-e", f"{revision}^{{commit}}"]).returncode:
        run([*git, "fetch", "--no-tags", "--no-recurse-submodules", "--depth=3", remote, ref])
        got = run([*git, "rev-parse", "FETCH_HEAD"], capture_output=True, text=True).stdout.strip()
        if got != test_head:
            raise ValueError(f"Published timing branch changed: {got}")
    if not (source / "build" / "config").is_dir():
        run([*git, "checkout", "--detach", revision])
        sparse = sp.run([*git, "config", "--bool", "core.sparseCheckout"], capture_output=True, text=True)
        if sparse.stdout.strip() == "true":
            run([*git, "sparse-checkout", "disable"])
    got = run([*git, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if got != revision:
        raise ValueError(f"Wrong training source revision: {got}")


def configure():
    (work / "inputs").mkdir(exist_ok=True)
    (work / "sysroot").symlink_to(old / "sysroot") if not (work / "sysroot").exists() else None
    shutil.copyfile(old / "root-exec.sh", work / "root-exec.sh")
    cached = json.loads((old / "gn-argv.json").read_text())
    with (work / "chromium-gn.log").open("wb") as stream:
        run(["bash", "root-exec.sh", "/usr/bin/env",
            *(f"{key}={value}" for key, value in cached["exported"].items()),
            *cached["argv"]], stdout=stream, stderr=sp.STDOUT, cwd=work)


def choose(rules):
    tests = json.loads((old / "chromium-inputs.json").read_text())
    reject = {row["source"] for row in tests}
    if len(reject) != 40:
        raise ValueError("Chromium holdout must contain 40 distinct sources")
    db = json.loads(rules.text(rules.ninja + ["-t", "compdb", "-x", "cxx"]))
    worker = workspace / "archive/task236/local/1260642/x86_64/chromium.txt"
    built = set(re.findall(r"\] \[\d+/52103\] CXX (\S+)", worker.read_text()))
    families = [("blink", "third_party/blink/", 9), ("v8", "v8/", 2),
                ("base", "base/", 2), ("skia", "third_party/skia/", 2)]
    selected = []
    for name, prefix, count in families:
        choices = {}
        for row in db:
            src = row["file"].removeprefix("../")
            if (not src.startswith(prefix) or src in reject or row["output"] not in built
                    or not (source / src).is_file() or not src.endswith((".cc", ".cpp", ".cxx"))
                    or re.search(r"(?:unittests?|fuzzer|browsertest|perftest|/test/|/tests/)", src)
                    or not re.search(r"/clang\+\+\s", row["command"])):
                continue
            choices.setdefault(src, row)
        ordered = sorted(choices, key=lambda item: ((source / item).stat().st_size, item))
        if len(ordered) < 2 * count:
            raise ValueError(f"Not enough training candidates in {name}")
        ranks = ([0.52, .64, .72, .78, .83, .90, .94, .97, .995]
                 if name == "blink" else [.80, .98])
        for percentile in ranks:
            src = ordered[round((len(ordered) - 1) * percentile)]
            row = choices[src]
            row.update(id=f"train-{name}-{len(selected):02d}", component=name,
                       source=src, source_bytes=(source / src).stat().st_size, language="c++")
            row["pre_flags"] = rules.args_for(row)
            selected.append(row)
    unique = {row["source"] for row in selected}
    if len(unique) != 15 or unique & reject:
        raise ValueError("Training sources are not unique or overlap the holdout")
    receipt("chromium-training-selection.json", {"revision": revision, "holdout_count": len(reject),
            "counts": dict(collections.Counter(row["component"] for row in selected)), "rows": selected})
    (work / "chromium-picked.json").write_text(json.dumps(selected, indent=2) + "\n")


def release_worktree(output, inputs):
    for row in inputs:
        path = Path(row["path"]).resolve(strict=True)
        if not path.is_relative_to(work / "inputs") or path.stat().st_size != row["bytes"]:
            raise ValueError(f"Unexpected retained training input: {path}")
    if Path(output).name != output or not output.startswith("out.chrome."):
        raise ValueError(f"Unexpected Chromium output path: {output}")
    before = shutil.disk_usage(work).free
    generated = source / output
    if generated.is_dir() and not generated.is_symlink() and generated.resolve().parent == source:
        shutil.rmtree(generated)
    git = ["git", "-C", source, "-c", "gc.auto=0", "-c", "maintenance.auto=false"]
    run([*git, "sparse-checkout", "set", "packaging"])
    if not (source / ".git").is_dir() or (source / "build" / "config").is_dir():
        raise ValueError("Chromium worktree was not reduced to its packaging checkout")
    receipt("chromium-training-cleanup.json", {
        "revision": revision, "training_inputs": len(inputs), "before_bytes": before,
        "after_bytes": shutil.disk_usage(work).free, "mode": "retain git objects and restore on demand"})


if __name__ == "__main__":
    checkout()
    configure()
    os.chdir(work)
    spec = importlib.util.spec_from_file_location("chromium_inputs_237", old / "chromium-set.py")
    rules = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rules)
    choose(rules)
    sys.argv = [sys.argv[0]]
    rules.main()
    inputs = json.loads((work / "chromium-inputs.json").read_text())
    receipt("chromium-training-inputs.json", inputs)
    release_worktree(rules.output, inputs)
