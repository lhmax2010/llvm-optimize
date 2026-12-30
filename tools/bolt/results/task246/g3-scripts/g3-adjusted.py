import csv
import g2_log
from acquire import OUT,DATA,git
from probe import PREFIX,admit,command,compiler
import re,sys,os,json,shutil,subprocess as sp,shlex
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
g=DATA/'g3';mode,label,workers=sys.argv[1:4]; n=int(workers)
root=g/'tests'/mode/label;root.mkdir(parents=True,exist_ok=True)
suite=g/label/'libstdc++-v3/testsuite'
if mode=='gcc15':suite=DATA/'g2/expect15'
if mode=='gcc16':suite=DATA/'g2/gcc16'
h={'R':DATA/'R/root'/PREFIX,'S0':DATA/'d/headers','S0F':DATA/'e/release-headers/S0F','S1F':DATA/'e/release-headers/S1F','olda':DATA/'g/headers/olda','oldb':DATA/'g/headers/oldb','L1F3':g/'headers/L1F3',label:g/'headers'/label}
ts='libstdc++-v3/testsuite/'
def jobs():
 if mode=='regress':
  start,end=('S0','refs/verify/g3-l1') if label=='L1F3' else ('refs/g3/l1','refs/verify/g3-l2')
  if label=='L1F3opt':start,end='refs/verify/g3-opt~6','refs/verify/g3-opt'
  files=[x[len(ts):] for x in git('diff','--name-only',start,end,'--',ts).splitlines()]
  if False:files+=['25_algorithms/sort/118209.cc','25_algorithms/stable_partition/buffer-name.cc']
 else:
  files=[]
  for p in sorted(suite.rglob('*.cc')):
   f=str(p.relative_to(suite))
   if mode=='gcc15':
    if not f.startswith('23_containers/') or not re.search(r'(from|insert|append|assign)_range',p.read_text(errors='ignore')+f):continue
   elif not (f.startswith('23_containers/') or (f.startswith('25_algorithms/') and re.search(r'\branges\b|constrained',p.read_text(errors='ignore')+f))):continue
   files.append(f)
 for f in files:
  if not f.endswith('.cc'):continue
  s=(suite/f).read_text(errors='replace')
  std=23
  if re.search(r'target (?:\{ )?c\+\+26',s):std=26
  if '120931.cc' in f:std=98
  if '120397.cc' in f:std=17
  if mode=='regress':
   if 'target c++11' in s:std=11
   elif 'target c++17' in s:std=17
   elif 'target c++20' in s:std=20
   if '123180' in f:std=20
   if f.endswith('deduction.cc') and 'unordered' in f:std=17
  if 'dg-do run' in s and 'target c++23' in s:std=23
  before='S0F' if label=='L1F3' else 'S1F'
  if re.search('initializer-list-key|120931|insert_range_overloads|from_range_cvref|diagnostic-scope|90389',f):before='S0'
  if f.endswith('buffer-name.cc'):before='oldb'
  for t in [label]:
   yield t,f,std,s
def do(job):
 tag,f,std,s=job
 sub=root/('adjusted_'+tag+'_'+f.replace('/','_'));sub.mkdir(exist_ok=True)
 opts=['-std=gnu++'+str(std),'-I/test/adapt','-I/test/src/util','-I/test/src/util/ext','-I/test/src','-fmax-errors=3']

 for flags in re.findall('dg-options "([^"]*)"',s):
  opts.extend(x for x in shlex.split(flags) if not x.startswith('-std='))
 if 'dg-require-debug-mode' in s or 'target debug_mode' in s:opts+=['-D_GLIBCXX_DEBUG']
 negative=bool(re.search(r'\bdg-error\b',s));crash='dg-shouldfail' in s
 run=not negative and (not re.search(r'dg-do (compile|assemble|preprocess)',s) and ('main(' in s or 'main (' in s))
 def result(x,phase):
  return '\t'.join([tag,f,str(std),x,phase])
 admit()
 extra=['--ro-bind',str(h[tag]),'/'+PREFIX,'--ro-bind',str(suite),'/test/src','--ro-bind',str(helpers),'/test/adapt']
 args=[*opts,'src/'+f,*(['-o','a'] if run else ['-fsyntax-only'])]
 r=compiler('R',args,sub,extra=extra,timeout=100)

 if r['rc'] and ('undefined reference' in r['stderr'] or 'ld returned' in r['stderr']):
  r=compiler('R',args+['src/util/testsuite_hooks.cc','src/util/testsuite_allocator.cc'],sub,extra=extra,timeout=100)
 if r['rc']:
  if negative and 'fatal error:' not in r['stderr']:return result('PASS','negative compile (diagnostic text UNVERIFIED)')
  return result('FAIL','compile')
 if negative:return result('FAIL','accepted')
 if f.endswith('diagnostic-scope.cc') and 'ranges/' in f and not re.search('warning:.*zero-size array',r['stderr']):return result('FAIL','suppressed')
 if not run:return result('PASS','compile')
 r=command('R',['./a'],sub,extra=['--setenv','UBSAN_OPTIONS','halt_on_error=1'],timeout=15)

 (sub/'a').unlink(missing_ok=True)
 return result('PASS' if (r['rc']==0 if not crash else r['rc'] in [-6,134]) else 'FAIL','run')

helpers=g/'compat'; (helpers/'bits').mkdir(exist_ok=True,parents=True)
(helpers/'bits/stdexcept_throw.h').write_text('#include <bits/functexcept.h>\n')
src=OUT/f'g3-retry-{mode}-{label}.tsv'
failed={r['test'] for r in csv.DictReader(src.open(),delimiter='\t') if r['tree']==label and r['result']=='FAIL'}
todo=[(tag,*j[1:]) for j in jobs() if j[1] in failed for tag in [label] if 'alloc_ptr' not in j[1] and ('flat_' not in j[1] or label=='L2F3')]
def attempt(j):
 global helpers
 return do(j)
with ThreadPoolExecutor(n) as pool,(OUT/f'g3-adjusted-{mode}-{label}.tsv').open('w') as f:
 print('tree\ttest\tmode\tresult\tphase',file=f)
 for line in pool.map(attempt,todo):print(line,file=f,flush=True)
