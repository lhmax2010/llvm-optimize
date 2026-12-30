from train_e6 import *
from collections import Counter
import json
rows=plan_inputs()
held=sum(load(evidence/'heldout-inputs.json').values(),[])
for x in held:
 assert sha(x['path'])==x['sha256']
assert len(set(x['sha256'] for x in rows+held))==len(rows+held)
assert len(set(x['source_sha256'] for x in rows[38:]+held))==70
proof={}
for item in load(evidence/'package-selection.json')['rows']:
 k=item['package']
 p=evidence/(k+'-corpus.json')
 d=load(p)
 checked=[json.loads(line) for line in (evidence.parent/'logs/screen'/(k+'.jsonl')).read_text().splitlines()]
 selected=d['train']+d['heldout']
 assert all(any(rec['sha256']==r['source_sha256'] and rec['exit']==0 for rec in checked) for r in selected)
 assert not any(Path(r['source']).name.startswith(('_version','contractdescriptorstub')) for r in selected)
 proof[k]=dict(revision=d['source_revision'],graph_paths=d['compile_graph_paths'],train=len(d['train']),heldout=len(d['heldout']),worker_log_sha256=d['worker_log_sha256'],rpm_count=len(d['root_receipt']),selected_languages=dict(Counter(r['language'] for r in selected)),rejected=sum(rec['exit']!=0 for rec in checked),receipt_sha256=sha(p))
print(proof)
receipt('input-verification.json',dict(sets=proof,train=len(rows),extra=len(rows)-38,holdout=len(held),unique_training_and_holdout_inputs=len(rows+held),screen_compiler=sha(t240/'root/usr/bin/clang-22')))
