import m_log as g2_log
from acquire import DATA, OUT
from e_overlay import overlay
from probe import PREFIX,compiler,command,admit
import sys,os,shutil,re
from concurrent.futures import ThreadPoolExecutor
g=DATA/'g'
def run(job):
 tag,case,std,source,suite=job
 root=DATA/'m/run'/f'{tag}-{case}-{std}'
 root.mkdir(exist_ok=True)
 h={'S0F':DATA/'e/release-headers/S0F','S1F':DATA/'e/release-headers/S1F','S0':DATA/'d/headers','R':DATA/'R/root'/PREFIX}.get(tag,DATA/'m/headers'/tag if tag in ['L1F5','L2F5','L1F5opt','L2F5opt'] else g/'headers'/tag)
 shutil.copyfile(source,root/'a.cc')
 (root/'util').mkdir(exist_ok=True)
 extra=['--ro-bind',str(h),'/'+PREFIX,'--ro-bind',str(suite/'util'),'/test/util']
 args=['-std=gnu++'+str(std),'-fsanitize=address,undefined','-no-pie','-I/test/util','-fmax-errors=3','a.cc','-o','a']
 if case=='G10':args[:1]=['-std=c++'+str(std),'-Wsystem-headers','-Wall','-Wextra','-Wpedantic']
 if tag.startswith('up'):args+=['-D_GLIBCXX26_DEPRECATED_SUGGEST(x)=','-D_GLIBCXX26_DEPRECATED=','-D_GLIBCXX26_CONSTEXPR=','-D_GLIBCXX_STRUCTURAL=','-D_GLIBCXX_NO_SPECIALIZATIONS=']
 if case=='G9':args+=['-Werror=deprecated-declarations']
 admit()
 r=compiler('R',args,root,extra=extra)
 msg=r['stderr']; error='compile' if r['rc'] else ''
 if not error:
  r=command('R',['./a'],root,extra=['--setenv','UBSAN_OPTIONS','halt_on_error=1','--setenv','ASAN_OPTIONS','detect_leaks=1:halt_on_error=1'],timeout=6)
  msg+=r['stderr']
  if r['rc']:error='run '+str(r['rc'])
 pass
 if case=='G10' and not error:
  if not re.search('a.cc:2:.*warning:',msg):error='suppressed'
  elif 'ranges_base.h:' in msg and re.search('ranges_base.h:.*warning:',msg):error='header warning'
 return '\t'.join([tag,case,str(std),'FAIL' if error else 'PASS',error or 'ok'])
def jobs(tag):
 if tag.startswith('old') and not (DATA/'m/headers'/tag if tag in ['L1F5','L2F5','L1F5opt','L2F5opt'] else g/'headers'/tag).exists():overlay({'olda':'1a0d7778803','oldb':'7c231e4c19b'}[tag],g/'headers'/tag)
 suite=(DATA/'m'/tag if tag in ['L1F5','L2F5','L1F5opt','L2F5opt'] else DATA/'e'/('fix-s1' if tag=='S1F' else 'fix-s0'))/'libstdc++-v3/testsuite'
 cases={p.stem:p for p in (OUT/'g-cases').glob('*.cc')}
 cases["G11"]=DATA/"m/L1F5/libstdc++-v3/testsuite/23_containers/headers/range-macros.cc"
 for k,v in [('G7a','vector/cons/from_range.cc'),('G7b','priority_queue/members/push_range.cc'),('G12a','vector/modifiers/insert/insert_range.cc'),('G12b','vector/bool/modifiers/insert/insert_range.cc')]:cases[k]=suite/'23_containers'/v
 for c,p in sorted(cases.items()):
  if c.startswith('B') and tag not in ['L2F5','L2F5opt','S1F']:continue
  if tag.startswith('old') and c!='H7'+tag[-1]: continue
  if tag.startswith('up') and c not in ['G8','G8multi']:continue
  if tag=='S0' and c not in ['G8multi','G10','G9','G8']:continue
  if tag=='R' and c not in ['G6b','G2old','G8multi','G8','G9','G10','G11','H1','H2','H5','H8']:continue
  if tag in ['S0F','L1F5','L1F5opt'] and c[0]=='H' and c not in ['H1','H2','H5','H8']:continue
  for std in {'G2old':[98,23],'G9':[17],'G10':[20,23,26],'G11':[11,23],'G8':[11,17],'G8multi':[17],'H1':[20,23],'H2':[20,23],'H5':[17,20],'H8':[17],'H7b':[17]}.get(c,[23]):
   yield tag,c,std,p,suite
if __name__=='__main__':
 with ThreadPoolExecutor(4) as pool, (OUT/f'm-{sys.argv[1]}.tsv').open('w') as f:
  print('tree\tcase\tmode\tresult\tphase',file=f)
  for line in pool.map(run,[j for t in sys.argv[2:] for j in jobs(t)]):
   print(line,file=f,flush=True)
