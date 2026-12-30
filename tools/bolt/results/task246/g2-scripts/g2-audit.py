from acquire import DATA,OUT,git,digest
import re,subprocess as sp
from pathlib import Path
from email.parser import BytesParser
s=OUT/'g-patches'
with (OUT/'g2-series.tsv').open('w') as f:
 print('layer','index','patch','sha256','author','subject','tests','result',sep='\t',file=f)
 for layer,base in [('l1','S0'),('l2','refs/g2/l1')]:
  hashes=git('rev-list','--reverse',base+'..refs/g2/'+layer).splitlines()
  for i,(p,h) in enumerate(zip(sorted((s/layer).glob('[0-9]*.patch')),hashes,strict=True),1):
   b=git('show','-s','--format=%B',h)
   assert all(x+':' in b for x in ['Problem','Root cause','Reproducer','Fix','Upstream','Verification'])
   assert not re.search(r'github|bolt-v4|task246|/home/|\bAI\b|anthropic|openai',b,re.I)
   tests=[x for x in git('diff','--name-only',h+'^',h,'--','libstdc++-v3/testsuite').splitlines() if x.endswith('.cc')]
   assert tests
   assert not re.search(r'^\+.*dg-options.*-std=',p.read_text(),re.M)
   author=git('show','-s','--format=%an <%ae>',h).strip()
   print(layer,i,p.name,digest(p),author,b.splitlines()[0],len(tests),'PASS',sep='\t',file=f)
   if layer=='l1' and i==3:
    orig=sp.check_output(['git','-C',DATA/'g/tree','show','--format=','5f44b1776e7'])
    def pid(data):return sp.check_output(['git','patch-id','--stable'],input=data).split()[0]
    assert pid(orig)==pid(git('show','--format=',h).encode())
   if layer=='l1' and i==7:assert author=='Hao Lin <hao.lin@samsung.com>'
   if layer=='l2' and i in (4,9):assert '\nNote: L1 patch 0004' in b
  for src in ['vector/cons/from_range.cc','priority_queue/members/push_range.cc']:
   assert (DATA/'g2/gcc15/23_containers'/src).read_bytes()==(DATA/'g2/L1F/libstdc++-v3/testsuite/23_containers'/src).read_bytes()
  assert git('rev-parse','refs/g2/'+layer+'^{tree}')==git('rev-parse','refs/verify/g2-'+layer+'^{tree}')
