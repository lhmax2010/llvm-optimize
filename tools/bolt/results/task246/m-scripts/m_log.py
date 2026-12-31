import probe,os,threading,itertools
from pathlib import Path
seq=itertools.count()
cmd=probe.command
def command(group,args,*a,**kw):
 probe.admit()
 kw["timeout"]=max(kw.get("timeout",65),300 if args[0]=="/usr/bin/g++" else 90)
 res=cmd(group,args,*a,**kw)
 p=Path(os.environ['L'])/os.environ['RUNID']
 p.mkdir(exist_ok=True,parents=True)
 (p/f'{next(seq):06d}.log').write_text(str([group,args,a,kw])+'\n'+str(res['rc'])+'\n'+res['stdout']+res['stderr'])
 return res
probe.command=command
def clean(v):
 if isinstance(v,list):return [clean(x) for x in v]
 if isinstance(v,dict):return {k:clean(x) for k,x in v.items() if k not in ('stderr','stdout')}
 return v
