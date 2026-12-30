"""Run from task246 under nice -n 19 ionice -c3.
Arguments are the group (own, up, more, opts) and job count (1 to 4).
Redirect the JSON lines to a file under r2-logs. Each compiler invocation
and its diagnostics are stored there as well. Paths use environment.json.
"""
import re, os, sys, json, subprocess as sp, concurrent.futures, resource
from pathlib import Path as P
log = P('r2-logs')
a = json.loads((log / 'environment.json').read_text())
tests = a['tests']
p = P(a['l1'])
assert sys.argv[1] in ('own', 'up', 'more', 'opts')
os.environ['TMPDIR'] = str(log.resolve())
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

def build(job):
    name, t, std, dbg, run, f = job
    out = log / (name + '-' + t + '-' + str(std) + ('-debug' if dbg else ''))
    args = [a['cc'], '-B/usr/bin/', '-B/usr/lib/x86_64-linux-gnu/', '-L/usr/lib/x86_64-linux-gnu', ('-std=gnu++' if name.startswith('up') else '-std=c++') + str(std), '-nostdinc++', *['-I' + d for d in a[t]], '-isystem', '/usr/include/x86_64-linux-gnu', '-I' + str(p / 'libstdc++-v3/testsuite/util'), '-O0', '-fdiagnostics-color=never', '-fmax-errors=3']
    if name.startswith('upopts'):
        import shlex
        opts = [arg for spec in re.findall('dg-options\\s+"([^"]*)"', P(f).read_text()) for arg in shlex.split(spec) if re.fullmatch('-(?:W[-=A-Za-z0-9]+|O[0123sg]?|pedantic|g|D_GLIBCXX_DEBUG)', arg)]
        args += opts
    if dbg:
        args += ['-D_GLIBCXX_DEBUG']
    if not run:
        args += ['-c']
    args += [str(f), '-o', str(out)]
    result = 'timeout'
    with open(str(out) + '.txt', 'w') as l:
        print(*args, file=l, flush=True)
        try:
            r = sp.run(args, stdout=l, stderr=sp.STDOUT, timeout=90)
            if r.returncode:
                result = 'compile:' + str(r.returncode)
            elif not run:
                result = 'compiled'
            else:
                r = sp.run([out.resolve()], cwd=log, stdout=l, stderr=sp.STDOUT, timeout=15)
                result = 'pass' if not r.returncode else 'run:' + str(r.returncode)
        except sp.TimeoutExpired:
            pass
        print(result, file=l)
    return [name, t, std, dbg, result, str(f)]
jobs = []
if sys.argv[1] != 'own':
    for i, f in enumerate(tests):
        s = (p / f).read_text()
        if re.search('\\bdg-(error|shouldfail|output)\\b', s):
            continue
        if sys.argv[1] == 'opts' and 'dg-options' not in s:
            continue
        targets = re.findall('dg-(?:do|options).*?(?:c|gnu)\\+\\+(\\d+)', s)
        target = max([int(x) for x in targets if int(x) < 90] + [17])
        run = bool(re.search('\\bmain\\s*\\(', s)) and 'dg-do compile' not in s
        if target > 23:
            continue
        for t in ['S0', 'L1F3']:
            if sys.argv[1] == 'more':
                for std in [17, 20, 23]:
                    if std >= target:
                        for dbg in [False, True]:
                            if std != 23 or dbg:
                                jobs.append(('up%02d' % i, t, std, dbg, run, p / f))
            else:
                label = 'upopts' if sys.argv[1] == 'opts' else 'up'
                jobs.append((label + '%02d' % i, t, 23, False, run, p / f))
else:
    for f in sorted(P('r2-tests').glob('*.cc')):
        for t in ['S0', 'L1F3']:
            for std in [17, 20, 23]:
                for dbg in [False, True]:
                    jobs.append((f.stem, t, std, dbg, True, f))
with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, int(sys.argv[2]))) as pool:
    for r in pool.map(build, jobs):
        print(json.dumps(r), flush=True)
