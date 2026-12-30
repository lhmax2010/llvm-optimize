from pathlib import Path
import csv,os,subprocess as sp,re,sys
O=Path(os.environ['O']);D=Path(os.environ['D']);U=Path('data/g/tree').resolve()
P=O/'g4-patches';src=Path('scripts/l-src').resolve()
os.environ['GIT_INDEX_FILE']=str(D/'index')
os.chdir('data/gcc')
def git(*a,**kw):return sp.check_output(['git',*a],**kw)
def up(*a):return git('-C',U,*a).decode()
def seq(r):return git('rev-list','--reverse',r).decode().splitlines()
v3={'l1':seq('S0..refs/g3/l1'),'l1-opt':seq('refs/g3/l1..refs/g3/l1-opt'),'l2':seq('refs/g3/l1..refs/g3/l2')}
for k,n in [('l1',23),('l1-opt',6),('l2',77)]:
 assert len(v3[k])==n
 for c,p in zip(v3[k],sorted((O/'g3-patches'/k).glob('*.patch')),strict=True):
  assert p.read_bytes().splitlines()[0].split()[1].decode()==c
inc='libstdc++-v3/include/';ts='libstdc++-v3/testsuite/';ct=ts+'23_containers/'
def put(path,s):
 blob=git('hash-object','-w','--stdin',input=s.encode()).strip().decode()
 git('update-index','--add','--cacheinfo','100644,'+blob+','+path)
def get(p):return git('show',':'+p).decode()
def edit(p,x,y):
 s=get(p);assert s.count(x)==1,(p,x,s.count(x));put(p,s.replace(x,y))
def add(p):put(p,(src/Path(p).name).read_text())
def note(s):
 global msg
 msg=msg.replace('\nVerification:', '\n'+s+'\n\nVerification:',1)
def apply(c,extra=[]):
 git('apply','--cached','--whitespace=nowarn',*extra,'-',input=git('diff',c+'^',c))
def replace(s,t):
 global msg
 assert s in msg,s
 msg=msg.replace(s,t)
def tail(c,s):
 return git('show','-s','--format='+s,c).decode().strip()
def current(c):
 return git('diff','--name-only',c+'^',c).decode().splitlines()
maps=[ct+x+'/cons/deduction.cc' for x in ['map','multimap','unordered_map','unordered_multimap']]
ctor=[inc+'bits/unordered_map.h',inc+'debug/unordered_map']
pr='05d3aebe24be1177851574ab224f16492c5050fd'
rows=[]
changes=[]
def emit(name,base,items):
 global msg
 git('read-tree',base)
 parent=git('rev-parse',base).decode().strip()
 for j,(old,i) in enumerate(items,1):
  print(name,j,old,i,flush=True)
  if old=='upstream':
   c=pr
   an,ae,ad,title=up('show','-s','--format=%an%n%ae%n%aI%n%s',c).splitlines()
   msg=f"""{title}

Problem: Passing an owning temporary range to a string range member
can fail for either string ABI.

Root cause: A contiguous range need not permit ranges::data on an
rvalue. Its data pointer also need not convert to const CharT*.

Reproducer: rvalue-range.cc constructs a string with ranges::to and
passes temporaries to all four range modifiers.

Fix: Require the forwarded data expression and pointer conversion.
Otherwise iterate over the named range and explicitly convert each
element before assigning it.

Upstream: {c} (PR119748).
Partial backport to GCC 14.2. Take only basic_string::_S_copy_range
and the copy loop in the COW from_range constructor. The iterator
optimizations from 648d5c26e25 are absent here. Leave _S_copy_chars
and _M_construct unchanged and test the affected range interfaces.

Verification: Run in C++23 for both string ABIs with and without
debug containers.

Upstream titles
{c} {title}"""
   for file in ['basic_string.h','cow_string.h']:
    p=inc+'bits/'+file
    patch=up('diff',c+'^',c,'--',p)
    h=patch.rindex('\n@@ ')
    git('apply','--cached','-',input=(patch[:patch.index('\n@@ ')]+patch[h:]).encode())
   add(ts+'21_strings/basic_string/cons/char/rvalue-range.cc')
  else:
   c=v3[old][i-1]
   an,ae,ad=tail(c,'%an%n%ae%n%aI').splitlines()
   msg=tail(c,'%B')
   skip=[]
   if old=='l1' and i==22:skip=ctor+maps[2:]
   if old=='l2' and i==9:skip=maps
   if old=='l1' and i in [8,9]:skip=[inc+'*']
   apply(c,['--exclude='+p for p in skip])
  if old=='l1':
   if i==1:
    p=next(x for x in current(c) if x.endswith('.cc'))
    edit(p,'int main()\n{',(src/'unique.inc').read_text()+'\nint main()\n{\n  test_unique();')
    replace('for both containers.', 'for all four unordered containers, including duplicate suppression for unique keys.')
   if i==2:
    p=next(x for x in current(c) if x.endswith('120931.cc'))
    edit(p,'// { dg-do compile { target c++98_only } }','// { dg-do compile }\n// { dg-options "-std=gnu++98" }')
   if i==4:
    a=v3['l1'][21]
    apply(a,['--include='+p for p in ctor])
    for p in maps:
     put(p,up('show','refs/g2/gcc16:'+p))
     changes.append([name,j,p,'gcc16',up('rev-parse','refs/g2/gcc16:'+p).strip()])
    note('Include the four non-flat deduction tests from the GCC 16 branch.\nTheir unordered cases require the map overloads from LWG 2713,\nso take the unordered map constructors and debug wrappers here.\nThe corresponding set changes follow separately.')
    msg+='\n'+tail(a,'%B').split('Upstream titles\n')[-1]
   if i==6:
    replace('Compile and run the regression on both sides of this change.', 'The test fails only before patch 0003. It already passes\nwhen this test-only patch is applied.')
   if i==7:
    p=ct+'unordered_set/modifiers/assign-throw.cc'
    put(p,get(p).split('int main()')[0].replace('#include <unordered_set>','#include <unordered_set>\n#include <unordered_map>')+(src/'throw.inc').read_text())
    replace('single-element assignment.','single-element assignment in each of the four unordered containers.')
   if i==8:
    p=inc+'bits/hashtable.h'
    edit(p,'\n#pragma GCC diagnostic pop\n\n      // Insert','\n\n      // Insert')
    edit(p,'      _Hashtable&\n      operator=(initializer_list', '#pragma GCC diagnostic push\n#pragma GCC diagnostic ignored "-Wc++17-extensions" // if constexpr\n      _Hashtable&\n      operator=(initializer_list')
    edit(p,'\n\n      ~_Hashtable() noexcept;', '\n#pragma GCC diagnostic pop\n\n      ~_Hashtable() noexcept;')
    replace('The insertion refactor left an unmatched pop immediately before\nerase.', 'A premature pop after emplace_hint ends the insertion\nscope early. The intended pop before erase then consumes the caller\'s\nstate. Initializer-list assignment also uses if constexpr without\nits own diagnostic guard.')
    replace('Remove the unmatched pop.', 'Remove the pop after emplace_hint, retain the pop before erase,\nand bracket initializer-list assignment separately.')
    replace('Local correction for this branch.', 'Local correction following the scope boundaries of 0935d0d6e6c.')
    note('Check both unordered headers with -Wsystem-headers in C++11 and C++14.')
   if i==9:
    headers='deque forward_list list map set unordered_map unordered_set vector string'.split()
    for h in headers:
     p=inc+'std/'+h
     s=get(p).replace('#define __glibcxx_want_algorithm_default_value_type\n','')
     if h in ['string','vector']:
      pos=s.index('#define __glibcxx_want_')
      s=s[:pos]+'#define __glibcxx_want_allocator_traits_is_always_equal\n'+s[pos:]
     assert '#define __glibcxx_want_allocator_traits_is_always_equal' in s
     put(p,s)
    p=ct+'headers/range-macros.cc'
    put(p,'// { dg-do run { target c++11 } }\n\n'+''.join(f'''#include <{h}>
#if !defined __cpp_lib_allocator_traits_is_always_equal || __cpp_lib_allocator_traits_is_always_equal != 201411L
# error "missing allocator traits feature in <{h}>"
#endif
#ifdef __glibcxx_want_algorithm_default_value_type
# error "unconsumed feature request in <{h}>"
#endif
#undef __cpp_lib_allocator_traits_is_always_equal

''' for h in headers)+'int main() { }\n')
    msg=msg.splitlines()[0]+"""

Problem: The allocator traits feature macro is missing from vector and
string. Some sequence containers leave a feature request defined.

Root cause: The range update requested an unsupported algorithm macro
and did not request the allocator traits macro in every required header.

Reproducer: range-macros.cc checks the allocator traits value and the
absence of the unconsumed request after including each header.

Fix: Preserve existing allocator traits requests, add them to vector
and string, and remove only the unconsumed algorithm request.

Upstream: Local correction for this branch.

Verification: Check each header independently in C++11 and later."""
   if i==11:note('Only the ordinary vector constructor test is taken from\ne320846fec00aaa3ca1f93790bc41dbc08503814 in this patch.')
   if i==16:
    for rel in ('modifiers/assign/assign_range.cc','bool/modifiers/assign/assign_range.cc','bool/cons/from_range.cc'):
     p=ct+'vector/'+rel;s=up('show','refs/g2/gcc15:'+p)
     s=s.replace('dg-do compile','dg-do run')
     assert 'dg-do run' in s and 'main(' in s
     put(p,s)
     changes.append([name,j,p,'gcc15',up('rev-parse','refs/g2/gcc15:'+p).strip()])
    note('Take only part of e320846fec00aaa3ca1f93790bc41dbc08503814 here.\nInclude the two insert_range tests, both assign_range tests and the\npacked-vector from_range test. Use the GCC 15 branch versions of the\nlatter three as run tests. Constructor and append coverage is split\nacross the corresponding fixes.')
   if i==18:
    p=inc+'bits/stl_vector.h'
    edit(p,'\t      // Now give ownership of old storage to __guard:\n\t      __guard._M_storage = __old_start;', '\t      _GLIBCXX_ASAN_ANNOTATE_REINIT;\n\t      // Now give ownership of old storage to __guard:\n\t      __guard._M_storage = __old_start;')
    for f in ('debug-append.cc','asan-append.cc'):add(ct+'vector/modifiers/'+f)
    replace('\n2848b8dabcaca05563b92528206345f8f845daff\nCombined', '\nCombined')
    note('Local adaptation: bracket the storage change with the ASan reinit\nguard so unused capacity in the new allocation is poisoned. Check\nthat boundary and test copy order separately without a sanitizer.')
   if i==22:
    note('The unordered map overloads and deduction tests from this change\nare already included in patch 0004. Complete the set overloads here\nand update the remaining allocator tests.')
  if old=='l1-opt' and i==1:
   add(ct+'deque/modifiers/insert/empty-twice.cc')
   note('Also check two middle insertions into a deque of vectors in C++11,\nC++17 and C++23.')
  if old=='l2' and i==9:
   msg=re.sub('Reproducer: .*','Reproducer: The flat map and flat multimap tests exercise deduction.',msg,count=1)
   replace('Fix: Strip reference and cv-qual in range deduction guides for maps.', 'Fix: Exercise the deduction changes for both flat adaptors. The four\nnon-flat deduction tests are already in L1 patch 0004.')
  tree=git('write-tree').strip().decode()
  env=dict(os.environ,GIT_AUTHOR_NAME=an,GIT_AUTHOR_EMAIL=ae,GIT_AUTHOR_DATE=ad)
  parent=git('commit-tree',tree,'-p',parent,input=(msg+'\n').encode(),env=env).decode().strip()
  rows.append([name,f'{j:04}',parent,old,i,c,an,msg.splitlines()[0]])
 ref='refs/g4/'+name
 git('update-ref',ref,parent)
 git('format-patch','--no-stat','--no-signature','--subject-prefix=PATCH v4','--no-renames','-o',str(P/name),base+'..'+ref)
emit('l1','S0',[('l1',n) for n in range(1,24)]+[('upstream',0),('l1-opt',1)])
emit('l1-opt','refs/g4/l1',[('l1-opt',n) for n in range(2,7)])
emit('l2','refs/g4/l1',[('l2',n) for n in range(1,78)])
for file,fields,data in [('series','layer number commit source old_no original author subject',rows),('upstream-tests','layer number path branch upstream_blob',changes)]:
 with (O/f'l-{file}.tsv').open('w') as f:
  w=csv.writer(f,delimiter='\t',lineterminator='\n');w.writerow(fields.split());w.writerows(data)
