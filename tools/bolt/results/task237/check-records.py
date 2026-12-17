"""Verify completed result batches use one fixed input set per mode."""
import json
import math
from pathlib import Path

worktree = Path.cwd().parent/'report'
evidence = worktree/'tools/bolt/results/task237'
chromium = json.loads((evidence/'chromium-inputs.json').read_text())
tizen = json.loads(Path('../../task229/report/tools/bolt/results/task229/manifest.json').read_text())
receipts = []
for summary in sorted(evidence.glob('*/*/*/summary.json')):
    suite, group, mode = summary.relative_to(evidence).parts[:3]
    manifest = chromium if suite == 'chromium' else tizen['single_inputs' if mode == 'single' else 'inputs']
    variants = group.split('-')
    expected = {item['id'] for item in manifest}
    rounds = 5 if mode == 'single' else 10
    affinity = None
    completed = 0
    stats = json.loads(summary.read_text())
    for rnd in range(-1, rounds):
        for v in variants:
            batch = json.loads((summary.parent/f'{rnd}-{v}.json').read_text())
            rows = batch['rows']
            assert len(rows)==len(expected)==len({row['tu'] for row in rows})
            assert {row['tu'] for row in rows} == expected, (suite,group,mode,v,rnd)
            assert all(row['round']==rnd and row['compiler']==v for row in rows)
            assert all(math.isfinite(row['cpu_s']) and row['cpu_s']>0 and row['rss_kib']>0 for row in rows)
            cpus = frozenset(row['cpu'] for row in rows)
            affinity = affinity or cpus
            assert cpus==affinity and cpus.issubset({1,2,3,4})
            assert batch['batch']['wall_s']>0
            if rnd >= 0:
                completed+=len(rows)
    assert affinity == ({1} if mode=='single' else {1,2})
    assert all(stats[v]['median_cpu_s']>0 and stats[v]['median_wall_s']>0 for v in variants)
    receipts.append(dict(suite=suite,variants=variants,mode=mode,input_count=len(expected),
                         formal_rounds=rounds,cpus=sorted(affinity),formal_successes=completed,
                         warmup_successes=len(expected)*len(variants)))
(evidence/'verified-batches.json').write_text(json.dumps(receipts,indent=2)+'\n')
for d in receipts:
    print(d)
