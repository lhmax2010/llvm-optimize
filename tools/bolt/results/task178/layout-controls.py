from pathlib import Path
import json
import resource
import shutil
import subprocess

from qualify import A,W,helper,elf_facts,namespace,LIBS,PATCHELF,INTERP

def main():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    result={}
    for name,source,expected in (
        ('pgo-bolt',W/'archive/task177/artifacts/payload/usr/bin/clang-22',
                    W/'archive/task177/accel/current/emul/usr/bin/clang-22'),
        ('ps7',A/'ps7/usr/bin/clang-22',
               W/'archive/task177/accel/ps7/emul/usr/bin/clang-22')):
        stage=A/'layout-controls'/name
        stage.mkdir(parents=True)
        raw=stage/'clang.rpm'
        after=stage/'clang.accel'
        shutil.copy2(source,raw)
        shutil.copy2(source,after)
        patch=[str(LIBS/'ld-linux-x86-64.so.2'),'--library-path',str(LIBS),str(PATCHELF),
               '--set-interpreter',INTERP,str(after)]
        subprocess.run(patch,check=True,timeout=120)
        startup={}
        for key,p in [('shipping',raw),('accel',after)]:
            cmd=namespace([str(p),'--version'],None,stage)
            r=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
            startup[key]={'rc':r.returncode,'stdout':r.stdout,'stderr':r.stderr,'argv':cmd}
        cmp=subprocess.run(['/usr/bin/cmp','-s',after,expected],timeout=180)
        result[name]={'patch':patch,'shipping':elf_facts(raw),'accel':elf_facts(after),
                      'startup':startup,'published_accel_sha256':helper.digest(expected),
                      'matches_published_accel':cmp.returncode==0}
    helper.save(A/'layout-controls.json',result)
    print(json.dumps({key:{'rc':v['startup']['accel']['rc'],'same':v['matches_published_accel']}
                      for key,v in result.items()}),flush=True)
if __name__=='__main__':
    main()
