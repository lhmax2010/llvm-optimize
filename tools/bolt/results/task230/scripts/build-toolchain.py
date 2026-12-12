import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess as sp
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from repository import local, buildroot_nevrs

GIB = 1 << 30
DISK_FLOOR = 42_949_672_960
PS2 = '67192b4ef0f409fe1853cb4f503f40ac4acebda0'
ws = local.parents[2]
out = local.parent / 'report/tools/bolt/results/task230'
cgroup = Path('/sys/fs/cgroup') / Path('/proc/self/cgroup').read_text().strip().split('::')[-1].lstrip('/')
mode = 'T-B1' if '--only-bolt' in sys.argv else 'T-B0'
DISK_MINIMUM = (112 if mode=='T-B1' else 96) * GIB
root = local / mode
root.mkdir(exist_ok=True)

def save(name, values):
    dest = out/f'{mode}-{name}.json'
    temp = dest.with_suffix('.part')
    temp.write_text(json.dumps(values,indent=2)+'\n')
    temp.replace(dest)

def stat():
    available = int(next(s.split()[1] for s in Path('/proc/meminfo').read_text().splitlines()
                         if s.startswith('MemAvailable:'))) * 1024
    page = os.sysconf('SC_PAGE_SIZE')
    return dict(at=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(timespec='seconds'),
                free=shutil.disk_usage(root).free, memory_available=available,
                cap=min(available - 8*GIB, 20*GIB)//page*page)

if '--admit' in sys.argv:
    admission_started=time.monotonic()
    while True:
        sample = stat()
        passed = sample['free'] >= DISK_MINIMUM and sample['cap'] >= 10*GIB
        with (out/f'{mode}-admission.jsonl').open('a') as stream:
            stream.write(json.dumps({**sample,'admitted':passed,'required_disk':DISK_MINIMUM})+'\n')
        if passed:
            print(sample['cap'],flush=True)
            sys.exit(0)
        if mode=='T-B1' and time.monotonic()-admission_started>=1800:
            save('state',{'state':'skipped','reason':'optional control had no resource admission for 30 minutes',
                          'last_sample':sample})
            sys.exit(3)
        print(f'WAIT 600 seconds: {sample}',file=sys.stderr,flush=True)
        time.sleep(600)

def digest(path):
    with path.open('rb') as stream: return hashlib.file_digest(stream,'sha256').hexdigest()

def watch(argv, filename, cwd):
    started=time.monotonic()
    with (root/filename).open('ab', buffering=0) as log:
        log.write((repr(argv)+'\n').encode())
        proc=sp.Popen(list(map(str,argv)),cwd=cwd,stdout=log,stderr=sp.STDOUT,start_new_session=True,
                      env={**os.environ,'TMPDIR':str(root/'tmp'),'XDG_CACHE_HOME':str(root/'cache'),
                           'LC_ALL':'C.UTF-8'})
        while True:
            try:
                return proc.wait(timeout=12),time.monotonic()-started
            except sp.TimeoutExpired:
                pass
            sample=stat()
            for n in ('memory.events','memory.peak','cpu.stat'):
                q=cgroup/n
                if q.is_file():sample[n]=q.read_text().strip()
            alarm=sample['free']<DISK_FLOOR
            with (out/f'{mode}-resources.jsonl').open('a') as stream:
                stream.write(json.dumps({**sample,'disk_watchdog':alarm})+'\n')
            if alarm:
                os.killpg(proc.pid,signal.SIGTERM)
                try: proc.wait(timeout=15)
                except sp.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL)
                sp.run(['systemctl','--user','stop','--no-block',f'llvm-opt-task230-{mode.lower()}.service'])
                raise RuntimeError('disk watchdog stopped the task 230 build')

def git(*args):
    return sp.check_output(['git','-C',str(src),*map(str,args)],text=True).strip()

cap = int((cgroup/'memory.max').read_text())
assert 10*GIB <= cap <= 20*GIB
jobs = 4 if cap >= 14*GIB else 2
ra = local/'bootstrap'
assert (ra/'repodata/repomd.xml').is_file()
for name in ('tmp','cache','export'):
    (root/name).mkdir(exist_ok=True)
src = root/'source'
if not src.exists():
    sp.run(['git','clone','--shared','--no-tags','--no-checkout',
            ws/'archive/task217-supplement/candidate',src],check=True)
    git('sparse-checkout','init','--cone')
    git('sparse-checkout','set','packaging')
    git('checkout','--detach',PS2)
assert git('rev-parse','HEAD')==PS2 and not git('status','--porcelain','-uno')
native = ws/'archive/task228/local/unoptimized/export'
for file in native.iterdir():
    dest = root/'export'/file.name
    if file.is_file() and not dest.exists():
        os.link(file,dest)
spec=(root/'export/llvm.spec').read_text()
match=re.search(r'^VCS:[^\n]*#'+PS2+r'\n', spec,re.M)
assert match and spec[:match.start()]+spec[match.end():]==(src/'packaging/llvm.spec').read_text()
profile_name='tizen_base_toolchain_standard'
driver_root=root/'gbs-root'
sources=driver_root/'local/sources'/profile_name/'llvm-22.1.8-1'
sources.mkdir(exist_ok=True,parents=True)
for file in (root/'export').iterdir():
    if file.is_file() and not (sources/file.name).exists():os.link(file,sources/file.name)
snapshot=ws/'archive/task215/native-dryrun/projects/T/build.conf'
pinned='8f201a0d58eb634e60a1f213f47fc09dfa953d9869cdc5724f326a76203587bf'
assert digest(snapshot)==pinned
buildconf=root/'build.conf'
buildconf.write_bytes(snapshot.read_bytes())
if '--ignore-old-lldb' in sys.argv:
    with buildconf.open('a') as f:
        f.write('\nIgnore: llvm:liblldb.so.22.1()(64bit) llvm:liblldb.so.22.1(LLVM_22.1)(64bit)\n')
conf=root/'gbs.conf'
conf.write_text(f'[general]\nprofile = profile.{profile_name}\nbuildroot = {driver_root}\n'
                f'tmpdir = {root}/tmp\n\n[profile.{profile_name}]\nbuildconf = {buildconf}\n'
                f'repos = repo.pinned_profile_base\n\n[repo.pinned_profile_base]\nurl = {ra}\n')
state={'state':'preflight','revision':PS2,'jobs':[jobs,jobs,1],'cap':cap,
       'input_build_conf_sha256':pinned,'local_build_conf_sha256':digest(buildconf),
       'native_archive_sha256':digest(root/'export/llvm-22.1.8.tar.gz'),
       'base_and_profile_resolve_to_same_snapshot':True,'profile_and_base':'tizen-base-toolchain_20261127.122133'}
save('state',state)
argv=list(map(str,['gbs','-c',conf,'build','-A','x86_64','-B',driver_root,'-c',PS2,
                    '--threads=1','--baselibs','--style=tar','--no-patch-export','--fallback-to-native','--spec','llvm.spec']))
def defs(*pairs):
    return [token for value in pairs for token in ('--define',value)]
argv+=defs(f'jobs {jobs}',f'_smp_mflags -j{jobs}',f'_costomized_smp_mflags -j{jobs}',f'mlgo_build_jobs {jobs}',
           '_without_clang_pgo 1')
if mode=='T-B0': argv+=defs('_without_clang_bolt 1')
scratch=driver_root/'local/BUILD-ROOTS/scratch.x86_64.0'
if not (root/'preflight-complete').is_file():
    state['preflight_argv']=argv+defs('_buildshell /usr/bin/false')+[str(src)]
    save('state',state)
    rc,elapsed=watch(state['preflight_argv'],'preflight.log',src)
    logs=sorted(driver_root.glob('local/repos/*/x86_64/logs/fail/llvm-*/log.txt'))
    trace=logs[-1] if logs else root/'preflight.log'
    txt=trace.read_text(errors='replace')
    matches=set(re.findall(r'\bcumulate ([\w.+~%-]+)\s*$',txt,re.M))
    expected=set(buildroot_nevrs(1255392))
    omissions=expected-matches
    extras=matches-expected
    permitted={p for p in expected if re.match(r'^(?:xz|elfutils)-[0-9]',p)} if mode=='T-B0' else set()
    preflight_pass=bool(rc and not extras and omissions<=permitted and
                        re.search(r'/usr/bin/false.*rpm-tmp|Bad exit status.*%prep',txt))
    save('buildroot-diff',dict(qb_count=len(expected),local_count=len(matches),qb_only=sorted(omissions),
                              local_only=sorted(extras),preflight_pass=preflight_pass,
                              installed_expected=sorted(matches),raw_log=str(trace)))
    state.update(preflight_exit=rc,preflight_seconds=elapsed,preflight_pass=preflight_pass)
    if not preflight_pass:state['state']='preflight-failed'
    save('state',state)
    if not preflight_pass: raise RuntimeError(f'Unexpected dependency or bootstrap result; see {trace}')
    shutil.copyfile(trace,root/'preflight-rpm.log')
    (root/'preflight-complete').touch()

scheduling=scratch/'var/tmp/task230-scheduling'
scheduling.mkdir(exist_ok=True)
template=ws/'archive/task228/local'
(scheduling/'build-shell').write_text((template/'build-shell').read_text().replace('task228','task230'))
(scheduling/'build-shell').chmod(0o755)
(scheduling/'compile-env').write_text((template/'compile-env-template').read_text().replace('TASK228','TASK230').replace('@JOBS@',str(jobs)))
argv+=['--noinit']+defs('_buildshell /var/tmp/task230-scheduling/build-shell')+[str(src)]
state.update(state='building',argv=argv)
save('state',state)
rc,elapsed=watch(argv,'gbs.log',src)
state.update(state='built' if rc==0 else 'failed',exit=rc,seconds=elapsed)
for n in ('memory.events','memory.peak','cpu.stat'):
    if (cgroup/n).is_file():state[n]=(cgroup/n).read_text()
save('state',state)
sys.exit(rc)
