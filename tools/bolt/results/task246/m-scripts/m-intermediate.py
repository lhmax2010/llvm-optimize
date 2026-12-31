from pathlib import Path
s=Path('scripts/m-focus.py').read_text()
exec(s[:s.index("cl=Path(")])
L=OUT/'m-logs/intermediate';L.mkdir(exist_ok=True)
work=D/'intermediate';work.mkdir(exist_ok=True)
exec(s[s.index('def execute(it):'):s.index('with ThreadPoolExecutor')])
for n,t in [(13,'pre14'),(14,'post14')]:
 ref='refs/verify/g5-first~'+str(27-n)
 h=D/'headers'/t
 manifest=overlay(ref,h)
 (OUT/f'm-overlay-{t}.json').write_text(json.dumps(manifest,indent=2)+'\n')
 heads[t]=h
def at(n,p):
 return git('show','refs/verify/g5-first~'+str(27-n)+':libstdc++-v3/testsuite/23_containers/'+p)
for rel in ('modifiers/assign/assign_range.cc','bool/modifiers/assign/assign_range.cc','bool/cons/from_range.cc','modifiers/insert/insert_range.cc','bool/modifiers/insert/insert_range.cc'):
 case('0016',rel,'pre16 post16 v5',[23],at(16,'vector/'+rel))
case('0017','vector/insert_range.cc','post16 pre18 v5',[23],at(17,'vector/modifiers/insert/insert_range.cc'))
for h in 'map multimap unordered_map unordered_multimap set multiset unordered_set unordered_multiset'.split():
 p=h+'/cons/from_range.cc'
 case('0004',h,'pre4 map4 pre14 post14 v5',[23],at(4,p))
with ThreadPoolExecutor(4) as pool,(OUT/'m-intermediate.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow('group test tree mode flags compile_rc run_rc cxx17_warnings result log'.split())
 for row in pool.map(execute,enumerate(jobs,1)):w.writerow(row);f.flush()
