from acquire import OUT,DATA,digest
from probe import admit
import os,sys,shutil,subprocess as sp,re,csv,json,shlex
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import testsuite
tag=sys.argv[1]; root=Path(os.environ['B']); H=root/tag;T=os.environ['T'];obj=H/'obj';src=H/'src/libstdc++-v3';lib=obj/T/'libstdc++-v3';gcc=obj/'gcc'
log=Path(os.environ['L'])/('h-'+tag); log.mkdir(exist_ok=True)
work=H/'work';work.mkdir(exist_ok=True)
def invoke(cmd,name,timeout=120,cwd=work):
 admit()
 with (log/(name+'.log')).open('wb') as f:
  f.write((shlex.join(map(str,cmd))+'\n').encode())
  try:return sp.run(cmd,cwd=cwd,timeout=timeout,stdout=f,stderr=f,env={**os.environ,'LD_LIBRARY_PATH':f'{lib}/src/.libs:{obj}/{T}/libgcc:'+os.environ['LD_LIBRARY_PATH']}).returncode
  except sp.TimeoutExpired:return 124
def read(arg):
 r=sp.check_output(['readelf','-W',arg,H/'libstdc++.so'],text=True)
 (log/(arg[2:]+'.log')).write_text(r)
 return r
syms=[]
for l in read('--dyn-syms').splitlines():
 a=l.split()
 if len(a)>=8 and a[0].endswith(':') and a[6]!='UND' and a[4] in ['GLOBAL','WEAK','UNIQUE'] and a[5] in ['PROTECTED','DEFAULT']:
  syms.append([a[7],a[3],a[4],a[5]])
s=read('--version-info').split('Version definition section')[-1].split('Version needs section')[0]
nodes=re.findall(r'Name: (\S+)',s)
versions=sorted({r[0].split('@')[-1] for r in syms if '@' in r[0]})
(OUT/f'h-{tag}-symbols.json').write_text(json.dumps(dict(sha256=digest(H/'libstdc++.so'),symbols=sorted(syms),versions=versions,nodes=sorted(nodes),inheritance=re.findall(r'Parent \d+: (\S+)',s)),indent=1)+'\n')
cxx=[gcc/'xg++','-B'+str(gcc)+'/', '-B'+str(obj/T/'libgcc')+'/', '-nostdinc++','-isystem',lib/'include'/T,'-isystem',lib/'include','-isystem',src/'include','-isystem',src/'libsupc++','-L'+str(lib/'src/.libs'),'-Wl,-rpath,'+str(lib/'src/.libs')]
util=src/'testsuite/util'
def execute(path,name):
 return invoke(['bwrap','--unshare-net','--die-with-parent','--ro-bind','/','/','--dev','/dev','--proc','/proc','--bind',work,work,'--chdir',work,'--tmpfs','/tmp',path],name,30)
abi={}
abi['make_check_abi']=int((OUT/f'h-{tag}.check-abi.rc').read_text())
abi['runtest']='MISSING' if not shutil.which('runtest') else 'available'
abi['extract']=invoke([lib/'scripts/extract_symvers',H/'libstdc++.so','current.txt'],'extract')
abi['compile']=invoke(cxx+['-std=gnu++17','-I'+str(util),util/'testsuite_abi.cc',util/'testsuite_abi_check.cc','-o','abi_check'],'compile-abi')
if not abi['compile'] and not abi['extract']:
 abi['compare']=invoke(['./abi_check','--check-verbose','current.txt',src/'config/abi/post/x86_64-linux-gnu/baseline_symbols.txt'],'check')
(work/'probe.cc').write_text('#include <iostream>\nint main(){std::cout << 1;}\n')
abi['probe']=invoke(cxx+['probe.cc','-o','probe'],'probe')
if not abi['probe']:
 abi['ldd']=invoke(['ldd','./probe'],'ldd')
 abi['uses_built_lib']=str(lib/'src/.libs/libstdc++.so.6') in (log/'ldd.log').read_text()
 abi['execute']=execute('./probe','probe-run')
(OUT/f'h-{tag}-abi.json').write_text(json.dumps(abi,indent=2)+'\n')
assert abi.get('uses_built_lib') and abi.get('execute')==0
if shutil.which('runtest'):sys.exit()
suite=DATA/'g2/suite-L1F'
names=[r['path'] for r in csv.DictReader((OUT/'g2-testsuite-L1F.tsv').open(),delimiter='\t')]
extra_suite=DATA/'g2/suite-L2F-final'
names += [r['path'] for r in csv.DictReader((OUT/'g2-testsuite-L2F.tsv').open(),delimiter='\t') if r['path'].startswith(('24_iterators/','25_algorithms/','std/ranges/')) and r['path'] not in names]
opts=['-I'+str(suite/'util'),'-I'+str(suite/'util/ext'),'-I'+str(suite)]
helpers=[]
for n in ['testsuite_hooks','testsuite_allocator']:
 if not invoke(cxx+opts+['-std=gnu++23','-c',suite/('util/'+n+'.cc'),'-o',n+'.o'],n):helpers.append(n+'.o')
def check(job):
 i,n=job; p=suite/n
 if not p.is_file():p=extra_suite/n
 if not p.is_file():return n,'MISSING','source'
 s=p.read_text(errors='replace')
 if 'dg-require-effective-target ia32' in s or 'dg-require-cpp-feature-test __cpp_lib_stacktrace' in s:return n,'MISSING','effective target'
 flags=testsuite.options(s)
 if 'dg-require-debug-mode' in s:flags.append('-D_GLIBCXX_DEBUG')
 if re.search(r'dg-do run[^\n]*target c\+\+26',s):flags=[v.replace('gnu++23','gnu++2c') for v in flags]
 extra=[p.parent/x for more in re.findall(r'dg-additional-sources\s+"([^"]*)"',s) for x in shlex.split(more)]
 output='case-'+str(i)
 cmd=cxx+opts+flags+[p,*extra,'-o',output]
 rc=invoke(cmd,output)
 if rc and 'undefined reference' in (log/(output+'.log')).read_text(errors='ignore') and '-D_GLIBCXX_DEBUG' not in flags:rc=invoke(cmd+helpers,output+'-helpers')
 if rc:return n,'FAIL','compile '+str(rc)
 rc=execute('./'+output,output+'-run');(work/output).unlink(missing_ok=True)
 good=rc in [-6,134] if re.search(r'dg-shouldfail|dg-do[^\n]*\bxfail\s+\*-\*-\*',s) else rc==0
 return n,'PASS' if good else 'FAIL','run '+str(rc)
with ThreadPoolExecutor(4) as pool,(OUT/f'h-{tag}-tests.tsv').open('w') as f:
 print('path\tresult\tphase',file=f)
 for r in pool.map(check,enumerate(names)):print(*r,sep='\t',file=f,flush=True)
