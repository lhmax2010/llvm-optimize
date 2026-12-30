import csv, json, os, sys
from concurrent.futures import ThreadPoolExecutor
from acquire import DATA,OUT
from probe import admit
import l_replay_lib as replay
plan={row["index"]:row for row in json.loads((replay.G4/"actual-g4-plan.json").read_text())}
selected=json.loads((OUT/"tu-selection.json").read_text())
tus=[plan[row["g4_index"]] for row in selected["selected"]]
assert len(tus)==60
paths=dict(R=DATA/"R/root"/replay.PREFIX,S0=DATA/"d/headers",S0F=DATA/"e/release-headers/S0F",L1F4=DATA/"l/headers/L1F4",L1F4opt=DATA/"l/headers/L1F4opt")
paths.update({n:DATA/'l/headers'/n for n in ('preString','withString')})
launch={}
def run(job):
    admit()
    row=replay.test(job,launch)
    assert row['exit']==0 and row.get('code')
with ThreadPoolExecutor(max_workers=4) as pool:
    for g in sys.argv[1:]:
        assert paths[g].is_dir()
        launch["l-"+g]=[str(paths[g]) if x==str(paths['R']) else x for x in replay.launcher("R")]
        list(pool.map(run,[("l-"+g,tu) for tu in tus]))
if len(sys.argv)>1:sys.exit()
from acquire import digest
manifest=json.loads((OUT/'replay-inputs.json').read_text())
hashes={key:digest(path) for key,path in [('driver_sha256',replay.HERE/'g4-bootstrap/usr/bin/clang-22'),('profile_sha256',replay.HERE/'build-pgo/pgo-profiles/clang.profdata'),('historical_argv_sha256',replay.G4/'actual-g4-plan.json')]}
assert all(manifest[k]==v for k,v in hashes.items())
assert all(any('clang.profdata' in a for a in t['argv']) for t in tus)
weights={}
with (OUT/'tu-weighted-functions.tsv').open() as f:
 for r in csv.DictReader(f,delimiter='\t'):weights[r['source'],r['normalized_function']]=int(r['branch_weight'])
den=selected['denominator_all_branch_record_weight']
order=['R','S0','L1F4','L1F4opt','S0F','preString','withString']
data={}
warn={}
for g in order:
 data[g]=[json.loads((replay.HERE/'build-pgo/artifacts'/f"l-{g}-{t['index']:05}.json").read_text()) for t in tus]
 assert all(a['exit']==0 and a['code'] and a['source']==t['source'] for a,t in zip(data[g],tus))
 warn[g]=sorted(set().union(*(a['warnings'] for a in data[g])))
hashes.update(tu_indices=[t['index'] for t in tus],selection_sha256=digest(OUT/'tu-selection.json'),pgo_names=warn)
(OUT/'l-replay-inputs.json').write_text(json.dumps(hashes,indent=2)+'\n')
with (OUT/'l-replay.csv').open('w') as f,(OUT/'l-replay-detail.csv').open('w') as d:
 w=csv.writer(f,lineterminator='\n')
 z=csv.writer(d,lineterminator='\n')
 w.writerow('baseline,group,tus,common_functions,changed_functions,unpaired_functions,comparable_weight,changed_weight,full_D_weight,changed_share_comparable,changed_share_full_D,pgo_unique,pgo_new,pgo_lost'.split(','))
 z.writerow('baseline,group,source,common,changed,unpaired,comparable_weight,changed_weight,baseline_pgo,group_pgo'.split(','))
 for l,r in [(b,g) for b in ['R','S0'] for g in order]+[('L1F4','L1F4opt'),('preString','withString'),('withString','L1F4')]:
  totals=[0]*5
  for a,b in zip(data[l],data[r]):
   path=a['source'].removeprefix(replay.CANONICAL+'/')
   x,y=a['code'],b['code']
   common=x.keys()&y.keys()
   dif={n for n in common if x[n]!=y[n]}
   row=[len(common),len(dif),len(x.keys()^y.keys()),sum(weights.get((path,n),0) for n in common),sum(weights.get((path,n),0) for n in dif)]
   totals=[i+j for i,j in zip(totals,row)]
   z.writerow([l,r,path,*row,len(a['warnings']),len(b['warnings'])])
  w.writerow([l,r,len(tus),*totals,den,totals[-1]/totals[-2],totals[-1]/den,len(warn[r]),len(set(warn[r])-set(warn[l])),len(set(warn[l])-set(warn[r]))])
