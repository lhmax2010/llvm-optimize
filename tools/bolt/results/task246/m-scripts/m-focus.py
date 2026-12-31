import os,csv,sys,json,re,shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from acquire import DATA,OUT,git
from e_overlay import overlay
from probe import compiler,command,admit,PREFIX
D=DATA/'m';L=OUT/'m-logs'/'focus';L.mkdir(exist_ok=True)
work=D/'focus';work.mkdir(exist_ok=True)
suite=D/'L1F5/libstdc++-v3/testsuite'
ct=suite/'23_containers'
heads={'R':DATA/'R/root'/PREFIX,'S0':DATA/'d/headers','v3':DATA/'g3/headers/L1F3','v5':D/'headers/L1F5','v4':DATA/'l/headers/L1F4'}
tags={2:'pre3',3:'pre4',4:'map4',6:'pre7',7:'pre8',8:'pre9',9:'macros9',15:'pre16',16:'post16',17:'pre18',18:'vec18',23:'preString',24:'withString',25:'pre26',26:'pre27'}
for n,t in tags.items():
 h=D/'headers'/t
 if not h.exists():
  manifest=overlay('refs/verify/g5-first~'+str(27-n),h)
  (OUT/f'm-overlay-{t}.json').write_text(json.dumps(manifest,indent=2)+'\n')
 file=OUT/f'm-overlay-{t}.json'
 manifest=json.loads(file.read_text())
 rev=git('rev-parse','refs/verify/g5-first~'+str(27-n)).strip()
 assert not git('diff','--name-only',manifest['revision'],rev,'--','libstdc++-v3/include')
 manifest['revision']=rev
 file.write_text(json.dumps(manifest,indent=2)+'\n')
 heads[t]=h
jobs=[]
def case(group,name,trees,modes,code,flags=(),run=True):
 if isinstance(code,Path):code=code.read_text()
 for t in trees.split():
  for m in modes:jobs.append((group,name,t,m,code,flags,run))
cl=Path('review3/claude/tests')
cx=Path('review3/codex/tests')
sc=suite/'21_strings/basic_string/cons/char'
for abi in (0,1):
 for dbg in (False,True):
  fl=[f'-D_GLIBCXX_USE_CXX11_ABI={abi}']+['-D_GLIBCXX_DEBUG']*dbg
  for p in [cx/'string-stride.cc',cl/'string_derived_range.cc',cl/'string_derived_to.cc',sc/'derived-range.cc',cl/'string_ranges.cc']:
   case('string',p.name,'v4 v5',[23],p,fl)
  case('string','rvalue-range.cc','preString v4 v5',[23],sc/'rvalue-range.cc',fl)
  for typ in ('char','wchar_t'):
   case('volatile','119748-'+typ,'v4 v5',['default',98,11,14,17,20,23,26],sc.parent/typ/'119748.cc',fl,False)
z=ct/'deque/modifiers/insert/zero-fill.cc'
for dbg in (False,True):
 fl=['-D_GLIBCXX_DEBUG']*dbg
 case('deque','zero-fill.cc','pre26 v5',[98,11,17,23],z,fl)
 content=z.read_text().split('// In C++98')[0].replace('VERIFY( d == original );','if (d != original) bad |= 1 << (pos-1);').replace('const V x','int bad = 0; const V x')+'}\nreturn bad;\n}\n'
 case('deque','contents','pre26 v5',[98,11,17,23],content,fl)
 case('deque','deque_zero_insert.cc','pre26 v5',[11,17,23],cl/'deque_zero_insert.cc',fl)
 case('deque','empty-twice.cc','withString pre26 v5',[11,17,23],ct/'deque/modifiers/insert/empty-twice.cc',fl)
 for p in (ct/'vector/modifiers/range-invalidation.cc',cl/'debug_invalidate.cc'):
  case('debug',p.name,'pre27 v5',[23],p,fl)
for classic in (False,True):
 case('debug','classic' if classic else 'debug-invalidation.cc','pre27 v5',[23],cx/'debug-invalidation.cc',['-D_GLIBCXX_DEBUG']+['-DCLASSIC_INSERT']*classic)
for p in (ct/'unordered_set/diagnostic-scope-2.cc',cl/'ext_warn.cc'):
 case('diagnostic',p.name,'v3 pre8 pre9 v5',[11,14],p,['-Wsystem-headers','-Werror=c++17-extensions'],False)
for h in 'scoped_allocator vector string deque forward_list list map set unordered_map unordered_set memory'.split():
 case('macro',h,'pre9 macros9 v4 v5',[11,14,17,20,23,26],cx/'macro.cc',['-DHEADER=<'+h+'>'],False)
case('macro','scoped_macro.cc','v4 v5',[11,14,17,20,23,26],cl/'scoped_macro.cc',[],False)
case('macro','range-macros.cc','pre9 macros9 v4 v5',[11,14,17,20,23,26],ct/'headers/range-macros.cc')
for h in 'map multimap unordered_map unordered_multimap set multiset unordered_set unordered_multiset'.split():
 case('assoc',h,'pre4 map4 v5',[23],ct/h/'cons/from_range.cc')
 if 'map' in h:
  case('assoc','gcc16_'+h,'v4 v5',[23],cl/('gcc16_'+h+'_from_range.cc'))
  case('deduction',h,'pre4 map4 v5',[17,20,23],ct/h/'cons/deduction.cc',[],False)
for rel in ('modifiers/assign/assign_range.cc','bool/modifiers/assign/assign_range.cc','bool/cons/from_range.cc','modifiers/insert/insert_range.cc','bool/modifiers/insert/insert_range.cc'):
 case('vector',rel,'pre16 post16 v5',[23],ct/'vector'/rel)
case('vector','debug-append','pre18 vec18 v5',[23],ct/'vector/modifiers/debug-append.cc')
h=heads['noReinit']=D/'headers/noReinit'
shutil.copytree(heads['v5'],h,symlinks=True,dirs_exist_ok=True)
p=h/'bits/stl_vector.h'
s,n=re.subn(r'(?m)^[ \t]+_GLIBCXX_ASAN_ANNOTATE_REINIT;\n(?=\s+// Now give ownership of old storage to __guard)', '', p.read_text())
assert n==1,n
p.write_text(s)
for san in (False,True):
 fl=['-D_GLIBCXX_SANITIZE_VECTOR']+['-fsanitize=address','-no-pie']*san
 case('asan','ASan' if san else 'plain','v3 noReinit vec18 v5',[23],ct/'vector/modifiers/asan-append.cc',fl)
 case('asan','asan_const.cc','v4 v5',[23],cl/'asan_const.cc',fl)
for dbg in (False,True):
 flags=['-D_GLIBCXX_DEBUG']*dbg
 for scenario,src,baseline in [('groups','unordered_multimap/modifiers/initializer-list-key-groups.cc','S0'),('throw','unordered_set/modifiers/assign-throw.cc','pre7')]:
  case('hash',scenario,baseline+' v5',[11,14,17,20,23,26],ct/src,flags)
 case('fill','120931','S0 v5',[98],suite/'20_util/specialized_algorithms/uninitialized_fill/120931.cc',flags,False)
for abi in (0,1):
 for dbg in (False,True):
  fl=[f'-D_GLIBCXX_USE_CXX11_ABI={abi}']+['-D_GLIBCXX_DEBUG']*dbg
  for p in (cl/'119748.cc',cl/'119748_w.cc'):
   case('original',p.name,'v4 v5',['default',11,14,17,20,23,26],p,fl,False)
def execute(it):
 i,(kind,name,tag,m,code,opts,run)=it
 root=work/str(i);root.mkdir(exist_ok=True)
 (root/'a.cc').write_text(code)
 extra=['--ro-bind',str(heads[tag]),'/'+PREFIX,'--ro-bind',str(suite/'util'),'/test/util']
 src='a.cc'
 if kind=='original':
  extra+=['--ro-bind',str((cl/'119748.cc').resolve()),'/test/119748.cc']
  src='a.cc'
 if kind=='volatile':
  extra+=['--ro-bind',str(sc.parent),'/test/cons']
  src='cons/'+name.split('-')[1]+'/119748.cc'
 args=[*(['-std=gnu++'+str(m)] if m!='default' else []),'-I/test/util',*opts,src,*(['-o','a'] if run else ['-fsyntax-only'])]
 admit()
 c=compiler('R',args,root,extra=extra,timeout=300)
 e=None
 if not c['rc'] and run:
  e=command('R',['./a'],root,extra=['--setenv','ASAN_OPTIONS','detect_container_overflow=1:halt_on_error=1'],timeout=90)
 logfile=f'{i:04}.log'
 (L/logfile).write_text(json.dumps([tag,args,code,c,e],indent=2)+'\n')
 errs=len(re.findall(r'warning:.*\[-Wc\+\+17-extensions\]',c['stderr']))
 return [kind,name,tag,m,' '.join(opts),c['rc'],e['rc'] if e else '-',errs,'FAIL' if c['rc'] or e and e['rc'] else 'PASS',logfile]
with ThreadPoolExecutor(int(os.getenv("M_JOBS","1"))) as pool,(OUT/'m-focus.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow('group test tree mode flags compile_rc run_rc cxx17_warnings result log'.split())
 for row in pool.map(execute,enumerate(jobs,1)):w.writerow(row);f.flush()
