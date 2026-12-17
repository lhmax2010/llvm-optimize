"""Remove only Task 237's duplicate Chromium checkout after timing."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess

root = Path.cwd().resolve()
assert root.parts[-3:] == ('archive', 'task237', 'local'), root
source = root/'chromium'
original = root.parent.parent/'task235/local/chromium'
expected = '93b0402cf7960845e1696727c4f23e8eee712a6f'
retained = [
    'build/config/warning_suppression.txt',
    'third_party/llvm-build/Release+Asserts/cr_build_revision',
]
out = root.parent/'report/tools/bolt/results/task237'
stage = json.loads((out/'chromium-inputs.json').read_text())
assert len(stage)==40 and all(Path(i['path']).is_file() for i in stage)
got = subprocess.check_output(['git','-C',str(original),'rev-parse','--verify',expected+'^{commit}'],text=True).strip()
assert got == expected, got
assert source.is_dir() and not source.is_symlink() and source.resolve().parent == root

mounts = subprocess.check_output(['findmnt','-n','-o','TARGET','--raw'],text=True).splitlines()
assert not any(Path(t).is_relative_to(source) for t in mounts), source
reduced = root/'chromium-retained-config'
assert not reduced.exists(), reduced
receipt = {'original_revision':got, 'retained_config':{}, 'deleted':[], 'df_before':shutil.disk_usage(root).free}
for rel in retained:
    target = reduced/rel
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source/rel,target)
    receipt['retained_config'][rel] = hashlib.sha256(target.read_bytes()).hexdigest()
duplicate = root/'chromium-expanded-disposable'
assert not duplicate.exists(),duplicate
source.rename(duplicate)
reduced.rename(source)
subprocess.run(['rm','-rf','--one-file-system',str(duplicate)],check=True)
assert not duplicate.exists(), duplicate
receipt['deleted'].append(str(duplicate))
pilot = root/'inputs-initial'
if pilot.is_dir() and not pilot.is_symlink():
    subprocess.run(['rm','-rf','--one-file-system',str(pilot)],check=True)
    assert not pilot.exists(),pilot
    receipt['deleted'].append(str(pilot))
receipt['df_after']=shutil.disk_usage(root).free
(out/'cleanup.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(receipt)
