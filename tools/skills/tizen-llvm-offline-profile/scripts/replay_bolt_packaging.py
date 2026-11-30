#!/usr/bin/env python3
"""Run the candidate helper's post-rewrite steps on existing ELF binaries."""

import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import sys


def load_helper(path):
    spec = importlib.util.spec_from_file_location("release_bolt_helper", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def replay(helper, rewritten, ordinary, installed_root, build, work, run_debug=True):
    work.mkdir()
    shutil.copy2(rewritten, work / "clang.bolt")
    candidate = work / "clang.candidate"
    baseline = work / "installed-baseline.json"
    resource = build / "lib64/clang/22"

    helper.installed_baseline(installed_root, baseline)
    root_before = helper.root_snapshot(installed_root)
    debug = helper.separate_debug_symbols(build, work) if run_debug else None
    identity = helper.strip_all(build / "bin/llvm-strip", work / "clang.bolt", candidate,
                                work / "identity.json")
    identity["strip_layout"] = helper.verify_strip_layout(rewritten, candidate)
    print(json.dumps({"BOLT_STRIP_LAYOUT_PASS": identity["strip_layout"]}), flush=True)
    identity = helper.adjust_rpath(candidate, baseline, work, identity)
    if debug is not None:
        identity = helper.add_debuglink(build, work, identity, debug)
        helper.verify_debug_identity(identity, candidate)

    security = helper.security_compare(ordinary, candidate, ignore_paths=True)
    tiny = helper.tiny_gate(str(ordinary), str(candidate), work / "preinstall-gate",
                            str(resource))
    real = helper.real_gate(ordinary, candidate, build, work / "preinstall-real", resource)
    root = helper.compare_root(installed_root, root_before, work / "install-after-pipeline.json")
    result = {"status": "PASS", "identity": identity, "security": security,
              "tiny": tiny, "real": real, "root": root}
    helper.save(work / "packaging-replay.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("helper", "rewritten", "ordinary", "installed-root", "build", "work"):
        parser.add_argument("--" + key, type=lambda value: Path(value).absolute(), required=True)
    parser.add_argument("--release", action="store_true", help="Use the no-debuginfo release path.")
    args = parser.parse_args()
    helper = load_helper(args.helper)
    result = replay(helper, args.rewritten, args.ordinary, args.installed_root,
                    args.build, args.work, run_debug=not args.release)
    result["helper_sha256"] = helper.digest(args.helper)
    result["strip_tool_sha256"] = helper.digest(args.build / "bin/llvm-strip")
    helper.save(args.work / "packaging-replay.json", result)


if __name__ == "__main__":
    main()
