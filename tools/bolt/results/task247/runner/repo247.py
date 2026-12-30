from corpus_e6 import *
def records():
 for label,qbno in zip(('fluoride','grpc','coreclr','emulator-kernel'),(1258155,1258155,1258156,1258155)):
  log=worker_log(qbno,label).read_text(errors="replace")
  available={}
  for key in ('Download_URL','Base URL','Profile URL'):
   try: index=repository(overview(qbno)[key])
   except Exception as err: print(qbno,key,repr(err),flush=True);continue
   for name,info in index.items():available.setdefault(name,info)
  wanted=installed(log)
  found={k:available[k] for k in wanted if k in available}
  for key in wanted:
   no_epoch=re.sub(r"-[0-9]+:", "-",key,count=1)
   if key not in found and no_epoch in available:found[key]=available[no_epoch]
  print(label,len(found),sum(x[2] for x in found.values())//10**6,'MB',set(wanted)-found.keys(),flush=True)
  save(sandbox/(label+'-rpms.json'),found)
if __name__=='__main__':records()
