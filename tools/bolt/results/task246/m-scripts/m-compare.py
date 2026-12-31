import g2_log,csv,re
from acquire import DATA,OUT,git
from probe import compiler,admit
from pathlib import Path
from collections import Counter
d=DATA/'m'
def rows(name):return list(csv.DictReader((OUT/('m-'+name+'.tsv')).open(),delimiter='\t'))
with (OUT/'m-case-pairs.tsv').open('w') as f:
 print('case\tmode\tbaseline\tbefore\ttree\tafter\ttransition',file=f)
 before={(r['tree'],r['case'],r['mode']):r['result'] for r in rows('before')}
 for r in rows('final'):
  case,m,tree=r['case'],r['mode'],r['tree']
  tag={'L1F5':'S0F','L2F5':'S1F'}[tree.removesuffix('opt')]
  if case in ['H7a','H7b']:tag='old'+case[-1]
  if case=='G8multi':tag='S0'
  a=before[tag,case,m]
  print(case,m,tag,a,tree,r['result'],'FIXED' if a=='FAIL' and r['result']=='PASS' else 'CONTROL' if a==r['result']=='PASS' else 'OPTIONAL' if case in ('G6b','H5') and not tree.endswith('opt') and a==r['result']=='FAIL' else 'UNVERIFIED',sep='\t',file=f)
 for tag,ref in [('S1F','fix/s1'),('L2F5','refs/verify/g5-l2')]:
  src=git('show',ref+':libstdc++-v3/include/std/mdspan')
  if tag=='S1F':previous='FAIL' if '__glibcxx_submdspan' in src else 'PASS'
  else:print('H10-source',23,'S1F',previous,'L2F5','PASS' if '__glibcxx_submdspan' not in src else 'FAIL','source',sep='\t',file=f)
