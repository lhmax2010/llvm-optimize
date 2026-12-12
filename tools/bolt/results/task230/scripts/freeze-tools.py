import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import os
import subprocess as sp

from repository import local, buildroot_nevrs
ws = local.parents[2]
out = local.parent / 'report/tools/bolt/results/task230'
dest = local / 'bootstrap'
dest.mkdir(exist_ok=True)
snapshots = ['T-batch1','T-old-rbs']
read = lambda tag: json.loads((local/'metadata'/f'{tag}.json').read_text())
profile, base = (read(tag) for tag in snapshots)
wanted = buildroot_nevrs(1255392)
assert len(wanted) == 129 and set(wanted) <= profile.keys()
assert all(profile[k][1:3] == base[k][1:3] for k in wanted)
previous = ws/'archive/task228/local/unoptimized/fixed-repo'
reuse = {p.name:p for p in previous.glob('*/*.rpm')}
qb = json.loads((ws/'archive/task227/local/T/root-evidence.json').read_text())['packages']
assert all(profile[k][1:3] == qb[k][1:3] for k in wanted)
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def fetch(key):
    uri, algo, digest, name = profile[key]
    p = dest/uri.rsplit('/',1)[1]
    if not p.exists() or sha(p) != digest:
        q = p.with_suffix('.part')
        old = reuse.get(p.name)
        if old and sha(old) == digest:
            os.link(old,q)
        else:
            for url in (uri,base[key][0]):
                if sp.run(['curl','-fsSL','--retry','2','--max-time','150','-o',q,url]).returncode == 0 and sha(q) == digest:
                    break
            else: raise RuntimeError(f'missing verified {key}')
        q.replace(p)
    return key,dict(path=str(p),sha256=digest,provider=uri,name=name,worker_match=True,
                    reference_archive_fallback=base[key][0])
with ThreadPoolExecutor(max_workers=4) as ex:
    mapping = dict(ex.map(fetch,wanted))
sp.run(['createrepo_c','--workers','1',dest],check=True)
(out/'T-bootstrap.json').write_text(json.dumps({'qb':1255392,
    'profile':'tizen-base-toolchain_20261127.122133',
    'base_requested':'reference','base_resolved':'tizen-base-toolchain_20261127.122133',
    'priority':['Profile','Base (identical primary package checksums)'],'packages':mapping},indent=2)+'\n')
