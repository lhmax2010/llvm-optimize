import sys
import subprocess as s,concurrent.futures as cf,re,collections as c
from pathlib import Path as P
w=P('r-codex-work'); r=P(__file__).parent
compiler='data/S0/root/usr/bin/g++'
def check(arg):
 v,h,std=arg
 def compile(t):
  d=w/t
  cmd=[compiler,'--sysroot='+str(P('data/S0/root').resolve()),'-nostdinc++','-isystem',str(d),'-isystem',str(d/'x86_64-tizen-linux-gnu'),'-isystem',str(d/'backward'),'-Wall','-Wextra','-Wpedantic','-Wsystem-headers','-std=c++'+std,'-fsyntax-only','-x','c++','-']
  p=s.run(cmd,input=f'#include <{h}>\n',text=True,capture_output=True)
  diag=[re.sub(r':\d+(:\d+)?: ',': ',line.replace(str(d),'ROOT')) for line in p.stderr.splitlines() if re.search(' (warning|error|fatal error): ',line)]
  return p.returncode,c.Counter(diag)
 a,b=compile('pre5' if v=='s0' else 'stagepre5'),compile(v)
 return [v,h,std,a[0],b[0],sum(a[1].values()),sum(b[1].values()),str(dict(b[1]-a[1])),str(dict(a[1]-b[1]))]
def work():
 for v in ('s0','s1'):
  hs={p.name for p in (w/('src-'+v)/'libstdc++-v3/include/std').iterdir() if p.is_file()}
  hs.add('bits/stdc++.h')
  for p in s.check_output(['git','-C','data/gcc','diff','--name-only','S0','fix/s1','--','libstdc++-v3/include/bits'],text=True).splitlines():
   if not p.endswith('.def'):hs.add('bits/'+P(p).name)
  for h in sorted(hs):
   if not (w/v/h).exists() and h!='bits/stdc++.h':continue
   for std in ['20','23','26']:yield v,h,std
def extra():
 covered=set(work())
 root=w/'s1'
 dep={str(p.relative_to(root)):set(re.findall(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]',p.read_text(errors='replace'),re.M)) for p in root.rglob('*') if p.is_file()}
 impacted={'bits/ranges_base.h'}
 while True:
  old=len(impacted)
  impacted|={p for p,d in dep.items() if d&impacted}
  if len(impacted)==old:break
 for h in sorted(impacted):
  h=h.removeprefix('x86_64-tizen-linux-gnu/')
  for std in ['20','23','26']:
   if ('s1',h,std) not in covered:yield 's1',h,std
extended='--extra' in sys.argv
with cf.ThreadPoolExecutor(3) as ex,open(r/('extra-headers.tsv' if extended else 'headers.tsv'),'w') as f:
 print('tree\theader\tstd\trc0\trc1\tdiag0\tdiag1\tadded\tremoved',file=f)
 for result in ex.map(check,extra() if extended else work()): print(*result,sep='\t',file=f,flush=True)
