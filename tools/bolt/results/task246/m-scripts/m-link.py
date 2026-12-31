import m_log as g2_log,os
from acquire import DATA,OUT
from probe import compiler,command,PREFIX,admit
import sys
g=DATA/'m';r=g/'link';r.mkdir(exist_ok=True)
for tag in sys.argv[1:]:
 (r/'tu.cc').write_text('''#include <algorithm>
void FN(int* a) {std::ranges::stable_sort(a,a+80);}
''')
 (r/'driver.cc').write_text('''#include <new>
void old(int*); void newer(int*);
#ifdef NO_BUFFER
void* operator new(std::size_t,const std::nothrow_t&) noexcept {return nullptr;}
#endif
int main(){int v[80]{};v[0]=3;old(v);if(v[79]!=3)return 1;v[0]=4;newer(v);return v[79]!=4;}
''')
 with (OUT/('m-mixed-'+tag+'.tsv')).open('w') as f:
  print('mode\tfirst\tbuffer\tlink\trun',file=f)
  for m in ['20','23']:
   opts=['-std=c++'+m,'-O0','-fsanitize=address,undefined','-no-pie']
   for name,h in [('old',DATA/'R/root'/PREFIX),('newer',g/'headers'/tag)]:
    admit()
    x=compiler('R',[*opts,'-DFN='+name,'-c','tu.cc','-o',name+'.o'],r,extra=['--ro-bind',str(h),'/'+PREFIX])
    assert not x['rc'],x
   for order in [['old.o','newer.o'],['newer.o','old.o']]:
    for cfg in ['NORMAL','NO_BUFFER']:
     x=compiler('R',[*opts,'-D'+cfg,'driver.cc',*order,'-o','mix'],r)
     y=command('R',['./mix'],r,timeout=10) if not x['rc'] else {'rc':-1}
     print(m,order[0],cfg,'PASS' if not x['rc'] else 'FAIL','PASS' if not y['rc'] else 'FAIL',sep='\t',file=f,flush=True)
