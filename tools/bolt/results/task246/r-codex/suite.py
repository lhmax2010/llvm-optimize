from pathlib import Path as P
import sys
import subprocess as s, re, concurrent.futures as cf
r=P(__file__).parent
tree='cand' if '--candidate' in sys.argv else 's1'
paths=s.check_output(['git','-C','data/gcc','diff','--name-only','S0','fix/s1','--','libstdc++-v3/testsuite'],text=True).splitlines()
def run(x):
 n,p=x
 path=p.split('/testsuite/')[1]
 src=P('data/e/fix-s1',p).read_text()
 directive=re.search(r'dg-do (run|compile).*',src)[0]
 mode=re.search(r'c\+\+(\d+)',directive)
 std=mode[1] if mode else '23'
 action='run' if 'run' in directive or 'vector/' in path and 'insert_range' in path else 'compile'
 cmd=['bash',str(r/'box')]
 args=['g++','-std=c++'+std,'-fmax-errors=3','-nostdinc++','-isystem',tree,'-isystem',tree+'/x86_64-tizen-linux-gnu','-isystem',tree+'/backward','-I/suite/util','/suite/'+path]
 if tree=='cand' and 'vector/' in path and 'insert_range.cc' in path:
  args[-1]='vector-'+('bool' if '/bool/' in path else 'int')+'.cc'
 if 'diagnostic-scope' in path:args+=['-Wpedantic']
 exe='./suite-'+str(n)
 cp=s.run(cmd+args+(['-o',exe] if action=='run' else ['-fsyntax-only']),text=True,capture_output=True)
 out=cp.stderr
 if not cp.returncode and action=='run':
  cp=s.run(cmd+[exe],capture_output=True,text=True,timeout=90)
  out+=cp.stdout+cp.stderr
 return f'{path}\t{std}\t{action}\t{cp.returncode}\n'+out[:1500]+'\n'+'\n'.join(l[:350] for l in out.splitlines() if 'error:' in l)+'\n' if cp.returncode else f'{path}\t{std}\t{action}\t0\n'+out
with cf.ThreadPoolExecutor(2) as ex:
 for result in ex.map(run,enumerate(p for p in paths if p.endswith('.cc') and '_neg.' not in p)):print(result,end='',flush=True)
