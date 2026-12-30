import os,csv,sys,json,re,shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from acquire import DATA,OUT,git
from e_overlay import overlay
from probe import compiler,command,admit,PREFIX
D=DATA/'l';L=OUT/'l-logs'/'focus';L.mkdir(exist_ok=True)
work=D/'focus';work.mkdir(exist_ok=True)
suite=D/'L1F4/libstdc++-v3/testsuite'
ct=suite/'23_containers'
heads={'R':DATA/'R/root'/PREFIX,'S0':DATA/'d/headers','v3':DATA/'g3/headers/L1F3','v4':D/'headers/L1F4'}
tags={2:'pre3',3:'pre4',4:'map4',6:'pre7',7:'pre8',8:'pre9',9:'macros9',17:'pre18',18:'vec18',23:'preString',24:'withString'}
for n,t in tags.items():
 h=D/'headers'/t
 if not h.exists():
  manifest=overlay('refs/verify/g4-l1~'+str(25-n),h)
  (OUT/f'l-overlay-{t}.json').write_text(json.dumps(manifest,indent=2)+'\n')
 heads[t]=h
jobs=[]
def case(group,name,trees,modes,code,flags=(),run=True):
 if isinstance(code,Path):code=code.read_text()
 for t in trees.split():
  for m in modes:jobs.append((group,name,t,m,code,flags,run))
string=[
 ('to','auto t = std::vector<char>{\'a\',\'b\'} | std::ranges::to<std::string>(); return t!="ab";'),
 ('append','s.append_range(std::string("x")); return s!="abx";'),
 ('insert','s.insert_range(s.begin()+1, std::string("x")); return s!="axb";'),
 ('assign','s.assign_range(std::vector<char>{\'y\'}); return s!="y";'),
 ('replace','s.replace_with_range(s.begin(),s.begin()+1,std::string("zz")); return s!="zzb";')]
for abi in (0,1):
 for dbg in (False,True):
  fl=[f'-D_GLIBCXX_USE_CXX11_ABI={abi}']+['-D_GLIBCXX_DEBUG']*dbg
  for k,body in string:
   code='#include <ranges>\n#include <string>\n#include <vector>\nint main(){std::string s("ab");'+body+'}\n'
   case('string',k,'R v3 preString v4',[23],code,fl)
  case('string','integrated','v4',[23],suite/'21_strings/basic_string/cons/char/rvalue-range.cc',fl)
case('deque','two empty insertions','R v3 withString v4',[11,17,23],ct/'deque/modifiers/insert/empty-twice.cc')
case('deque','overloads','pre3 pre4 v4',[23],ct/'deque/modifiers/insert/insert_range_overloads.cc')
for hdr in ('unordered_map','unordered_set'):
 case('diagnostics',hdr,'R v3 pre8 v4',[11,14],f'#include <{hdr}>\n',['-Wsystem-headers','-Wc++17-extensions'],False)
for hdr in 'vector string deque forward_list list map set unordered_map unordered_set memory'.split():
 code=f'''#include <{hdr}>
#if !defined __cpp_lib_allocator_traits_is_always_equal || __cpp_lib_allocator_traits_is_always_equal != 201411L
#error allocator_traits
#endif
#ifdef __glibcxx_want_algorithm_default_value_type
#error residual
#endif
'''
 case('macro',hdr,'v3 pre9 macros9 v4',[11,14,17,20,23,26],code,[],False)
for hdr in ('map','multimap','unordered_map','unordered_multimap'):
 case('deduction',hdr,'pre4 map4 v4',[17,20,23],ct/hdr/'cons/deduction.cc',[],False)
for rel in ('modifiers/assign/assign_range.cc','bool/modifiers/assign/assign_range.cc','bool/cons/from_range.cc'):
 case('vector',rel,'v3 v4',[23],ct/'vector'/rel)
case('vector','debug-append','pre18 vec18 v4',[23],ct/'vector/modifiers/debug-append.cc')
case('vector','ASan capacity','v3 vec18 v4',[23],ct/'vector/modifiers/asan-append.cc',['-D_GLIBCXX_SANITIZE_VECTOR','-fsanitize=address','-no-pie'])
for dbg in (False,True):
 flags=['-D_GLIBCXX_DEBUG']*dbg
 for scenario,src,baseline in [('groups','unordered_multimap/modifiers/initializer-list-key-groups.cc','S0'),('throw','unordered_set/modifiers/assign-throw.cc','pre7')]:
  case('hash',scenario,baseline+' v4',[11,14,17,20,23,26],ct/src,flags)
 case('fill','120931','S0 v4',[98],suite/'20_util/specialized_algorithms/uninitialized_fill/120931.cc',flags,False)
def execute(it):
 i,(kind,name,tag,m,code,opts,run)=it
 root=work/str(i);root.mkdir(exist_ok=True)
 (root/'a.cc').write_text(code)
 extra=['--ro-bind',str(heads[tag]),'/'+PREFIX,'--ro-bind',str(suite/'util'),'/test/util']
 args=['-std=gnu++'+str(m),'-I/test/util',*opts,'a.cc',*(['-o','a'] if run else ['-fsyntax-only'])]
 admit()
 c=compiler('R',args,root,extra=extra)
 e=None
 if not c['rc'] and run:
  e=command('R',['./a'],root,extra=['--setenv','ASAN_OPTIONS','detect_container_overflow=1:halt_on_error=1'],timeout=15)
 logfile=f'{i:04}.log'
 (L/logfile).write_text(json.dumps([tag,args,code,c,e],indent=2)+'\n')
 errs=len(re.findall(r'warning:.*\[-Wc\+\+17-extensions\]',c['stderr']))
 return [kind,name,tag,m,' '.join(opts),c['rc'],e['rc'] if e else '-',errs,'FAIL' if c['rc'] or e and e['rc'] else 'PASS',logfile]
with ThreadPoolExecutor(4) as pool,(OUT/'l-focus.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow('group test tree mode flags compile_rc run_rc cxx17_warnings result log'.split())
 for row in pool.map(execute,enumerate(jobs,1)):w.writerow(row);f.flush()
