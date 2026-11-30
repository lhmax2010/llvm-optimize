import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

A = Path(__file__).resolve().parent
W = A.parents[1]
B = W.with_name(W.name + "-bolt")
SKILL = B / "tools/skills/tizen-llvm-offline-profile/scripts"
sys.path.insert(0, str(SKILL))
from replay_bolt_packaging import load_helper, replay

G4 = W / "archive/task160/run/G4"
P = G4 / "shipping-payload/usr"
ROOT = G4 / "gbs-root/local/BUILD-ROOTS/scratch.x86_64.0"
BOLT = W / "archive/task160/run/G-profiles/clang-bolt-qualified"
META = json.loads((W / "archive/task166/C/variants.json").read_text())
DEBINFO = W / "temp/keep-baselines/qb-1232862-1232863/1232863/x86_64/rpms/clang-debuginfo-22.1.8-2.1.x86_64.rpm"
RUN = A / sys.argv[1]
RUN.mkdir()
compiler_names = {"ordinary-clang-22", "clang.candidate", "same-clang", "clang-22"}
loader = ROOT / "usr/lib64/ld-linux-x86-64.so.2"
host_tools = {k: ROOT / "usr/bin" / k for k in ("eu-strip", "cmake", "readelf")}
llvm_tools = {"llvm-strip", "llvm-symbolizer", "llvm-objcopy"}

candidate_helper = A / "candidate/assets/clang-bolt-helper.py"
helper = load_helper(candidate_helper)
native_call = helper.call

def routed_call(argv, log, cwd=None, timeout=300):
    args = list(map(str, argv))
    name = Path(args[0]).name
    actual = args
    libdir = [ROOT / "usr/lib64"]
    if name in compiler_names:
        actual = ["/usr/bin/bwrap", "--ro-bind", str(ROOT), "/", "--tmpfs", "/home", "--ro-bind", str(W), str(W),
                  "--bind", str(RUN), str(RUN), "--proc", "/proc", "--dev", "/dev",
                  "--tmpfs", "/tmp", "--chdir", str(cwd or W), "--", *args]
    elif name in host_tools or name in llvm_tools:
        executable = host_tools.get(name, args[0])
        if name in llvm_tools:
            libdir.insert(0, P / "lib64")
        actual = [str(loader), "--inhibit-cache", "--library-path", ":".join(map(str, libdir)),
                  "--argv0", str(executable), str(executable), *args[1:]]
    with (RUN / "commands.jsonl").open("a") as f:
        f.write(json.dumps({"product_argv": args, "executed_argv": actual,
                            "log": str(log), "cwd": str(cwd)}) + "\n")
    return native_call(actual, log, cwd=cwd, timeout=timeout)

helper.call = routed_call
gen = RUN / "source"
gen.mkdir()
for source in ("llvm", "compiler-rt"):
    (gen / source).symlink_to(G4 / "source" / source, target_is_directory=True)
build = gen / "build"
(build / "lib64/clang").mkdir(parents=True)
(build / "lib64/clang/22").symlink_to(P / "lib64/clang/22", target_is_directory=True)
(build / "include").symlink_to(P / "include", target_is_directory=True)
(build / "bin").symlink_to(P / "bin", target_is_directory=True)
stage = RUN / "V3-input"
stage.mkdir()
ordinary = stage / "ordinary-clang-22"
ordinary.symlink_to(BOLT.parent / "clang-with-relocs")
p = RUN / "ordinary-install/usr/bin"
p.mkdir(parents=True)
# Use a local installation fixture containing the exact ordinary installed compiler.
os.link(P / "bin/clang-22", p / "clang-22")
(p / "clang").symlink_to("clang-22")
assert helper.digest(BOLT) == META["V3"]["sha256"]
for name, path in {**host_tools, **{n: build / "bin" / n for n in sorted(llvm_tools)}}.items():
    helper.call([str(path) if name in llvm_tools else name, "--version"], RUN / (name + "-version.txt"), timeout=20)
print("V3 replay begins", flush=True)
result = replay(helper, BOLT, ordinary, p.parents[1], build, RUN / "V3")
result["helper_sha256"] = helper.digest(candidate_helper)
result["strip_tool_sha256"] = helper.digest(build / "bin/llvm-strip")
helper.save(RUN / "V3/packaging-replay.json", result)
print("V3 post-rewrite packaging replay PASS", flush=True)
print("V1 packaged re-strip/replay begins", flush=True)
base = Path(META["V1"]["clang"])
assert helper.digest(base) == META["V1"]["sha256"]
v1 = RUN / "V1"
v1.mkdir()
cand = v1 / "clang.candidate"
shutil.copy2(base, cand)
helper.call([build / "bin/llvm-strip", "--strip-all", cand], v1 / "identity.strip.log", timeout=600)
assert helper.digest(base) == helper.digest(cand), "V1 raw re-strip changed file bytes"
old = load_helper(A / "original-helper.py")
old.verify_strip_layout(base, cand)
layout = helper.verify_strip_layout(base, cand)
print(json.dumps({"V1_RAW_BOLT_STRIP_LAYOUT_PASS": layout, "sha256": helper.digest(cand),
                  "whole_file_equal": True, "old_gate": "PASS"}), flush=True)
debug = v1 / "clang-22.debug"
with subprocess.Popen(["/usr/bin/rpm2cpio", DEBINFO], stdout=subprocess.PIPE) as rpm:
    unpack = subprocess.run(["/usr/bin/cpio", "-i", "-d", "--quiet",
                             "./usr/lib/debug/usr/bin/clang-22.debug"],
                            stdin=rpm.stdout, cwd=v1, capture_output=True)
    (v1 / "debug-extraction.log").write_bytes(unpack.stdout + unpack.stderr)
    unpack.check_returncode()
    rpm.stdout.close()
    assert rpm.wait() == 0
(v1 / "usr/lib/debug/usr/bin/clang-22.debug").rename(debug)
crc = helper.debug_crc(debug)
helper.verify_debuglink(cand, debug, crc)
baseline = v1 / "installed-baseline.json"
helper.installed_baseline(Path(META["V1"]["root"]), baseline)
helper.installed_security(baseline, cand)
elf = helper.ELF(cand)
try:
    elf.audit(final=True)
finally:
    elf.close()
# Recreate the packaging debuglink on a private copy using its shipped debug file.
relinked = v1 / "clang.debuglink-replay"
shutil.copy2(cand, relinked)
helper.call([build / "bin/llvm-objcopy", "--remove-section=.gnu_debuglink", relinked],
            v1 / "debuglink-fixture.log", timeout=600)
link_layout = helper.debuglink_layout(relinked)
helper.call([build / "bin/llvm-objcopy", "--add-gnu-debuglink=" + str(debug), relinked],
            v1 / "add-debuglink.log", timeout=600)
assert helper.debuglink_layout(relinked) == link_layout
helper.verify_debuglink(relinked, debug, crc)
helper.installed_security(baseline, relinked)
security = helper.security_compare(base, cand, ignore_paths=True)
tiny = helper.tiny_gate(str(base), str(cand), v1 / "preinstall-gate", str(build / "lib64/clang/22"))
real = helper.real_gate(base, cand, build, v1 / "preinstall-real", build / "lib64/clang/22")
helper.save(v1 / "packaging-replay.json", {"status": "PASS", "layout": layout,
    "whole_file_equal": True, "sha256": helper.digest(base), "old_gate": "PASS",
    "debuglink_crc32": crc, "relinked_sha256": helper.digest(relinked),
    "debug_sha256": helper.digest(debug), "security": security, "tiny": tiny, "real": real,
    "helper_sha256": helper.digest(candidate_helper)})
print("V1 prepackaging replay PASS", flush=True)
