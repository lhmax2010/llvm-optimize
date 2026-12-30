import g2_log
from acquire import DATA,OUT,git
from probe import admit,compiler,PREFIX
import json,sys,shutil,re,subprocess as sp
from concurrent.futures import ThreadPoolExecutor
from e_overlay import overlay
g=DATA/'l'
owner={'cow_string.h':'string (ABI=0)','basic_string.h':'string','forward_list.h':'forward_list','ranges_util.h':'ranges','stl_algobase.h':'algorithm','stl_heap.h':'algorithm','stl_bvector.h':'vector','vector.tcc':'vector','stl_vector.h':'vector','stl_uninitialized.h':'memory','stl_deque.h':'deque','deque.tcc':'deque','stl_algo.h':'algorithm','stl_tempbuf.h':'algorithm','ranges_algo.h':'algorithm','ranges_algobase.h':'algorithm','hashtable.h':'unordered_map','hashtable_policy.h':'unordered_map','unordered_map.h':'unordered_map','unordered_set.h':'unordered_set','alloc_traits.h':'memory','stl_iterator.h':'iterator','stl_function.h':'functional','stl_iterator_base_types.h':'iterator','uses_allocator.h':'memory','utility.h':'utility','version.h':'version','max_size_type.h':'ranges','uniform_int_dist.h':'random','ranges_base.h':'ranges'}
def unittest(p):
 if p in ('debug/map.h','debug/multimap.h'):return 'debug/map'
 if p in ('debug/set.h','debug/multiset.h'):return 'debug/set'
 if p.startswith('bits/'):return owner.get(p[5:],p)
 return p.removeprefix('std/').replace('precompiled/stdc++.h','bits/stdc++.h')
def check(args):
 hdr,std=args; root=g/'d1'/label/(hdr.replace('/','_')+str(std));root.mkdir(parents=True,exist_ok=True)
 src='#include <'+hdr+'>\n'
 if hdr=='string (ABI=0)':src='#define _GLIBCXX_USE_CXX11_ABI 0\n#include <string>\n'
 if hdr=='algorithm' and std>=11 and std!=98:src=(OUT/'g-cases/H7b.cc').read_text()
 (root/'one.cc').write_text(src)
 admit()
 r=compiler('R',['-std=gnu++'+str(std),'-fsyntax-only','-fmax-errors=2','one.cc'],root,extra=['--ro-bind',str(h),'/'+PREFIX])

 return (hdr,std,'FAIL' if r['rc'] else 'PASS')
label=sys.argv[1];h=g/'d1'/label/'headers'
base,tip={'l1':('S0','refs/verify/g4-l1'),'l1-opt':('refs/verify/g4-opt~5','refs/verify/g4-opt'),'l2':('refs/verify/g4-l1','refs/verify/g4-l2')}[label]

h.parent.mkdir(parents=True,exist_ok=True)
if h.exists():shutil.rmtree(h)
overlay(base,h)
with (OUT/f'l-intermediate-{label}.tsv').open('w') as f,ThreadPoolExecutor(int(sys.argv[2])) as pool:
 print('commit\tchanged_headers\tstandalone_header\tmode\tresult',file=f)
 for ref in git('rev-list','--reverse',base+'..'+tip).splitlines():
  paths=git('diff','--name-only',ref+'^',ref,'--','libstdc++-v3/include').splitlines()
  hdrs=set()
  for path in paths:
   p=path.split('/',2)[-1]
   if p in ['Makefile.am','Makefile.in','bits/version.def']:continue
   dest=h/p.removeprefix('std/')
   if p=='precompiled/stdc++.h':dest=next(h.glob('*/bits/stdc++.h'))
   dest.write_bytes(sp.check_output(['git','-C',DATA/'gcc','show',ref+':'+path]))
   hdrs.add(unittest(p))
  if not hdrs:hdrs={'algorithm'}
  for row in pool.map(check,[(x,m) for x in sorted(hdrs) for m in (98,11,17,20,23)]):
   print(ref,','.join(p.split('/',2)[2] for p in paths) or '-',*row,sep='\t',file=f,flush=True)
