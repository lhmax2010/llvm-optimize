import itertools
import json
from pathlib import Path
from random import Random
from statistics import median
from collections import Counter

from repository import local

out=local.parent/'report/tools/bolt/results/task230'
source=json.loads((out/'package-sources.json').read_text())
variants=['T-B0','T-B3']
if (out/'T-B1-rpm-audit.json').is_file():
    variants.insert(1,'T-B1')
labels=('cpu_seconds','wall_seconds')

def distribution(values):
    indexes=list(range(len(values)))
    exact=sorted(median(values[i] for i in sample) for sample in itertools.product(indexes,repeat=len(indexes)))
    return {'point':median(values),'ci95':[exact[int(.025*(len(exact)-1))],exact[int(.975*(len(exact)-1))]],
            'paired_rounds':values, 'method':'exact enumeration of paired-round bootstrap resamples'}

def represent(row):
    return {n:row[n] for n in (*labels,'max_memory_bytes','clang_share_lower_bound','clang')}

def pgo_over_bolt(data):
    if 'T-B1' not in data:
        return {}
    return {k:distribution([q[k]/p[k] for p,q in zip(data['T-B1'],data['T-B3'])]) for k in labels}

def metrics(data):
    a=data['T-B0']
    metrics={}
    for variant,b in data.items():
        stats={key:median(row[key] for row in b) for key in labels}
        stats.update(max_memory=max(row['max_memory_bytes'] for row in b),
                     clang_share_lower_bound=median(row['clang_share_lower_bound'] for row in b))
        metrics[variant]={'runs':[represent(r) for r in b],'median':stats,
            'ratio_to_T-B0':{key:distribution([y[key]/x[key] for x,y in zip(a,b)]) for key in labels}}
    return metrics

data={}
missing=[]
correctness={}
for pkg in source:
    r={}
    for v in variants:
        r[v]=[]
        for num in range(1,4):
            p=out/'builds'/pkg/f'{num:02d}-{v}.json'
            info=json.loads(p.read_text()) if p.exists() else {}
            if info.get('status')=='PASS':
                r[v].append(info)
            else:missing.append([pkg,v,num,info.get('status','not run')])
    if all(len(b)==3 for b in r.values()):data[pkg]=r
    for num in range(1,4):
        p=out/'correctness'/pkg/f'round-{num:02d}.json'
        if not p.exists():
            missing.append([pkg,'RPM comparison',num,'not run'])
            continue
        summary={}
        for variant,d in json.loads(p.read_text()).items():
            categories=Counter(change['kind'] for item in d['outputs'].values()
                               for change in item['elf_changes'].values())
            summary[variant]={'unexpected_build_root_changes':len(d['non_llvm_changes']),
                              'extra_or_missing_rpms':d['only_left_rpms']+d['only_right_rpms'],
                              'elf_comparisons':sum(row['left_elfs'] for row in d['outputs'].values()),
                              'elf_path_sets_differ':sum(row['left_elfs']!=row['right_elfs'] for row in d['outputs'].values()),
                              'elf_differ':sum(len(row['elf_changes']) for row in d['outputs'].values()),
                              'elf_difference_kinds':dict(categories)}
        correctness.setdefault(pkg,{})[str(num)]=summary
results={'variants':variants,'method':{'ratio':'median of within-round variant/baseline ratios',
         'ci':'paired round bootstrap; percentile limits are not robust with only three rounds'},
         'packages':{p:metrics(r) for p,r in data.items()},'correctness':correctness,'incomplete':missing,
         'T-B3_over_T-B1':{p:pgo_over_bolt(r) for p,r in data.items()} if 'T-B1' in variants else {}}
if data:
    total={}
    for v in variants:
        total[v]=[]
        for i in range(3):
            rows=[r[v][i] for r in data.values()]
            cpu=sum(r['cpu_seconds'] for r in rows)
            clang=sum(r['clang']['seconds_lower_bound'] for r in rows)
            total[v].append({**{k:sum(r[k] for r in rows) for k in labels},
               'max_memory_bytes':max(r['max_memory_bytes'] for r in rows),
               'clang_share_lower_bound':clang/cpu,
               'clang':{'seconds_lower_bound':clang,
                        'observed_processes':sum(r['clang']['observed_processes'] for r in rows)}})
    results['aggregate']=metrics(total)
    if 'T-B1' in variants:
        results['T-B3_over_T-B1']['aggregate']=pgo_over_bolt(total)
    if len(data)>1:
        rng=Random(230)
        selected=sorted(data)
        intervals={v:{k:[] for k in labels} for v in variants[1:]}
        for _ in range(10000):
            resample=rng.choices(selected,k=len(selected))
            orders=rng.choices([0,1,2],k=3)
            for v in intervals:
                for key in labels:
                    intervals[v][key].append(median(
                        sum(data[p][v][i][key] for p in resample)/
                        sum(data[p]['T-B0'][i][key] for p in resample) for i in orders))
        results['aggregate_clustered_ci']={
           v:{k:[sorted(vs)[249],sorted(vs)[9749]] for k,vs in vals.items()}
           for v,vals in intervals.items()}
        results['method']['aggregate_clustered_ci']='10000 resamples of both packages and matched round indices (seed 230)'
(out/'package-statistics.json').write_text(json.dumps(results,indent=2)+'\n')
print(f'{len(data)}/{len(source)} packages complete, {len(missing)} missing build or correctness checkpoints')
