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
(OUT/f'g3-h-{tag}-symbols.json').write_text(json.dumps(dict(sha256=digest(H/'libstdc++.so'),symbols=sorted(syms),versions=versions,nodes=sorted(nodes),inheritance=re.findall(r'Parent \d+: (\S+)',s)),indent=1)+'\n')
cxx=[gcc/'xg++','-B'+str(gcc)+'/', '-B'+str(obj/T/'libgcc')+'/', '-nostdinc++','-isystem',lib/'include'/T,'-isystem',lib/'include','-isystem',src/'include','-isystem',src/'libsupc++','-L'+str(lib/'src/.libs'),'-Wl,-rpath,'+str(lib/'src/.libs')]
util=src/'testsuite/util'
def execute(path,name):
 return invoke(['bwrap','--unshare-net','--die-with-parent','--ro-bind','/','/','--dev','/dev','--proc','/proc','--bind',work,work,'--chdir',work,'--tmpfs','/tmp',path],name,30)
abi={}
abi['make_check_abi']=int((OUT/f'g3-h-{tag}.check-abi.rc').read_text())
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
(OUT/f'g3-h-{tag}-abi.json').write_text(json.dumps(abi,indent=2)+'\n')
assert abi.get('uses_built_lib') and abi.get('execute')==0
