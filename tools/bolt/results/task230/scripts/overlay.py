import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import hashlib
from repository import local

variant=sys.argv[1]
assert variant in {'T-B0','T-B1','T-B3'}
src=local/variant/'artifacts' if variant!='T-B3' else local/'size/T-qb'
target=local/'packages/overlays'/variant
target.mkdir(exist_ok=True,parents=True)
def digest(p):
    with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
allowed={'clang','clang-devel','compiler-rt','libllvm','llvm','llvm-devel','llvm-static-devel',
         'lldb','lldb-devel','libomp','libomp-devel','python-clang'}
rpms={}
for p in src.glob('*.rpm'):
    name=p.name.rsplit('-',2)[0]
    if name not in allowed or not p.name.endswith('.x86_64.rpm'):continue
    dest=target/p.name
    if not dest.exists():os.link(p,dest)
    rpms[name]={'name':dest.name,'sha256':digest(dest),'path':str(dest)}
assert set(rpms)==allowed,set(rpms)^allowed
p=Path(rpms['clang']['path'])
listage=sp.check_output(['rpm','-qp','--qf','[%{FILENAMES}\t%{FILESIZES}\n]',p],text=True)
elf_size=int(re.search(r'^/usr/bin/clang-22\t(\d+)$',listage,re.M)[1])
with sp.Popen(['rpm2cpio',p],stdout=sp.PIPE) as one:
    with sp.Popen(['cpio','--quiet','-i','--to-stdout','./usr/bin/clang-22'],stdin=one.stdout,stdout=sp.PIPE) as two:
        one.stdout.close()
        elf=hashlib.file_digest(two.stdout,'sha256').hexdigest()
        assert two.wait()==one.wait()==0
sp.run(['createrepo_c','--workers','1',target],check=True)
(target/'images.json').write_text(json.dumps({'variant':variant,'elf_sha256':elf,'elf_bytes':elf_size,'rpm':rpms},indent=2)+'\n')
