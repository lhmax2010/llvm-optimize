"""Build one frozen source RPM through GBS and retain a measured checkpoint."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess as sp
import time
from zoneinfo import ZoneInfo

from repository import local

out = local.parent/'report/tools/bolt/results/task230'
data = local/'packages'
shared = data/'build'
dist = 'tizen_base_toolchain_standard'
cgroup = Path('/sys/fs/cgroup') / Path('/proc/self/cgroup').read_text().split('::')[-1].strip().lstrip('/')
cpu_set = set(range(1,8))
llvm_names = {'llvm','llvm-devel','libllvm','llvm-static-devel','clang','clang-devel','lldb','lldb-devel',
              'libomp','libomp-devel','compiler-rt','python-clang'}

def read(path):
    return json.loads(path.read_text())

def write(path,row):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix('.new')
    tmp.write_text(json.dumps(row,indent=2)+'\n')
    tmp.replace(path)

def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def cpu():
    return {key:int(value) for key,value in
            [row.split() for row in (cgroup/'cpu.stat').read_text().splitlines()]}

def env():
    return {'at':datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(),
            'loadavg':list(os.getloadavg()),
            'governor':{str(i):Path(f'/sys/devices/system/cpu/cpu{i}/cpufreq/scaling_governor').read_text().strip()
                        for i in sorted(cpu_set)},
            'temperatures_mC':{str(p.parent.name):int(p.read_text()) for p in Path('/sys/class/thermal').glob('thermal_zone*/temp')
                               if os.access(p,os.R_OK)}}

class ClangSampling:
    def __init__(self):
        self.last={}
        self.hz=os.sysconf('SC_CLK_TCK')
    def visit(self):
        for pid in (cgroup/'cgroup.procs').read_text().split():
            try:
                text=Path(f'/proc/{pid}/stat').read_text()
            except (FileNotFoundError,ProcessLookupError,PermissionError):
                continue
            first,rest=text.rsplit(')',1)
            name=first.split('(',1)[1]
            if not (re.fullmatch(r'clang(?:\+\+|-22)?',name) or name in {'x86_64-tizen-li','x86_64-tizen-lin'}):
                continue
            if name.startswith('x86_64-'):
                try:
                    executable=os.readlink(f'/proc/{pid}/exe')
                except (FileNotFoundError,ProcessLookupError,PermissionError):
                    continue
                if not Path(executable).name.startswith('clang'):
                    continue
            fields=rest.split()
            self.last[(pid,fields[19])]=int(fields[11])+int(fields[12])
    def summary(self):
        return dict(seconds_lower_bound=sum(self.last.values())/self.hz, observed_processes=len(self.last),
                    sample_interval_seconds=0.2,
                    definition='last observed per-process user+sys ticks; excludes short-lived unobserved processes and final unseen ticks')

def inventory(root):
    text=sp.check_output(['rpm','--dbpath', str(root/'var/lib/rpm'),'-qa','--qf',
          '%{NAME}\t%{VERSION}\t%{RELEASE}\t%{ARCH}\t%{SHA1HEADER}\n'],text=True)
    result={}
    for line in text.splitlines():
        name,version,release,arch,header=line.split('\t')
        key=name+'.'+arch
        assert key not in result
        result[key]={'name':name,'version':version,'release':release,'arch':arch,'header_sha1':header}
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('package')
    parser.add_argument('variant',choices=['T-B0','T-B1','T-B3'])
    parser.add_argument('rep',type=int)
    parser.add_argument('--preflight',action='store_true')
    args=parser.parse_args()
    pkg = args.package
    variant = args.variant
    plan=read(out/'package-sources.json')[pkg]
    output=out/'builds'/pkg/f'{args.rep:02d}-{variant}.json'
    if not args.preflight and output.exists() and read(output).get('status')=='PASS':
        print(f'{pkg} {variant} {args.rep} checkpoint already passed',flush=True)
        return
    if not args.preflight:
        assert os.sched_getaffinity(0)==cpu_set,os.sched_getaffinity(0)
    guard=int((cgroup/'memory.max').read_text())
    assert 10*(1<<30)<=guard<=20*(1<<30),guard
    shared.mkdir(parents=True,exist_ok=True)
    tmp=shared/'tmp'
    tmp.mkdir(exist_ok=True)
    root=shared/'gbs-root'
    scratch=root/'local/BUILD-ROOTS/scratch.x86_64.0'
    repo=root/'local/repos'/dist/'x86_64'
    spec=Path(plan['spec'])
    source_root=spec.parent.parent
    git_root=sp.check_output(['git','-C',str(source_root),'rev-parse','--show-toplevel'],text=True).strip()
    assert Path(git_root)==source_root, f'Unexpected GBS source root: {git_root}'
    archive=root/'local/sources'/dist/(f"{pkg}-{plan['rpm_header_version']}-{plan['rpm_header_release']}")
    archive.mkdir(parents=True,exist_ok=True)
    for f in spec.parent.iterdir():
        fp=archive/f.name
        if f.is_file() and not fp.exists():os.link(f,fp)
    conf=shared/'gbs.conf'
    buildconf=local.parents[2]/'archive/task215/native-dryrun/projects/T/build.conf'
    # Swap only this link. The config, build root, and common RPM repository
    # use identical paths and bytes in all timed runs.
    overlay=shared/'llvm-overlay'
    temp=shared/'llvm-overlay.next'
    temp.unlink(missing_ok=True)
    temp.symlink_to(data/'overlays'/variant,target_is_directory=True)
    temp.replace(overlay)
    conf.write_text(f'[general]\nprofile = profile.{dist}\nbuildroot = {root}\ntmpdir = {tmp}\n'
                    f'\n[profile.{dist}]\nbuildconf = {buildconf}\nrepos = repo.compiler,repo.common\n'
                    f'\n[repo.compiler]\nurl = {overlay}\n\n[repo.common]\nurl = {data}/common\n')
    argv=list(map(str,['gbs','-c',conf,'build','-A','x86_64','-B',root,'--threads','1','--style','tar',
          '--clean','--baselibs','--spec',spec.name,'--define','jobs 7','--define','_smp_mflags -j7',
          '--define','_costomized_smp_mflags -j7','--define','__make /usr/bin/make -j7',spec.parent.parent]))
    logdir=data/'logs'/pkg
    logdir.mkdir(parents=True,exist_ok=True)
    logfile=logdir/f'{args.rep:02d}-{variant}{"-preflight" if args.preflight else ""}.log'
    if args.preflight: argv[-1:-1]=['--define','_buildshell /usr/bin/false']
    assert (overlay/'repodata/repomd.xml').is_file()
    if not args.preflight:
        admitted=read(out/'admission.json')
        if admitted['controlled'] and set(env()['governor'].values()) != {'performance'}:
            raise RuntimeError('The performance governor changed after admission')
    initial=env()
    before=cpu()
    start=time.monotonic()
    sample=ClangSampling()
    with logfile.open('wb',buffering=0) as log:
        log.write((repr(argv)+'\n').encode())
        proc=sp.Popen(argv,env={**os.environ,'TMPDIR':str(tmp),'MAKEFLAGS':'-j7','CMAKE_BUILD_PARALLEL_LEVEL':'7'},
                     stdout=log,stderr=sp.STDOUT,cwd=shared,start_new_session=True)
        next_disk=0
        while proc.poll() is None:
            if not args.preflight:sample.visit()
            if time.monotonic()>=next_disk:
                next_disk=time.monotonic()+6
                free=shutil.disk_usage(root).free
                if free <42_949_672_960:
                    write(output,{'status':'WATCHDOG','free':free,'raw_log':str(logfile)})
                    os.killpg(proc.pid,signal.SIGTERM)
                    sp.run(['systemctl','--user','stop','--no-block',os.environ['TASK230_UNIT']],check=False)
                    raise RuntimeError('Disk watchdog stopped only the task 230 benchmark worker')
            try:proc.wait(timeout=0.2)
            except sp.TimeoutExpired:pass
    after=cpu()
    seconds=time.monotonic()-start
    if args.preflight:
        raw=logfile.read_text(errors='replace')
        ok=proc.returncode!=0 and bool(re.search(r'/usr/bin/false.*rpm-tmp|Bad exit status.*%prep',raw))
        result={'argv':argv,'raw_log':str(logfile),'controlled_prep_exit':ok,
                'inventory':inventory(scratch) if ok else {},
                'failure_excerpt':raw.splitlines()[-30:] if not ok else []}
        write(out/'package-preflight'/pkg/f'{variant}.json',result)
        print(f'PREFLIGHT {pkg} {variant} {"PASS" if ok else "FAIL"} {logfile}',flush=True)
        return int(not ok)
    user=(after['user_usec']-before['user_usec'])/1e6
    system=(after['system_usec']-before['system_usec'])/1e6
    log=logfile.read_text(errors='replace')
    observed=sample.summary()
    row=dict(status='PASS' if proc.returncode==0 else 'FAIL',package=pkg,variant=variant,round=args.rep,
             returncode=proc.returncode,wall_seconds=seconds,user_seconds=user,system_seconds=system,
             cpu_seconds=user+system,max_memory_bytes=int((cgroup/'memory.peak').read_text()),
             memory_events=(cgroup/'memory.events').read_text().splitlines(),
             clang=observed,clang_share_lower_bound=observed['seconds_lower_bound']/(user+system),
             initial_environment=initial,final_environment=env(),cpus=sorted(cpu_set),memory_max=guard,
             raw_log=str(logfile),source_sha256=plan['source_sha256'],compile_jobs=7,
             qb_srcmd5=plan['srcmd5_qb_and_official'],config_sha256=digest(conf),snapshot_config_sha256=digest(buildconf),
             argv=argv)
    if proc.returncode==0:
        row['packages']=inventory(scratch)
        expected=read(data/'overlays'/variant/'images.json')
        row['clang_sha256']=digest(scratch/'usr/bin/clang-22')
        assert row['clang_sha256']==expected['elf_sha256']
        row['llvm_rpm_versions']={key:val for key,val in row['packages'].items() if val['name'] in llvm_names}
        bad_headers={}
        for key,installed in row['llvm_rpm_versions'].items():
            rpm_info=expected['rpm'][installed['name']]
            expected_header=sp.check_output(
                ['rpm','-qp','--qf','%{SHA1HEADER}',rpm_info['path']],text=True).strip()
            if installed['header_sha1']!=expected_header:
                bad_headers[key]={'observed':installed['header_sha1'],'expected':expected_header}
        if bad_headers:
            row['status']='FAIL'
            row['repodata_input_mismatch']=bad_headers
            write(output,row)
            raise RuntimeError(f'Installed LLVM RPM headers differ from the selected overlay: {bad_headers}')
        row['parallel_build_lines']=[ln[:380] for ln in log.splitlines()
            if re.search(r'\b(?:make|cmake|configure|ninja)\b.*(?:-j *7\b|--parallel=0?7\b)',ln)][:40]
        row['cumulated_nevr']=sorted(set(re.findall(r'\bcumulate ([\w.+~%-]+)\s*$',log,re.M)))
        target=data/'artifacts'/pkg/f'{args.rep:02d}-{variant}'
        target.mkdir(exist_ok=True,parents=True)
        row['rpm_outputs']={}
        for f in sorted((repo/'RPMS').rglob('*.rpm')):
            p=target/f.name
            if p.exists():p.unlink()
            os.link(f,p)
            name=sp.check_output(['rpm','-qp','--qf','%{NAME}.%{ARCH}',p],text=True)
            if name in row['rpm_outputs']:
                raise RuntimeError(f'duplicate slot {name}: {p}')
            row['rpm_outputs'][name]={'path':str(p),'sha256':digest(p),'size':p.stat().st_size}
            # Keep the isolated artifact. Prevent it from influencing the next
            # dependency solve through GBS's mutable output repo.
            f.unlink()
        assert row['rpm_outputs'], f'No RPM output: {logfile}'
        for p in (repo/'SRPMS').glob('*.src.rpm'):
            dest=target/p.name
            if dest.exists():dest.unlink()
            os.link(p,dest)
            p.unlink()
        write(output,row)
        print(f'PASS {pkg} {variant} {args.rep}: CPU {user+system:.2f}s wall {seconds:.2f}s',flush=True)
    else:
        row['failure_excerpt']=log.splitlines()[-80:]
        partial=data/'failed-artifacts'/pkg/f'{args.rep:02d}-{variant}'
        row['partial_outputs']=[]
        for parent in ('RPMS','SRPMS'):
            for file in (repo/parent).rglob('*.rpm'):
                dest=partial/parent/file.name
                dest.parent.mkdir(exist_ok=True,parents=True)
                file.replace(dest)
                row['partial_outputs'].append(str(dest))
        write(output,row)
        print(f'FAIL {pkg} {variant} {args.rep}: {logfile}',flush=True)
    return proc.returncode

if __name__=='__main__':
    raise SystemExit(main())
