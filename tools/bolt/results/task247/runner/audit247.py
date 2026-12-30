from shared import *
from gate_status import CorrectnessGate
import re
def ninja_proof(evidence):
 rows={}
 for suffix in ('','-bolt'):
  path=work/f'build-l6-ninja-gate{suffix}.log'
  checks=[json.loads(x.split(' ',1)[1]) for x in path.read_text().splitlines() if x.startswith('PGO_NINJA_CHECK ')]
  if len(checks)!=1 or checks[0]['violation_count'] or not checks[0]['profile_use'] or not checks[0]['runtime_compile']:raise CorrectnessGate(path.name)
  rows[path.name]=dict(sha256=sha(path),**checks[0])
 save(evidence/'L6-ninja.json',rows)
def runtime(flow,binary,evidence):
 ninja_proof(evidence)
 base=flow.pgo
 payload=base/'experiment-audit'
 files={'bin/clang-22':binary}
 for pattern in ('lib64/libLLVM.so.*','lib64/libclang-cpp.so.*','lib64/clang/22/lib/linux/*.a','lib64/libomp.so*'):
  for lib in base.glob(pattern):
   if lib.is_file() and not lib.is_symlink():files[lib.relative_to(base).as_posix()]=lib
 for name,src in files.items():
  dest=payload/'usr'/name
  dest.parent.mkdir(parents=True,exist_ok=True)
  shutil.copyfile(src,dest);dest.chmod(0o755)
 script="""import runpy,sys,os,json
from pathlib import Path
f=runpy.run_path(sys.argv[1])
root=Path.cwd()/'experiment-audit'
os.environ['RPM_BUILD_ROOT']=str(root)
inv=root.parent/'audit-inventory.json'
inv.write_text(json.dumps(f['pgo_payload'](root)))
f['pgo_runtime_dependencies'](root,{'build':Path.cwd()},inv)
"""
 log=flow.command(base,'runtime-audit','python3','-Bc',script,flow.helper)
 audit=next(json.loads(x.split(' ',1)[1]) for x in log.read_text().splitlines() if x.startswith('PGO_RUNTIME_CHECK '))
 inventory=load(base/'audit-inventory.json')
 if audit['status']!='PASS' or not audit['archive_members'] or len(inventory)!=len(files):raise CorrectnessGate(str(audit))
 save(evidence/'L6-runtime.json',dict(audit=audit,inventory=inventory,files={'usr/'+name:sha(src) for name,src in files.items()},scope='Local L6 payload, not a full package installation.'))
