import json
from acquire import OUT,DATA,digest,git
import collections
from pathlib import Path
b=DATA.parent/'gccbuild'
results={}
for t,prefix,rev in [('R','h-R','base'),('L1F5','m-h-L1F5','refs/verify/g5-first')]:
 def load(n):return json.loads((OUT/f'{prefix}-{n}.json').read_text())
 s=load('symbols')
 a=load('abi')
 assert (OUT/(prefix+'.revision')).read_text().strip()==git('rev-parse',rev).strip()
 assert digest(b/t/'libstdc++.so')==s['sha256']
 z={'exports':sorted(set(n.split('@')[0] for n,*_ in s['symbols'])),'versioned':sorted(n for n,*_ in s['symbols']),'bindings':[tuple(r) for r in s['symbols']],'versions':s['versions'],'nodes':s['nodes'],'parents':s['inheritance']}
 if t=='R':ref=z;abi=a
 results[t]={'counts':{k:len(v) for k,v in z.items()},'abi':a,'abi_same_as_R':a==abi,'deltas':{k:{'added':list((collections.Counter(v)-collections.Counter(ref[k])).elements()),'removed':list((collections.Counter(ref[k])-collections.Counter(v)).elements())} for k,v in z.items()},'parents_order_equal':z['parents']==ref['parents']}
(OUT/'m-h-comparison.json').write_text(json.dumps(results,indent=2)+'\n')
assert all(not any(x.values()) for x in results[t]['deltas'].values()) and a==abi and a['compare']==a['make_check_abi']==0 and results[t]['parents_order_equal']
