"""Check all completed timing records and the observed RPM timestamp changes."""
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess as sp

from repository import local

out=local.parent/'report/tools/bolt/results/task230'
stats=json.loads((out/'package-statistics.json').read_text())
assert len(stats['packages'])==8 and not stats['incomplete']
assert json.loads((out/'admission.json').read_text())['controlled']
runs={}
clock=[]
j7={}
headers={}
pattern=re.compile(r'(?:\+ (?:/bin/|/usr/bin/)?make .*?-j7|--parallel=0?7(?:\s|$))')
for p in sorted((out/'builds').glob('*/*.json')):
    row=json.loads(p.read_text())
    assert row['status']=='PASS' and row['compile_jobs']==7
    assert row['cpus']==list(range(1,8))
    assert row['initial_environment']['governor']=={str(i):'performance' for i in range(1,8)}
    assert row['final_environment']['governor']==row['initial_environment']['governor']
    assert 'oom_kill 0' in row['memory_events']
    line=next(l for l in Path(row['raw_log']).read_text().splitlines() if pattern.search(l) and 'rpm --' not in l)
    j7[str(p.relative_to(out))]=line
    clock.append((row['initial_environment']['at'],row['final_environment']['at']))
    runs[(row['package'],row['variant'],row['round'])]=row
    # Query the immutable RPM headers outside all measured run windows.
    for key,v in row['rpm_outputs'].items():
        raw=sp.check_output(['rpm','-qp','--qf','%{BUILDTIME}\t%{BUILDHOST}\t%{SOURCERPM}\n',v['path']],text=True)
        t,host,src=raw.rstrip('\n').split('\t')
        headers[v['path']]={'buildtime':int(t),'buildhost':host,'source_rpm':src}
assert len(runs)==72
fields=Counter()
for attempts in sorted((out/'correctness').glob('*/*.json')):
    package=attempts.parent.name
    n=int(attempts.stem.split('-')[-1])
    for pair,rec in json.loads(attempts.read_text()).items():
        candidate,baseline=pair.split('/')
        a=runs[(package,baseline,n)]['rpm_outputs']
        b=runs[(package,candidate,n)]['rpm_outputs']
        assert rec['same_non_llvm'] and rec['identical_source'] and rec['identical_build_config']
        assert set(a)==set(b)
        for name in a:
            x=headers[a[name]['path']]; y=headers[b[name]['path']]
            if a[name]['sha256']!=b[name]['sha256']:
                fields['different_rpm_sha256']+=1
            row=rec['outputs'][name]
            if row['elf_changes'] or row['only_left'] or row['only_right']:
                fields['different_loaded_content_or_path']+=1
            for k in x:
                if x[k]!=y[k]:fields[f'different_{k}']+=1
start=datetime.fromisoformat(min(t for t,_ in clock))
end=datetime.fromisoformat(max(t for _,t in clock))
assert fields['different_loaded_content_or_path']==0
(out/'benchmark-verification.json').write_text(json.dumps({
    'status':'PASS','runs':len(runs),'start_pst':start.isoformat(),'end_pst':end.isoformat(),
    'elapsed_seconds':(end-start).total_seconds(),
    'measured_gbs_seconds':sum(r['wall_seconds'] for r in runs.values()),
    'all_governors_performance':True,'all_worker_memory_events_oom_kill_zero':True,
    'confirmed_parallel_invocations':j7,'rpm_header_differences':dict(fields),
    'rpm_headers':headers},indent=2)+'\n')
print(len(runs),'complete controlled builds,',round((end-start).total_seconds(),1),'seconds total',dict(fields))
