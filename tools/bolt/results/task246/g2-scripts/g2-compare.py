import g2_log,csv,re
from acquire import DATA,OUT,git
from probe import compiler,admit
from pathlib import Path
from collections import Counter
d=DATA/'g2'
def rows(name):return list(csv.DictReader((OUT/('g2-'+name+'.tsv')).open(),delimiter='\t'))
with (OUT/'g2-legacy-gates.tsv').open('w') as f:
 print('layer\tcommit\theader\tmode\tR_rc\tresult',file=f)
 for layer in ['l1','l2']:
  for r in rows('intermediate-'+layer):
   if r['result']!='FAIL':continue
   p=d/'gate';p.mkdir(exist_ok=True)
   (p/'a.cc').write_text('#include <'+r['standalone_header']+'>\n')
   res=compiler('R',['-std=gnu++'+r['mode'],'-fsyntax-only','a.cc'],p)
   ok=res['rc']==1 and 'requires compiler and library support' in res['stderr']
   print(layer,r['commit'],r['standalone_header'],r['mode'],res['rc'],'PASS' if ok else 'FAIL',sep='\t',file=f)
with (OUT/'g2-case-pairs.tsv').open('w') as f:
 print('case\tmode\tbaseline\tbefore\ttree\tafter\ttransition',file=f)
 before={(r['tree'],r['case'],r['mode']):r['result'] for r in rows('before')}
 for r in rows('final'):
  case,m,tree=r['case'],r['mode'],r['tree']
  tag={'L1F':'S0F','L2F':'S1F'}[tree]
  if case in ['H7a','H7b']:tag='old'+case[-1]
  if case=='G8multi':tag='S0'
  a=before[tag,case,m]
  print(case,m,tag,a,tree,r['result'],'FIXED' if a=='FAIL' and r['result']=='PASS' else 'CONTROL' if a==r['result']=='PASS' else 'UNVERIFIED',sep='\t',file=f)
 for tag,ref in [('S1F','fix/s1'),('L2F','refs/verify/g2-l2')]:
  src=git('show',ref+':libstdc++-v3/include/std/mdspan')
  if tag=='S1F':previous='FAIL' if '__glibcxx_submdspan' in src else 'PASS'
  else:print('H10-source',23,'S1F',previous,'L2F','PASS' if '__glibcxx_submdspan' not in src else 'FAIL','source',sep='\t',file=f)
with (OUT/'g2-release-comparison.tsv').open('w') as f:
 print('branch\ttree\tpath\tinitial\tlocal_util\tcompat_header\tparent_control\tadjusted_expectation\tresult',file=f)
 for b,t in [('gcc15','L1F'),('gcc15','L2F'),('gcc16','L2F')]:
  def index(prefix):return {(r['tree'],r['test']):r['result'] for r in rows(prefix+b+'-'+t)}
  init=index('');retry=index('retry-');control=index('control-');adj=index('adjusted-') if b=='gcc15' else {}
  for k,a in init.items():
   name=k[1];vals=[a,retry.get(k,'-'),control.get(k,'-')]
   status='PASS' if 'PASS' in vals else 'FAIL'
   print(b,t,name,*vals,control.get(('S0F' if t=='L1F' else 'S1F',name),'-'),adj.get(k,'-'),status,sep='\t',file=f)
