import hashlib
import json
import lzma
from pathlib import Path
import shutil
import subprocess

from test_pgo_review import HERE, PACKAGING, h, load

verify = HERE/'verify'
series = json.loads((verify/'commits.json').read_text())
git = ['/usr/bin/git', '-C', str(PACKAGING.parent)]
candidate = HERE/'qb'
if not candidate.exists():
    subprocess.run(git+['worktree','add','--detach','--no-checkout',str(candidate),series['candidate']], check=True)
    qb_git = ['/usr/bin/git','-C',str(candidate)]
    subprocess.run(qb_git+['sparse-checkout','set','--cone','--sparse-index','packaging'], check=True)
    subprocess.run(qb_git+['checkout','--detach',series['candidate']], check=True)

qb = load('qb_helper', candidate/'packaging/clang-bolt-helper.py')
manifest = PACKAGING/'llvm-profiles.manifest'
qb_manifest = candidate/'packaging/llvm-profiles.manifest'
assert manifest.read_bytes() == qb_manifest.read_bytes()
assert json.loads(manifest.read_text())['status'] == 'UNQUALIFIED'
ready = verify/'ready-manifest.json'
ready.write_bytes(subprocess.check_output(git+['show',series['ready']+':packaging/llvm-profiles.manifest']))
assert json.loads(ready.read_text())['status'] == 'READY'
assets = {}
statuses = []
for project in 'TD':
    for mode in (False, True):
        try:
            h.select_pgo_profile(manifest, project, True, mode)
        except h.GateError as error:
            assert 'selected profile row status is UNQUALIFIED; expected READY. Complete package and benchmark qualification first.' == str(error)
        else:
            raise AssertionError('production accepted an unqualified row')
        candidate_row = qb.select_pgo_profile(qb_manifest, project, True, mode)
        assert candidate_row == h.select_pgo_profile(ready, project, True, mode)
        statuses.append({'project':project,'bolt':mode,'release':'REJECTED_UNQUALIFIED',
                         'qb':'PASS_UNQUALIFIED','ready':'PASS_READY'})
        for key in ('profdata','bolt_profile'):
            if key not in candidate_row:
                continue
            info = candidate_row[key]
            path = PACKAGING/info['file']
            if path.name in assets:
                assert assets[path.name] == info
                continue
            assert h.digest(path) == info['xz_sha256'] and path.stat().st_size == info['xz_bytes']
            raw = hashlib.sha256()
            found, count, last = False, 0, b''
            with lzma.open(path,'rb') as file:
                while block := file.read(1024*1024):
                    raw.update(block)
                    count += len(block)
                    found |= b'PLACEHOLDER' in last + block
                    last = block[-10:]
            assert not found and raw.hexdigest() == info['sha256'] and count == info['bytes']
            assets[path.name] = info

negative = {}
for project, foreign in (('T','D'), ('D','T')):
    row = qb.select_pgo_profile(qb_manifest, project, True, True)
    for kind in ('profdata','bolt_profile'):
        info = row[kind]
        name = info['file']
        source = PACKAGING/(foreign+name[1:])
        out = verify/'cross-check'
        out.mkdir(exist_ok=True)
        alias = out/name
        alias.symlink_to(source)
        try:
            qb.unpack_pgo_asset(alias, out/'output', info)
        except qb.GateError as error:
            assert 'compressed profile identity mismatch' in str(error)
            negative[f'{project}<-{foreign}:{kind}'] = {'status':'EXPECTED_REJECTION','message':str(error)}
        else:
            raise AssertionError('accepted a foreign asset')
        finally:
            alias.unlink()
        assert not (out/'output').exists()
(verify/'manifest-and-status.json').write_text(json.dumps({'statuses':statuses,'assets':assets,
                                                          'cross_project':negative},indent=2)+'\n')
print('Manifest 4/4 production reject UNQUALIFIED; 4/4 QB accept; 4/4 READY accept', flush=True)
print('Assets 4/4 compressed and expanded size/SHA; cross-project 4/4 expected rejections', flush=True)
