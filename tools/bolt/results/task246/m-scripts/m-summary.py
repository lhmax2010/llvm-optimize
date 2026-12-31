import json,csv,hashlib,collections
from acquire import OUT as o,DATA as d,git
def rows(n):return list(csv.DictReader((o/('m-'+n+'.tsv')).open(),delimiter='\t'))
def obj(n):return json.loads((o/('m-'+n+'.json')).read_text())
def count(r,col):return dict(collections.Counter(t[col] for t in r))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert len(rows('series'))==len(rows('audit'))==109
assert all(sha(o/'g5-patches'/r['layer']/r['file'])==r['sha256'] for r in rows('audit'))
a=obj('am')
assert sum(x['count'] for x in a.values())==len(rows('am-trees'))==272
assert all(t['apply']=='PASS' for t in a.values())
assert git('rev-parse',(o/'m-h-L1F5.revision').read_text().strip()+'^{tree}').strip()==a['L1F5']['tree']
assert git('rev-parse','refs/verify/g5-first^{tree}').strip()==a['L1F5']['tree']
assert 'PASS: libstdc++-abi/abi_check' in (o/'m-dejagnu-abi.sum').read_text()
assert (o/'m-dg-R.txt').read_bytes()==(o/'m-dg-L1F5.txt').read_bytes()
h=obj('h-comparison')['L1F5']
assert h['abi_same_as_R'] and h['abi']['compare']==0 and not any(any(t.values()) for t in h['deltas'].values())
assert obj('symbols')['status']=='PASS' and obj('symbols')['comparably_compiled']==47
layout=obj('layouts')
assert all(layout['checks'].values()) and len(layout['checks'])==24
for arch in ['x86_64','armv7l']:
 assert layout['layouts'][arch+'-S1-gnu++23']==layout['layouts'][arch+'-L2F5opt-gnu++23']
for n in ['final','focus','intermediate']:
 assert all('124' not in (r.get('compile_rc'),r.get('run_rc')) for r in rows(n))
 assert all(r['result']=='PASS' for r in rows(n) if n=='final' or r['tree']=='v5')
assert len(rows('focus'))==832
assert all(x['pass']==x['expected'] for x in obj('added-regressions'))
assert all(x['status']=='PASS' for x in obj('existing-focused'))
for f in ['modes-and-asan','features-L2F5','flat-range-moves']:
 assert all(x['run']['rc']==0 for x in obj(f))
for x in rows('inline-mix'):
 want='CORRUPTED' if x['other_headers']=='withString' and x['first']=='other.o' else 'ok'
 assert x['content']==want and x['link_rc']==x['run_rc']=='0'
with (o/'m-summary.tsv').open('w') as out:
 w=csv.writer(out,delimiter='\t',lineterminator='\n')
 w.writerow(['endpoint','case_pass','fixed','control','e3_pass','reference_failure','missing','fail','lost_v4_pass','mixed_pass','exports_added','exports_removed'])
 for t in a:
  cases=[x for x in rows('case-pairs') if x['tree']==t and x['transition']!='source']
  tests=rows('testsuite-'+t)
  old={r['path'] for r in csv.DictReader((o/('l-testsuite-'+t.replace('5','4')+'.tsv')).open(),delimiter='\t') if r['status']=='PASS'}
  lost=old-{r['path'] for r in tests if r['status']=='PASS'}
  cc=count(cases,'transition');tt=count(tests,'status')
  print(t,cc,tt,'lost',lost)
  mix=rows('mixed-'+t)
  assert len(mix)==8 and all(r['link']==r['run']=='PASS' for r in mix)
  assert not lost and set(tt)=={'PASS','MISSING','R-FAIL'} and set(cc)=={'FIXED','CONTROL'}
  ds=obj('symbols')['delta'][t]
  w.writerow([t,len(cases),cc['FIXED'],cc['CONTROL'],tt['PASS'],tt['R-FAIL'],tt['MISSING'],tt.get('FAIL',0),len(lost),len(mix),len(ds['exports_added']),len(ds['exports_removed'])])
with (o/'m-focus-counts.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow('source group test tree pass fail'.split())
 for n in ['focus','intermediate']:
  groups=collections.defaultdict(collections.Counter)
  for r in rows(n):groups[r['group'],r['test'],r['tree']][r['result']]+=1
  for k,c in groups.items():w.writerow([n,*k,c['PASS'],c['FAIL']])
