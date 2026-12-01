from pathlib import Path
import json
import re
import resource
import shutil
import subprocess
import sys
import time

from rewrite import A, W, helper, VARIANTS

G4=W/'archive/task160/run/G4'
P=G4/'shipping-payload/usr'
ROOT=G4/'gbs-root/local/BUILD-ROOTS/scratch.x86_64.0'
TOOLS=W/'archive/task177/accel'
LIBS=TOOLS/'lib64'
TIZEN_LOADER=ROOT/'usr/lib64/ld-linux-x86-64.so.2'
TIZEN_LIBS=ROOT/'usr/lib64'
PATCHELF=TOOLS/'patchelf-tool/usr/bin/patchelf'
INTERP='/emul/usr/lib64/ld-linux-x86-64.so.2'
native=helper.call

def setup():
    source=A/'source'
    source.mkdir(exist_ok=True)
    for name in ('compiler-rt','llvm'):
        p=source/name
        if not p.exists(): p.symlink_to(G4/'source'/name,target_is_directory=True)
    build=source/'build'
    (build/'lib64/clang').mkdir(parents=True,exist_ok=True)
    for destination,target in ((build/'lib64/clang/22',P/'lib64/clang/22'),
                               (build/'include',P/'include'),(build/'bin',P/'bin')):
        if not destination.exists(): destination.symlink_to(target,target_is_directory=True)
    return build

def namespace(argv,cwd,stage):
    # Start from a private mount namespace with the original Tizen /usr and loader.
    return ['/usr/bin/bwrap','--tmpfs','/','--ro-bind',str(ROOT/'usr'),'/usr',
            '--symlink','usr/bin','/bin','--symlink','usr/lib64','/lib64',
            '--ro-bind',str(ROOT/'etc'),'/etc','--ro-bind',str(LIBS),'/emul/usr/lib64',
            '--ro-bind',str(W),str(W),'--bind',str(stage),str(stage),
            '--tmpfs','/tmp','--proc','/proc','--dev','/dev','--chdir',str(cwd or stage),
            '--',*argv]

def launcher(stage):
    def route(argv, log, cwd=None, timeout=300):
        argv=list(map(str,argv)); name=Path(argv[0]).name
        if name in ('cmake','eu-strip','readelf'):
            real=[str(TIZEN_LOADER),'--library-path',str(TIZEN_LIBS),str(ROOT/'usr/bin'/name),*argv[1:]]
        elif name in ('llvm-strip','llvm-symbolizer','llvm-objcopy'):
            real=[str(TIZEN_LOADER),'--library-path',f'{P}/lib64:{TIZEN_LIBS}',
                  '--argv0',argv[0],*argv]
        else:
            real=namespace(argv,cwd,stage)
        with (stage/'commands.jsonl').open('a') as stream:
            stream.write(json.dumps({'logical':argv,'executed':real,'cwd':str(cwd),'log':str(log)})+'\n')
        return native(real,log,cwd=cwd,timeout=timeout)
    return route

def elf_facts(path):
    raw=subprocess.check_output(['/usr/bin/readelf','-lW','-SW',path],text=True)
    path.with_suffix(path.suffix+'.readelf.txt').write_text(raw)
    elf=helper.ELF(path)
    try:
        table=next(p for p in elf.phdrs if p[0]==6)
        loads=[p for p in elf.phdrs if p[0]==1]
        map_at=next((p[3]+table[2]-p[2] for p in loads if p[2]<=table[2]
                      and table[2]+table[5]<=p[2]+p[5]),None)
        text_sections={k:{'addr':v[3],'size':v[5]} for k,v in elf.by_name.items()
                       if k in ('.text','.text.cold','.bolt.org.text')}
        return {'pht':elf.unpack('<Q',32)[0],'phdr':table,'pht_mapping':map_at,
                'phdr_matches_load':map_at==table[3],'programs':len(elf.phdrs),
                'loads':loads,'exec_load_count':sum(bool(p[1]&1) for p in loads),
                'text':text_sections,'file_sha256':helper.digest(path)}
    finally:
        elf.close()

def prepare(name,build):
    stage=A/'cases'/name
    helper.call=launcher(stage)
    rewrite=json.loads((stage/'rewrite-result.json').read_text())
    row={'case':name,'rewrite':rewrite}
    try:
        if not rewrite['counts']:
            return row
        rewritten=stage/'clang.bolt'
        row['rewritten']=elf_facts(rewritten)
        row['old_text']=[s for s in (stage/'bolt.txt').read_text().splitlines()
                         if 'original .text' in s or 'use-old-text failed' in s]
        row['phase']='debug separation'
        debug=helper.separate_debug_symbols(build,stage)
        before=stage/'clang.candidate'
        row['phase']='product strip'
        ident=helper.strip_all(build/'bin/llvm-strip',rewritten,before,stage/'identity.json')
        row['phase']='strip gate'
        row['strip']=ident['strip_layout']=helper.verify_strip_layout(rewritten,before)
        row['phase']='product rpath and debuglink'
        baseline=stage/'installed-baseline.json'
        helper.installed_baseline(P.parent,baseline)
        ident=helper.adjust_rpath(before,baseline,stage,ident)
        ident=helper.add_debuglink(build,stage,ident,debug)
        row['shipping']=elf_facts(before)
        after=stage/'clang.accel'
        shutil.copy2(before,after)
        row['phase']='accel rewrite'
        patch=[str(LIBS/'ld-linux-x86-64.so.2'),'--library-path',str(LIBS),
               str(PATCHELF),'--set-interpreter',INTERP,str(after)]
        helper.save(stage/'patchelf-argv.json',patch)
        subprocess.run(patch,check=True,timeout=120)
        # The qemu-accel spec only rewrites absolute RUNPATH entries.
        assert not ident['rpath']['after']['DT_RUNPATH'].startswith('/')
        row['accel']=elf_facts(after)
        row['phase']='accel launch'
        argv=namespace([str(after),'--version'],None,stage)
        proc=subprocess.run(argv,text=True,capture_output=True,timeout=90)
        row['startup']={'argv':argv,'rc':proc.returncode,'stdout':proc.stdout,'stderr':proc.stderr}
        if proc.returncode:
            return row
        row['phase']='object comparison'
        resource_dir=build/'lib64/clang/22'
        row['tiny']=helper.tiny_gate(str(before),str(after),stage/'tiny',str(resource_dir))
        row['real']=helper.real_gate(before,after,build,stage/'real',resource_dir)
        row['phase']='PASS'
    except (helper.GateError, subprocess.SubprocessError, OSError) as error:
        row['failure']=str(error)
    finally:
        helper.save(stage/'qualification.json',row)
        print(name,row.get('phase'),row.get('startup',{}).get('rc'),
              row.get('failure',''),flush=True)
    return row

if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    build=setup()
    for name in sys.argv[1:] or VARIANTS:
        limit=time.monotonic()+720
        while not (A/"cases"/name/"rewrite-result.json").is_file():
            if time.monotonic()>limit:
                raise TimeoutError(name+" rewrite receipt did not arrive")
            time.sleep(8)
        prepare(name,build)
