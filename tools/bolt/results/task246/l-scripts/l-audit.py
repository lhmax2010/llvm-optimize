from acquire import DATA,OUT,git
import csv,json,subprocess as sp,hashlib,re
from pathlib import Path
def rows(name):return list(csv.DictReader((OUT/f'l-{name}.tsv').open(),delimiter='\t'))
def up(*a):return sp.check_output(['git','-C',DATA/'g/tree',*a]).decode().strip()
series=rows('series')
assert len(series)==107
checks=[]
def at(t):return 'refs/verify/g4-'+t
for item in series:
 c=item['commit'];old=item['original'];layer=item['layer'];n=item['number']
 r=git('show','-s','--format=%an%n%ae%n%aI%n%s',c).strip()
 assert r==(up('show','-s','--format=%an%n%ae%n%aI%n%s',old) if item['source']=='upstream' else git('show','-s','--format=%an%n%ae%n%aI%n%s',old).strip())
 msg=git('show','-s','--format=%B',c)
 assert all(re.search('^'+k+':',msg,re.M) for k in ('Problem','Root cause','Reproducer','Fix','Upstream','Verification'))
 for sha,title in re.findall('^([a-f0-9]{40}) (.+)$',msg.partition('Upstream titles')[2],re.M):
  assert up('show','-s','--format=%s',sha)==title,(layer,n,sha,title,up("show","-s","--format=%s",sha))
 p,=(OUT/'g4-patches'/layer).glob(n+'-*.patch')
 delta=git('diff','--name-only',c+'^',c).strip().splitlines()
 if layer=='l2' and n=='0009':
  assert len(delta)==2 and all('flat_' in x for x in delta)
 checks.append([layer,n,hashlib.sha256(p.read_bytes()).hexdigest(),'PASS',','.join(delta)])
with (OUT/'l-audit.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow('layer number sha256 metadata changed_files'.split());w.writerows(checks)
assert len(rows('am-trees'))==25+30+102+107
for x in rows('upstream-tests'):
 p=x['path'];ref=at('l1')+'~'+str(25-int(x['number']))
 assert git('rev-parse',ref+':'+p).strip()==x['upstream_blob']
 assert git('rev-parse',at('l2opt')+':'+p).strip()==x['upstream_blob']
assert len(rows('upstream-tests'))==7
headers=['basic_string.h','cow_string.h']
def diff(rev):return git('diff','--name-only',rev+'^',rev,'--','libstdc++-v3/include').splitlines()
assert diff(at('l1')+'~1')==['libstdc++-v3/include/bits/'+h for h in headers]
assert diff(at('l1'))==['libstdc++-v3/include/bits/deque.tcc']
for a,b in [('refs/g3/l2','refs/verify/g4-l2'),('refs/verify/g3-l2opt','refs/verify/g4-l2opt')]:
 paths=git('diff','--name-only',a,b,'--','libstdc++-v3/testsuite/23_containers/*map/cons/deduction.cc')
 assert not paths.strip()
assert all(len(list((OUT/'g4-patches'/k).glob('*.patch')))==n for k,n in [('l1',25),('l1-opt',5),('l2',77)])
assert len(rows('series'))==len(checks)
