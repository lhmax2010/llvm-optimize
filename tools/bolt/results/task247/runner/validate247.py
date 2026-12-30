from shared import *
import re
out=phases[244].parent
base=phases[244]
proof=load(base/'L6-compiler.json')
r=load(base/'L6-rewrite.json')
assert proof['options']==load(phases[243]/'E-compiler.json')['options']
assert sha(work/proof['path'])==proof['sha256']==r['elf_sha256']==load(base/'L6-runtime.json')['files']['usr/bin/clang-22']
assert r['strip']['preserved'] and max(r['counts']['R'],r['counts']['S_over_N'])<=.05
assert all(x['pass'] for x in load(base/'L6-phdr.json'))
assert all(x['flags']==['RW'] for x in load(base/'L6-stack.json').values())
assert all(not row['violation_count'] for row in load(base/'L6-ninja.json').values())
assert load(base/'L6-runtime.json')['audit']['status']=='PASS'
plan=load(base/'L6-training-plan.json')
assert len(plan)==68
pairs=[]
for name,key in [('G2-G3','profdata'),('G6','fdata')]:
 doc=load(base/(name+'.json'))
 assert [(x['input'],x['input_sha256']) for x in doc['training']]==[(x['name'],x['sha256']) for x in plan]
 assert all(r['object'] and r['profiles'] and r['returncode']==0 for r in doc['training'])
 digest=doc[key]['sha256']
 assert digest==sha(work/'training'/('E3-clang.'+key))
 pairs.append(dict(phase=name,inputs=len(plan),profiles=sum(len(r['profiles']) for r in doc['training']),digest=digest))
assert pairs[1]['digest']==r['profile_sha256']
for row in map(json.loads,(out/'admissions.jsonl').read_text().splitlines()):
 if row['admitted']:
  assert row['mem_available']>=row['memory_max']+4*gib and row['memory_max']>=row['peak']*1.15
  if '-corpus-' not in row['unit']: assert row['load1']<2 and row['l_done']=='done'
save(base/'L6-checks.json',dict(pairs=pairs,policy_matches_E=True,local_gates='PASS',identical_training_order=True,clang=proof['sha256']))
