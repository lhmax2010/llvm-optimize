import sys,re, subprocess as sp, difflib
from pathlib import Path as P
def g(repo,*args):
 return sp.check_output(['git','-C','data/'+repo,*args],text=True)
def diff(repo,rev):
 changes={}
 for l in g(repo,'show','--format=','--no-renames',rev).splitlines():
  if l.startswith('diff --git '):
   path=l.split(' b/')[-1].removeprefix('libstdc++-v3/')
   changes[path]=[]
  elif l.startswith(('+','-')) and not l.startswith(('+++ ','--- ')):changes[path].append(l)
 return changes
r=P(__file__).parent
original='--original' in sys.argv
with open(r/('original.tsv' if original else 'ports.tsv'),'w') as out,open('r-codex-work/hunks-original' if original else 'r-codex-work/hunks','w') as h:
 for n,rev in enumerate(g('gcc','rev-list','--reverse','S0..S1' if original else 'fix/s0..fix/s1').split(),1):
  a=diff('gcc',rev)
  up=re.search('cherry picked from commit ([a-f0-9]{40})',g('gcc','show','--format=%B','-s',rev))
  b=diff('upstream',up[1]) if up else {}
  ds=[]
  for k in sorted(set(a)|set(b)):
   if a.get(k)==b.get(k):continue
   x=list(difflib.unified_diff(b.get(k,[]),a.get(k,[]),n=1,lineterm=''))
   print('##',n,k,*x[2:],sep='\n',file=h)
   ds.append(('skip:' if k not in a else 'local:' if k not in b else 'edit:')+k)
  print(n,rev[:12],up[1][:12] if up else '-',','.join(ds) or 'identical',sep='\t',file=out,flush=True)
