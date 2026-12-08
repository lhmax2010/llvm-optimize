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
