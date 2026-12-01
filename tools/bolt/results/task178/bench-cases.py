from collections import Counter
from pathlib import Path
import json
import os
import resource
import shutil
import statistics
import sys
import time

from rewrite import A, W, helper, VARIANTS

sys.path.insert(0,str(W/'archive/task168'))
import paired
import retest
BENCH=retest.BENCH
OUT=A/'benchmark'

def copy_variant(name,binary,baseline):
    source=Path(baseline['root'])
    root=OUT/'private'/name
    for dirname in ('lib64','usr/lib64','usr/bin'):
        old=source/dirname
        if dirname=='usr/bin':
            (root/dirname).mkdir(parents=True)
        else:
            shutil.copytree(old,root/dirname,copy_function=os.link,symlinks=True)
    clang=root/'usr/bin/clang-22'
    os.link(binary,clang)
    base_loader=Path(baseline['loader'])
    loader=root/base_loader.relative_to(source)
    assert helper.digest(loader)==baseline['loader_sha256']
    return {'root':str(root),'clang':str(clang),'sha256':helper.digest(clang),
            'loader':str(loader),'loader_sha256':helper.digest(loader),
            'library_path':[str(root/Path(p).relative_to(source)) for p in baseline['library_path']]}

def main():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    options=[name for name in VARIANTS if name!='control']
    deadline=time.monotonic()+720
    while not all((A/'cases'/name/'qualification.json').is_file() for name in options):
        if time.monotonic()>deadline: raise TimeoutError('qualification receipts incomplete')
        time.sleep(10)
    prior=json.loads((W/'archive/task168/run/manifest.json').read_text())
    qb=json.loads((W/'archive/task177/benchmark/manifest.json').read_text())['variants']['V3q']
    assert helper.digest(qb['clang'])==qb['sha256']
    rows=prior['single_inputs']
    assert len(rows)==30 and len({r['id'] for r in rows})==30
    for row in rows:
        assert helper.digest(row['path'])==row['sha256'],row['id']
    raw,topology=retest.find_cores()
    cpu=prior['topology']['single_cpu']
    assert cpu in topology['p_cpu_ids']
    OUT.mkdir()
    fixed=OUT/'fixed'
    work=OUT/'work'
    fixed.mkdir()
    work.mkdir()
    variants={'QB':qb}
    unavailable={}
    for name in options:
        stage=A/'cases'/name
        receipt=json.loads((stage/'qualification.json').read_text())
        if 'shipping' not in receipt:
            unavailable[name]=receipt.get('failure','packaging failed before timing')
            continue
        assert helper.digest(stage/'clang.candidate')==receipt['shipping']['file_sha256']
        variants[name]=copy_variant(name,stage/'clang.candidate',qb)
    assert len(variants)>1
    path=fixed/'root'
    (OUT/'cpu-topology.csv').write_text(raw)
    helper.save(OUT/'manifest.json',{'inputs':rows,'cpu':cpu,'topology':topology,
                'variants':variants,'skipped':unavailable,'fixed_root':str(path),
                'qualification_scope':'all timed binaries are pre-patchelf packaged clang'})
    BENCH.measure=retest.measure
    os.sched_setaffinity(0,{topology['reserved_p_cpu']})
    recordings=[]
    for idx in range(6):
        label=f'round-{idx:02}' if idx else 'warmup'
        order=BENCH.rotation(tuple(variants), max(0,idx-1))
        run={'round':idx,'order':order,'environment_start':retest.environment([cpu]),'variants':{}}
        for name in order:
            print('BEGIN',retest.prior.now(),label,name,flush=True)
            active=BENCH.use_variant(variants[name],path)
            batch=retest.batch_with_environment(active,rows,[cpu],work,OUT/label/name)
            assert {m['cpu'] for m in batch['measurements']}=={cpu}
            run['variants'][name]=batch
            print('END',retest.prior.now(),label,name,round(batch['tu_cpu_seconds_sum'],3),
                  batch['all_passed'],flush=True)
        if idx:
            for name,batch in run['variants'].items():
                if any(m['anomalous'] for m in batch['measurements']):
                    args=BENCH.use_variant(variants[name],path)
                    extra=BENCH.repeat_batch(batch,args,rows,[cpu],work,OUT/label/name,0)
                    batch.update(anomaly_retries=extra['anomaly_retries'],retry_elapsed_seconds=extra['retry_elapsed_seconds'])
        native={m['tu']:m for m in run['variants']['QB']['measurements']}
        comparison=[]
        for name,batch in run['variants'].items():
            if name=='QB': continue
            for m in batch['measurements']:
                comparison.append({'variant':name,'tu':m['tu'],**BENCH.compare_objects(
                    native[m['tu']].get('object'),m.get('object'))})
        run.update(comparisons=comparison,environment_end=retest.environment([cpu]))
        helper.save(OUT/(label+'.json'),run)
        recordings.append(run)
        print(label,dict(Counter(c['status'] for c in comparison)),flush=True)
    paired.PAIRS=tuple((name,'QB') for name in variants if name!='QB')
    detail=paired.analyze(recordings[1:],rows,'178')
    summaries={}
    for name in variants:
        batches=[r['variants'][name] for r in recordings[1:]]
        summaries[name]={'median_cpu':statistics.median(b['tu_cpu_seconds_sum'] for b in batches),
                         'median_wall':statistics.median(b['elapsed_seconds'] for b in batches),
                         'compile_failures':sum(not b['all_passed'] for b in batches),
                         'retries':sum(len(b['anomaly_retries']) for b in batches),
                         'object_comparison':dict(Counter(c['status'] for r in recordings[1:]
                                                           for c in r['comparisons'] if c['variant']==name))}
    helper.save(OUT/'result.json',{'paired':detail,'summaries':summaries,'cpu':cpu,
                                  'skipped':unavailable,'formal_rounds':5,'tus':30})
    print(json.dumps(summaries),flush=True)

if __name__=='__main__':
    main()
