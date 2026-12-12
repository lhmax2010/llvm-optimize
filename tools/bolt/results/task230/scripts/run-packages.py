"""Resume the measured package schedule from per-variant receipts."""
import json
from pathlib import Path
import subprocess as sp

from repository import local

out=local.parent/'report/tools/bolt/results/task230'
with_bolt=(out/'T-B1-rpm-audit.json').is_file()
variants=('T-B0','T-B1','T-B3') if with_bolt else ('T-B0','T-B3')
slots=len(variants)
packages=json.loads((out/'package-sources.json').read_text())
admission=json.loads((out/'admission.json').read_text())
assert admission['controlled'] or admission['forced_after_deadline']
# For three images, the projected orders for each pair are ABBAAB.
# Reverse the initial sequence for alternate packages.
sequence={}
for i,pkg in enumerate(packages):
    block=variants if i%2==0 else variants[::-1]
    sequence[pkg]=[*block,*block[::-1],*block]
(out/'package-schedule.json').write_text(json.dumps({'rounds':3,'variants':variants,
    'governor_at_admission':admission['environment_end']['governors'],
    'controlled':admission['controlled'],'order':sequence},indent=2)+'\n')
failures=[]
for pkg,order in sequence.items():
    for i,variant in enumerate(order):
        num=i//slots+1
        cp=sp.run(['bash',str(local/'run-one-package.sh'),pkg,variant,str(num)],cwd=local)
        if cp.returncode!=0:
            failures.append({'package':pkg,'variant':variant,'round':num,'returncode':cp.returncode})
            break
        if (i+1)%slots==0:
            name=f'llvm-opt-task230-compare-{pkg}-{num}'
            argv=['systemd-run','--user','--wait','--pipe','--collect','--unit',name,'-p','MemoryMax=4G',
                  '-p','MemorySwapMax=0','-p','CPUQuota=200%','-p','Nice=10','-p','IOSchedulingClass=idle',
                  '-p','AllowedCPUs=8-19','/usr/bin/python3','-B',str(local/'compare-package.py'),pkg,str(num)]
            if with_bolt:argv.append('--with-bolt')
            cp=sp.run(argv)
            if cp.returncode:
                failures.append({'package':pkg,'check':'correctness','round':num,'returncode':cp.returncode})
                break
    (out/'package-failures.json').write_text(json.dumps(failures,indent=2)+'\n')
    sp.run(['/usr/bin/python3','-B',str(local/'aggregate.py')],check=True)
print(f'Package schedule completed with {len(failures)} build or comparison failures',flush=True)

# Each package has its own checkpoints. Publish the report even if another
# sample must be resumed after a failed stage.
sp.run(['/usr/bin/python3','-B',str(local/'cleanup-package-tree.py')],check=True)
sp.run(['/usr/bin/bash',str(local/'finalize.sh')],check=True)
