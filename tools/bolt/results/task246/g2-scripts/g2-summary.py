from acquire import DATA,OUT,git
from collections import Counter
from pathlib import Path
import json,csv,os
def rows(x):return list(csv.DictReader((OUT/('g2-'+x+'.tsv')).open(),delimiter='\t'))
def data(x):return json.loads((OUT/('g2-'+x+'.json')).read_text())
def pairs(v):return dict(Counter('PASS' if i else 'FAIL' for i in v))
def compile_ok(x):return all(y['rc']==0 for y in (x if type(x)==list else [x]))
def stats():
 out={}
 for name in ['features-L2F','existing-focused','flat-range-moves','modes-and-asan','added-regressions']:
  tests=data(name)
  for tag in set(t.get('group','L2F') for t in tests):
   selected=[t for t in tests if t.get('group','L2F')==tag]
   if name=='existing-focused':vals=[t['status']=='PASS' for t in selected]
   elif name=='added-regressions':vals=[t['pass']==t['expected'] for t in selected]
   else:vals=[compile_ok(t['compile']) and t['run'] and not t['run']['rc'] for t in selected]
   out[name+' '+tag]=pairs(vals)
 out['layout']=pairs(data('layouts')['checks'].values())
 out['symbol comparison']=pairs(not d['exports_added'] and not d['exports_removed'] for d in data('symbols')['delta'].values())
 for tag in ['L1F','L2F']:
  if (OUT/f'g2-mixed-{tag}.tsv').is_file():out[tag+' mixed']=pairs(r['link']==r['run']=='PASS' for r in rows('mixed-'+tag))
  out[tag+' regressions']=pairs(r['result']=='PASS' for r in rows('regress-'+tag) if r['tree']==tag)
  out[tag+' smoke']=pairs(r['result']=='PASS' for r in rows('intermediate-'+tag[:2].lower()) if r['mode']!='98' or r['standalone_header'].removeprefix('debug/') not in ('unordered_map','unordered_set','forward_list','random'))
 return out
if __name__=='__main__':print(json.dumps(stats(),indent=1))
