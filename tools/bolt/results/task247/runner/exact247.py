from repo247 import *
from concurrent.futures import ThreadPoolExecutor
import os
from shared import t240
cache=sandbox/"packages"
cache.mkdir(exist_ok=True)
def get(row):
 url,digest,size=row
 dst=cache/(digest+".rpm")
 if not dst.exists():
  for path in [t240/"rpms"/url.split("/")[-1]]:
   if path.is_file() and sha(path)==digest:return path
 for n in range(4):
  try:
   fetch(dst,url,digest,size)
   return dst
  except OSError:
   if n==3:raise
   time.sleep(1+n)
def exact(name):
 folder=sandbox/name
 target=folder/'rpmroot'
 index=load(sandbox/(name+'-rpms.json'))
 proof=folder/'root-receipt.json'
 if proof.exists() and load(proof)==index and target.exists():return target
 keys=sorted(index,key=lambda k:(not k.startswith('filesystem-'),not k.startswith('setup-'),k))
 print(name,len(keys),flush=True)
 target.mkdir(exist_ok=True,parents=True)
 with ThreadPoolExecutor(3) as pool:
  for i,(k,path) in enumerate(zip(keys,pool.map(get,[index[k] for k in keys]))):
   if i%25==0:print(name,i,k,flush=True)
   check_bound()
   with sp.Popen(["rpm2cpio",path],stdout=sp.PIPE) as p:
    guarded("bwrap","--unshare-user","--unshare-net","--die-with-parent","--ro-bind","/","/","--dev","/dev","--bind",target,target,"--tmpfs","/tmp","--chdir",target,"--","/usr/bin/cpio","-idum","--quiet","--no-absolute-filenames","--no-preserve-owner",stdin=p.stdout)
    if p.wait():raise RuntimeError(k)
   if i<3:
    for folder0,_,_ in os.walk(target):os.chmod(folder0,Path(folder0).stat().st_mode|0o700)
 for sub in ('dev','proc','tmp','experiment','home/abuild/rpmbuild/BUILD'):
  (target/sub).mkdir(exist_ok=True,parents=True)
 save(proof,index)
 print(name,"root ready",flush=True)
 return target
def source(name):
 entry=next(r for r in load(evidence/'workload.json')['rank'] if r['package']==name)
 can=next(x for x in sorted(entry['records'],key=lambda x:-x['seconds']) if x['project'] and x['revision'] and 'clang' in x['compiler'])
 folder=sandbox/name
 folder.mkdir(exist_ok=True)
 return source_checkout(folder,can['project'],can['revision'])
if __name__=='__main__':
 import sys,traceback
 for name in sys.argv[1:]:
  for fn in [exact,source]:
   try: fn(name)
   except Exception: traceback.print_exc()
