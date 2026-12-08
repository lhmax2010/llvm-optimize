# Tizen LLVM Batch 2 — Codex confirmation review 202

Reviewer: OpenAI Codex. Release `ada4be696e5d4553d592f5cf8ecadf31b8522a81`, compared with `75ba111088926a9c08771d30e5888d9896299041`. All product line numbers below refer to the release. The original consumed-argument reproduction is fixed. Three other cases still let the gate certify the wrong result. I also observed a false rejection and a subprocess cleanup regression. The appendix gives the exact commands, inputs, controls, and observed results for all five findings.

## Correctness findings

1. **Major · OBSERVED — a non-default compiler-rt compile using PGO can pass.** The Ninja fixture has a valid profiled main compile, an unprofiled runtime compile, and a non-default zero-input custom edge compiling with the selected profile to `compiler-rt/bad.o`. The release scan returned **3 compiles, 2 profiled main compiles, 1 runtime compile, 0 violations**. That satisfies both success conditions in `verify_pgo_ninja`. The supplemental commands query recovers the command but drops its declared target. On a clean graph the placeholder pass then rewrites the missing output operand of `-o` to a temporary `driver-input.o`. Both sources of runtime ownership have been lost. **Fix:** retain declared outputs and rule identity for supplemental edges, including multi-output edges. Substitute only missing input operands. Classify the compile against its original outputs. Test the optional runtime edge with and without PGO. **Location:** `packaging/clang-bolt-helper.py:382–388,479–485,547–556,625–636,651–656`. **Reproduction:** appendix 1.

2. **Major · OBSERVED — replay can use different shell state from the real compile.** A shell export in the preceding command segment instructed Clang to remove the profile flag. The real Tizen driver, run through the shell with `-###`, exited 0 and emitted one cc1 job without a profile-use path. The gate reported **1 profiled compile, 0 violations**. Its environment check sees inline assignments but skips the prior export. In a separate reproduction, `cd compiler-rt && cd .. && clang -c a.cpp -o main.o` under a main C++ rule was counted as an unprofiled runtime compile. Visiting a runtime directory sets a flag that remains set after leaving it. **Fix:** reject compiler-bearing command sequences whose environment, launcher, or working directory cannot be reconstructed. Compute ownership independently at each compiler invocation from its effective cwd and original outputs. Test both sequences with valid main/runtime control rows. **Location:** `packaging/clang-bolt-helper.py:291–326,371–375,491–522`. **Reproductions:** appendix 2a and 2b.

3. **Major · OBSERVED — ignoring SIGCHLD can turn a real driver error into success.** For a profiled C++ compile with `-stdlib=invalid`, Tizen clang 22.1.8 printed an error and a cc1 job, then exited 1. Under the default SIGCHLD disposition the gate rejected the command. Under inherited `SIG_IGN` it reported **1 profiled compile, 0 violations**. Linux can auto-reap the child in this mode. The Python subprocess waiter then loses its true exit status. The older supervised tool path explicitly handles this disposition. **Fix:** establish waitable children in the main thread before launching workers. Restore the prior disposition after all active workers and children have been reaped, on success and failure. Add the real-driver test under both dispositions and assert restoration. **Location:** `packaging/clang-bolt-helper.py:337–345,393–399,526–539,1258–1267`. **Reproduction:** appendix 3.

4. **Major · OBSERVED — cancellation does not interrupt an active probe, and timeout can leave a descendant running.** I invoked the first-signal handler after an owned probe started. The cancel latch was set, the active session was empty, and the probe slept to completion and returned 0. In a separate timeout test the direct child was killed, but its child wrote a completion marker after the helper raised `TimeoutExpired`. The CLI still gives cancellation precedence in its final exit status. **ASSUMED production impact:** cancellation of a slow driver can be delayed by the remaining probe budget. A launcher that forks can leave work behind. The tests establish both mechanisms, not their frequency on QB. **Fix:** have the main thread supervise the parallel probes, track all active sessions, stop dispatch on cancellation or timeout, and reap active work under a common deadline. Test a first signal during execution, a second signal, and an owned descendant. The existing single-active-session supervisor cannot safely be called concurrently unchanged. **Location:** `packaging/clang-bolt-helper.py:337–345,526–540,1207–1234,3113–3122`. **Reproductions:** appendix 4a and 4b.

5. **Moderate · OBSERVED — a valid profiled compile is rejected when a dependency target looks like a profile option.** With `P` the selected profile, `clang -MD -MT -fprofile-instr-use=P -fprofile-instr-use=P -c a.cpp -o main.o` contains one dependency-target operand and one effective profile-use option. The real driver exited 0. Its single cc1 job contained the chosen profile-use path exactly once and preserved the other token as the operand of `-MT`. The gate reported one violation. Its emitted-option scan also counts the literal dependency target. The existing positive fixture omits `-MD`, so it misses the case where this operand survives into cc1. **Fix:** distinguish cc1 options from their values when collecting profiling controls, using the LLVM 22 option grammar or a driver differential that preserves unrelated operands. Test both the accepted two-token case with dependency emission enabled and the rejected case with only the consumed token. **Location:** `packaging/clang-bolt-helper.py:405–421,558–565`. **Reproduction:** appendix 5.

## Checks that passed

- **OBSERVED — scope and release separation.** The Git tree diff from `75ba1110` to the release changes only `packaging/llvm.spec` and `packaging/clang-bolt-helper.py`. The spec changes carry the selected build directory through build, install, conversion, and post. The helper changes implement the requested selection, reuse, graph/driver, provider, and diagnostic changes. The release parent is `d690b3a1`. READY changes one manifest status line. QB changes the helper and spec. The tested helper blob is `bd4de691c8d9fde7cbae5ac0cf7ed5cb586cd415`, identical to the release object.
- **OBSERVED — ordinary driver controls.** All eight new driver tests and seven non-compiling 201 fixtures passed in the confirmation review. They cover the 13 former option spellings, Ninja-expanded response files, supported wrapper examples, non-default targets, ordinary driver errors, missing/multiple cc1 jobs on known compile rules, runtime checks, and one/two versus three link profile options. Leftover response-file tokens fail explicitly. For a missing planned in-tree runtime driver the code substitutes the configured bootstrap compiler; that pre-build probe establishes the substitute's interpretation. The pool has at most four concurrent workers and shares a deadline with Ninja graph extraction. The expired-budget test passes. Finding 4 concerns probes already in flight.
- **OBSERVED — other 201 fixes.** A changed profdata digest is rejected before reuse both before and after cleanup. The same digest is accepted. Enabled and baseline builds use separate directories. The original real provider passes, and unexpected undefined symbols at the approved archive path are reported. A row/document status conflict fails. The build-root diagnostic labels the supplied argument as actual and the environment value as expected. See `packaging/clang-bolt-helper.py:149–152,225–238,666–672,829–859,896–906` and `packaging/llvm.spec:14,38,458–469`.
- **OBSERVED — no project macro on all three architectures.** Independent Tizen RPM 4.14.1 expansions of the release and Batch 1 matched for x86_64, aarch64, and armv7l in both T and D configurations with default switches. Build, install, and install-post were compared after removing blank lines and the documented notice. The author's archived release matrix covers 144 unset-macro combinations. No package build was run for this review.

## Reproduction appendix

Run the following block as one shell command sequence. It verifies the release helper blob, uses the retained Tizen driver and project-T profile, and creates the complete Ninja graph and empty C++ input in a temporary directory. The real compiler is called only for driver planning. Finding 4 uses short-lived, test-owned processes; 4a invokes the first-signal handler directly so it can observe the in-flight probe independently of the final CLI exit code. I reran this exact block before saving the report.

```bash
cd /home/linhao/Toolchain/development/llvm-optimize
env -u CCC_OVERRIDE_OPTIONS -u FORCE_CLANG_DIAGNOSTICS_CRASH \
  PGO_HELPER="$PWD/archive/task202/product/packaging/clang-bolt-helper.py" \
  TIZEN_CLANG="$PWD/archive/task198/verify/installed-fixture/usr/bin/clang" \
  TIZEN_PROFDATA="$PWD/archive/keep-196/profiles/T-clang.profdata" \
  TMPDIR="$PWD/temp" PATH="$PWD/archive/task202/verify/bin:$PATH" python3 -B - <<'PY'
import os, shlex, signal, subprocess, sys, tempfile, threading, time
from pathlib import Path

sys.path.insert(0, 'archive/task202')
from test_driver_gate import CLANG, HELPER, PROFILE, h

blob = subprocess.check_output(['git', 'hash-object', str(HELPER)], text=True).strip()
assert blob == 'bd4de691c8d9fde7cbae5ac0cf7ed5cb586cd415'
assert PROFILE.is_file()
flag = '-fprofile-instr-use=' + str(PROFILE)
base = ['-c', 'a.cpp', '-o', 'main.o']
def command(*args):
    return shlex.join([str(CLANG), *args])
def counts(r):
    return tuple(r[k] for k in ('profile_use', 'runtime_compile', 'violation_count'))

with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    (d/'a.cpp').touch()
    (d/'compiler-rt').mkdir()
    def scan(cmd):
        row = dict(command=cmd, directory=tmp, output='main.o', rule='CXX_COMPILER__main')
        return h.scan_pgo_commands([row], PROFILE)
    def plan(args):
        return subprocess.run([str(CLANG), '-###', *args], cwd=d, capture_output=True, text=True)
    def cc1(result):
        return [job for line in result.stderr.splitlines() if line.startswith(' "')
                for job in [shlex.split(line)] if job[1:2] == ['-cc1']]
    cc1path = '-fprofile-instrument-use-path=' + str(PROFILE)

    # 1. The fixture has one .cpp input, no output files, and no default dependency on bad.o.
    (d/'build.ninja').write_text(f"""rule main
  command = {CLANG} {flag} -c a.cpp -o main.o
rule rt
  command = {CLANG} -c a.cpp -o compiler-rt/good.o
rule optional
  command = {CLANG} {flag} -c a.cpp -o compiler-rt/bad.o
build main.o: main a.cpp
build compiler-rt/good.o: rt a.cpp
build compiler-rt/bad.o: optional
default main.o compiler-rt/good.o
""")
    generated = set()
    end = time.monotonic() + 30
    rows = h.ninja_graph(d, d, end, generated)
    r = h.scan_pgo_commands(rows, PROFILE, end, generated, d, d)
    print('1:', r['compile'], counts(r))
    assert (r['compile'], counts(r)) == (3, (2, 1, 0))

    # 2a. Send the same export and arguments through the shell in driver-only mode.
    prefix = 'export ' + shlex.quote('CCC_OVERRIDE_OPTIONS=x' + flag) + ' && '
    real = subprocess.run(['/bin/sh', '-c', prefix + command('-###', flag, *base)],
                          cwd=d, text=True, capture_output=True)
    jobs = cc1(real)
    r = scan(prefix + command(flag, *base))
    print('2a:', real.returncode, len(jobs), cc1path in jobs[0], counts(r))
    assert real.returncode == 0 and len(jobs) == 1 and cc1path not in jobs[0]
    assert counts(r) == (1, 0, 0)
    # 2b. Same working directory at compilation as at entry.
    r = scan('cd compiler-rt && cd .. && ' + command(*base))
    print('2b:', counts(r))
    assert counts(r) == (0, 1, 0)

    # 3. Default versus inherited ignored SIGCHLD in this isolated test process.
    args = ['-stdlib=invalid', flag, *base]
    saved = signal.signal(signal.SIGCHLD, signal.SIG_DFL)
    try:
        real = plan(args)
        ordinary = counts(scan(command(*args)))
        signal.signal(signal.SIGCHLD, signal.SIG_IGN)
        ignored = counts(scan(command(*args)))
    finally:
        signal.signal(signal.SIGCHLD, saved)
    print('3:', real.returncode, len(cc1(real)), ordinary, ignored)
    assert real.returncode == 1 and 'error: invalid library name' in real.stderr
    assert len(cc1(real)) == 1 and ordinary == (0, 0, 1) and ignored == (1, 0, 0)

    # 4a. Call the first-signal handler only after the owned probe is in flight.
    driver = d/'clang'
    driver.write_text('#!' + sys.executable + '\nimport pathlib,time\n'
                      'pathlib.Path("started").touch()\ntime.sleep(.35)\n')
    driver.chmod(0o700)
    def cancel_on_start():
        until = time.monotonic() + 3
        while not (d/'started').exists() and time.monotonic() < until:
            time.sleep(.005)
        if (d/'started').exists():
            h.record_cancel(signal.SIGTERM, None)
    t = threading.Thread(target=cancel_on_start)
    t.start()
    try:
        rc, _ = h.clang_dry_run(str(driver), (), d, None, time.monotonic()+4)
        t.join()
        print('4a:', rc, h._CANCEL_SIGNAL, h._ACTIVE_SESSION)
        assert rc == 0 and h._CANCEL_SIGNAL == signal.SIGTERM and h._ACTIVE_SESSION is None
    finally:
        t.join()
        h._CANCEL_SIGNAL = None

    # 4b. A short-lived child of the owned driver leaves a marker after direct-child timeout.
    child = 'import pathlib,time;time.sleep(.60);pathlib.Path("finished-later").touch()'
    driver.write_text('#!' + sys.executable + '\nimport subprocess,sys,time\n'
                      + 'subprocess.Popen([sys.executable,"-c",' + repr(child) + '])\n'
                      + 'time.sleep(1.5)\n')
    try:
        h.clang_dry_run(str(driver), (), d, None, time.monotonic()+.3)
    except subprocess.TimeoutExpired:
        assert not (d/'finished-later').exists()
    else:
        raise AssertionError('expected direct-child timeout')
    until = time.monotonic()+3
    while not (d/'finished-later').exists() and time.monotonic() < until:
        time.sleep(.01)
    print('4b: descendant completed after timeout:', (d/'finished-later').exists())
    assert (d/'finished-later').exists()

    # 5. One -MT operand and one genuine use of the selected profile.
    args = ['-MD', '-MT', flag, flag, *base]
    real = plan(args)
    jobs = cc1(real)
    r = scan(command(*args))
    print('5:', real.returncode, jobs[0].count(cc1path), counts(r))
    assert real.returncode == 0 and len(jobs) == 1 and jobs[0].count(cc1path) == 1
    assert jobs[0][jobs[0].index('-MT')+1] == flag and counts(r) == (0, 0, 1)
PY
```

Observed output (the tuple is profiled main compiles, runtime compiles, violations):

```text
SESSION_KILL_MODE=pidfd
1: 3 (2, 1, 0)
2a: 0 1 False (1, 0, 0)
2b: (0, 1, 0)
3: 1 1 (0, 0, 1) (1, 0, 0)
4a: 0 15 None
4b: descendant completed after timeout: True
5: 0 1 (0, 0, 1)
```

Style follow-ups: none.

not ready
