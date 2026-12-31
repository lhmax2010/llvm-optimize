"""Run from task246/review3/codex with nice -n 19 ionice -c3 python3 tests/run.py."""
import concurrent.futures
from pathlib import Path as P
import os, re, subprocess as sp, shlex, resource, sys, time
root = P('../..').resolve()
v4 = root/'data/l/L1F4/libstdc++-v3'
cc = root/'data/R/root/usr/bin/g++'
includes = dict(v4=root/'data/l/headers/L1F4', s0=root/'r-work/S0', base=P('base').resolve())
host = ['-B/usr/bin/', '-B/usr/lib/x86_64-linux-gnu/', '-L/usr/lib/x86_64-linux-gnu']
log = P('logs')
log.mkdir(exist_ok=True)
os.environ['TMPDIR'] = str(log.resolve())
resource.setrlimit(resource.RLIMIT_CORE, (0,0))
def wait_timing():
    guard = P('tools/bolt/results/task248/TIMING_ACTIVE')
    dirs = [root.parent, root.parent.parent/'llvm-optimize-bolt', P('work')]
    while any((d/guard).exists() for d in dirs):
        time.sleep(10)
def run(job):
    name, f, version, std, flags, kind = job
    wait_timing()
    inc = includes[version]
    exe = log/name
    args = [str(cc), *host, '-std=gnu++'+str(std), '-nostdinc++', '-isystem', str(inc),
            '-isystem', str(inc/'x86_64-tizen-linux-gnu'), '-isystem', '/usr/include/x86_64-linux-gnu',
            '-I'+str(v4/'testsuite/util'), '-fmax-errors=3', *flags, str(f), '-o', str(exe)]
    if kind == 'compile':
        args.append('-c')
    with open(str(exe)+'.log','w') as out:
        print(shlex.join(args),file=out,flush=True)
        rc = sp.run(args, stdout=out, stderr=sp.STDOUT).returncode
        status = 'compile:'+str(rc) if rc else 'compiled'
        if not rc and kind == 'run':
            try:
                rc = sp.run([exe], stdout=out, stderr=sp.STDOUT, timeout=30).returncode
                status = 'run:'+str(rc) if rc else 'pass'
            except sp.TimeoutExpired:
                status = 'timeout'
    return '\t'.join([name,version,str(std),status,str(f).split('testsuite/')[-1]])
def suite():
    for n in (2,4,8,9,16,18,22,24,25):
        patch = next(P('libstdcxx-range-backport-fixes/l1').glob('%04d-*.patch'%n))
        paths = re.findall(r'^diff --git a/libstdc\+\+-v3/(testsuite/\S+) ',patch.read_text(),re.M)
        for idx,path in enumerate(paths):
            f = v4/path
            s = f.read_text()
            kind = re.search('dg-do (compile|run)',s)[1]
            flags = [arg for v in re.findall('dg-options "([^"]*)"',s) for arg in shlex.split(v)]
            versions = [23]
            if n == 2: versions = [98]
            if n == 8: versions = [17,23]
            if n == 9: versions = [11,14,17,20,23]
            if n == 25: versions = ([98] if idx == 0 else [])+[11,17,23]
            if f.name == 'deduction.cc': versions = [17,20,23]
            if f.name == '66055.cc': versions = [11,17,23]
            for std in versions:
                modes = ['', 'debug'] if n in (4,16,22,25) or (n == 18 and idx<2) else ['']
                if n == 24: modes = ['', 'cow']
                for mode in modes:
                    more = dict(debug=['-D_GLIBCXX_DEBUG'],cow=['-D_GLIBCXX_USE_CXX11_ABI=0']).get(mode,[])
                    yield f'p{n:02}-{idx}-{std}{mode}', f,'v4',std,flags+more,kind
def launch(jobs):
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        for s in pool.map(run,jobs): print(s,flush=True)
if __name__ == '__main__':
    launch(suite())
