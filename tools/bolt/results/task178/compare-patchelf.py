import json
import resource
import shutil
import subprocess
from qualify import A, W, helper, setup, namespace, launcher, elf_facts

def main():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    stage=A/'new-patchelf'
    stage.mkdir()
    raw=W/'archive/task177/artifacts/payload/usr/bin/clang-22'
    result={}
    after=stage/'clang.accel'
    shutil.copy2(raw,after)
    argv=[str(A/'patchelf-new'),'--set-interpreter','/emul/usr/lib64/ld-linux-x86-64.so.2',str(after)]
    subprocess.run(argv,check=True,cwd=stage)
    result.update(argv=argv,tool_sha256=helper.digest(A/'patchelf-new'),before={'sha256':helper.digest(raw)},
                  after=elf_facts(after))
    launch=namespace([str(after),'--version'], None,stage)
    p=subprocess.run(launch,text=True,capture_output=True,timeout=90)
    result['startup']={'argv':launch,'rc':p.returncode,'stdout':p.stdout,'stderr':p.stderr}
    if p.returncode==0:
        build=setup()
        helper.call=launcher(stage)
        resource_dir=build/'lib64/clang/22'
        try:
            result['tiny']=helper.tiny_gate(str(raw),str(after),stage/'tiny',str(resource_dir))
            result['real']=helper.real_gate(raw,after,build,stage/'real',resource_dir)
        except helper.GateError as e:
            result['error']=str(e)
    helper.save(stage/'result.json',result)
    print(json.dumps(result),flush=True)
if __name__=='__main__':
    main()
