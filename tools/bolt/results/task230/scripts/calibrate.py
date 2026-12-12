import json
from pathlib import Path
import sys
import time
from datetime import datetime

from repository import local

task229 = local.parents[2] / 'archive/task229/report'
evidence229 = task229/'tools/bolt/results/task229'
sys.path.insert(0,str(evidence229))
import benchmark_driver as calibration

out = local.parent/'report/tools/bolt/results/task230'
calibration.EVIDENCE = out
calibration.DATA = local/'packages/admission-work'
calibration.WORK = calibration.DATA/'work'
calibration.FIXED = calibration.DATA/'fixed/root'
calibration.WORK.mkdir(parents=True,exist_ok=True)
calibration.FIXED.parent.mkdir(parents=True,exist_ok=True)
old=json.loads((evidence229/'manifest.json').read_text())
runtime={}
root = calibration.DATA / 'T-B0'
root.mkdir(exist_ok=True)
for name in calibration.RUNTIME:
    p, = (local/'bootstrap').glob(f'{name}-[0-9]*.x86_64.rpm')
    runtime[name]={'path':str(p),'sha256':calibration.sha(p)}
    calibration.extract(p,root,'./usr/lib64/*','./lib64/*')
artifacts=local/'T-B0/artifacts'
clang_rpm,=artifacts.glob('clang-22*.x86_64.rpm')
llvm_rpm,=artifacts.glob('libllvm-22*.x86_64.rpm')
calibration.extract(clang_rpm,root,'./usr/bin/clang-22','./usr/lib64/libclang-cpp.so*')
calibration.extract(llvm_rpm,root,'./usr/lib64/libLLVM.so*')
clang=root/'usr/bin/clang-22'
loader=root/'lib64/ld-linux-x86-64.so.2'
def link_loader():
    fixed_loader=calibration.FIXED.parent/'loader'
    if not fixed_loader.exists():
        fixed_loader.hardlink_to(loader)
    assert calibration.sha(fixed_loader)==calibration.sha(loader)
link_loader()
variant={'root':str(root),'clang':str(clang),'loader':str(loader),
         'library_path':[str(root/'lib64'),str(root/'usr/lib64')],
         'clang_sha256':calibration.sha(clang),'loader_sha256':calibration.sha(loader)}
for row in old['single_inputs']:
    assert calibration.sha(Path(row['path']))==row['sha256']
manifest={'variants':{'B0':variant},'single_inputs':old['single_inputs']}
calibration.record(out/'calibration-env.json',{'runtime':runtime,'compiler':variant,
                  'inputs':old['single_inputs'],'cpu_set':list(calibration.MULTI)})
if '--prepare-only' in sys.argv:
    import subprocess
    fixed=calibration.bench.use_variant(variant,calibration.FIXED)
    command=[fixed['loader'],'--inhibit-cache','--library-path',':'.join(fixed['library_path']),
             fixed['clang'],'--no-default-config','--version']
    version=subprocess.check_output(command,text=True)
    assert 'clang version 22.1.8' in version
    print(version,end='')
    sys.exit(0)
index=1+len(list((out/'calibration').glob('attempt-*.json')))
while True:
    started=time.monotonic()
    result=calibration.calibration(manifest,index)
    now=datetime.now(calibration.ZONE)
    if result['controlled'] or now>=calibration.DEADLINE:
        calibration.record(out/'admission.json',{**result,'deadline':calibration.DEADLINE.isoformat(),
                           'forced_after_deadline':not result['controlled']})
        break
    index+=1
    time.sleep(max(0,min(900-(time.monotonic()-started),(calibration.DEADLINE-now).total_seconds())))
