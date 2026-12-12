import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp

from repository import local

out=local.parent/'report/tools/bolt/results/task230'
root=local/'packages/build/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0/home/abuild/rpmbuild'
before=shutil.disk_usage(local).free
mounts={Path(re.sub(r'\\([0-7]{3})',lambda m:chr(int(m[1],8)),row.split()[4]))
        for row in Path('/proc/self/mountinfo').read_text().splitlines()}
active=sp.check_output(['systemctl','--user','list-units','llvm-opt-task230-pkg-*',
                        '--state=active,activating','--no-legend'],text=True)
if active.strip():
    raise RuntimeError('A task 230 package worker still owns the scratch root')
state={}
for name in ('BUILD','BUILDROOT'):
    p=root/name
    if not p.exists():
        continue
    if p.resolve()!=p or not p.is_relative_to(local) or p.stat().st_uid!=os.getuid():
        state[str(p)]='retained due to path or owner'
        continue
    if any(m.is_relative_to(p) for m in mounts):
        state[str(p)]='retained due to nested mount'
        continue
    cp=sp.run(['rm','-rf','--one-file-system','--',p],capture_output=True,text=True)
    state[str(p)]='removed' if cp.returncode==0 and not p.exists() else cp.stderr
(out/'package-cleanup.json').write_text(json.dumps({'before':before,'after':shutil.disk_usage(local).free,
                                                   'actions':state},indent=2)+'\n')
