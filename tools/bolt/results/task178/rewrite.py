from pathlib import Path
import importlib.util
import json
import resource
import subprocess
import sys

A=Path(__file__).resolve().parent
W=A.parents[1]
P=W/'archive/task160/run/G-profiles'
G=P.parent/'G-config'
HELPER=W/'archive/task176/candidate/assets/clang-bolt-helper.py'
spec=importlib.util.spec_from_file_location('release_helper',HELPER)
helper=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=helper
spec.loader.exec_module(helper)

VARIANTS={'control':None, 'text-4k':('--align-text=4096', None),
          'functions-32':('--align-functions=32', None),
          'default-cold':('-split-all-cold=false','-split-all-cold'),
          'no-huge-pages':('--no-huge-pages',None),
          'hot-at-end':('--hot-functions-at-end',None)}
prefix=[str(G/'bolt-runtime-libs/ld-linux-x86-64.so.2'), '--library-path',
        str(G/'bolt-runtime-libs')]
binary=G/'bolt-artifacts/llvm-bolt'
original=P/'clang-with-relocs'
profile=P/'clang.fdata'

def main():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    inputs={name:{'path':str(p),'sha256':helper.digest(p),'bytes':p.stat().st_size}
            for name,p in [('bolt',binary),('input',original),('profile',profile),('helper',HELPER)]}
    qb=json.loads((W/'archive/task177/evidence/x86_64-bolt-match.json').read_text())
    manifest=json.loads((W/'archive/task176/candidate/assets/llvm-profiles.manifest').read_text())
    (pair,)=[r for r in manifest['profiles'] if r['project']=='T' and r['pgo'] and r['bolt']]
    assert pair['bolt_profile']['sha256']==inputs['profile']['sha256']
    assert pair['bolt_profile']['bytes']==inputs['profile']['bytes']
    assert helper.digest(binary)==json.loads((P/'bolt-tools.json').read_text())['llvm_bolt']['sha256']
    helper.save(A/'rewrite-inputs.json',{'local':inputs,'qb_input_sha256':qb['input_sha256'],
                'qb_options':qb['argv'][5:], 'local_options':helper.OPTIONS, 'published_T_manifest':pair['bolt_profile'], 'qb_rewrite_reported_profile_sha256':qb['profile_sha256']})
    assert qb['argv'][5:]==helper.OPTIONS
    for name in sys.argv[1:] or VARIANTS:
        change=VARIANTS[name]
        d=A/'cases'/name
        d.mkdir(parents=True,exist_ok=False)
        opts=helper.OPTIONS.copy()
        if change:
            new,old=change
            if old is None: opts.append(new)
            else: opts[opts.index(old)]=new
        output=d/'clang.bolt'
        argv=[str(binary),str(original),'-o',str(output),'-data='+str(profile),*opts]
        command=[*prefix,*argv]
        helper.save(d/'argv.json',{'logical':argv,'executed':command})
        with (d/'bolt.txt').open('wb') as f:
            run=subprocess.run(['/usr/bin/time','-v','-o',str(d/'resources.txt'),*command],
                               stdout=f,stderr=subprocess.STDOUT,timeout=720,cwd=d)
        counts=None
        error=None
        if run.returncode==0:
            try:
                counts=helper.match_counts((d/'bolt.txt').read_text(),argv,True,True)
            except helper.GateError as failure:
                error=str(failure)
        row={'rc':run.returncode,'counts':counts,'gate_error':error}
        if output.is_file():
            row.update(bytes=output.stat().st_size,sha256=helper.digest(output))
        helper.save(d/'rewrite-result.json',row)
        print(name,json.dumps(row),flush=True)
if __name__=='__main__':
    main()
