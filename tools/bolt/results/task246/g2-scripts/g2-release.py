from acquire import DATA,OUT
from probe import admit
import subprocess as sp,hashlib
g=DATA/'g'; d=DATA/'g2'
def git(*a,**kw):return sp.check_output(['git','-C',g/'tree',*a],**kw)
for tag in ['gcc15','gcc16']:
 prefix='libstdc++-v3/testsuite/'
 rows=git('ls-tree','-r','refs/g2/'+tag,prefix+'23_containers',prefix+'25_algorithms',prefix+'util').decode().splitlines()
 files={}; miss={}
 for l in rows:
  meta,name=l.split('\t');name=name[len(prefix):]
  if tag=='gcc15' and not name.startswith(('23_containers/','util/')):continue
  if tag=='gcc16' and not name.startswith(('23_containers/flat_','23_containers/mdspan/','25_algorithms/','util/')):continue
  if not name.endswith(('.cc','.h','.hpp','.C','.tcc')):continue
  path=d/tag/name
  path.parent.mkdir(exist_ok=True,parents=True)
  old=g/tag/name
  oid=meta.split()[-1]
  files[path]=oid
  if old.is_file():
   content=old.read_bytes()
   if hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest()==oid:path.write_bytes(content);continue
  miss[path]=oid
 ids=list(set(miss.values()))
 for i in range(0,len(ids),140):
  admit()
  git('-c','fetch.negotiationAlgorithm=noop','-c','pack.threads=2','fetch','--filter=blob:none','--no-auto-maintenance','--no-tags','--no-write-fetch-head','origin','--stdin',input=('\n'.join(ids[i:i+140])+'\n').encode())
 for path,oid in miss.items():path.write_bytes(git('cat-file','blob',oid))
 (OUT/f'g2-{tag}-sources.tsv').write_text('oid\tpath\n'+''.join(f'{o}\t{p.relative_to(d/tag)}\n' for p,o in files.items()))
