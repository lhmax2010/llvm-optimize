from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import xml.etree.ElementTree as ET

from repository import local,curl

out = local.parent / 'report/tools/bolt/results/task230'
mode = sys.argv[1]
assert mode in {'T-B0','T-B1'}
root = local/mode
state=json.loads((out/f'{mode}-state.json').read_text())
assert state['state']=='built'
destination = root/'artifacts'
destination.mkdir(exist_ok=True)
qb='https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261210.124421/repos/standard/'
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def query(path,args):
    return sp.check_output(['rpm',*args,str(path)],text=True).splitlines()
def filelists(kind):
    ns='{http://linux.duke.edu/metadata/repo}'
    base=qb+kind+'/'
    repomd=root/f'qb-{kind}-repomd.xml'
    if not repomd.exists():repomd.write_bytes(curl(base+'repodata/repomd.xml'))
    lst=next(x for x in ET.fromstring(repomd.read_bytes()).findall(ns+'data') if x.get('type')=='filelists')
    href=lst.find(ns+'location').get('href')
    path=local/'size'/f'{kind}-filelists.xml.gz'
    if not path.exists():path.write_bytes(curl(base+href))
    h=lst.find(ns+'checksum')
    assert hashlib.new(h.get('type'),path.read_bytes()).hexdigest()==h.text
    ns='{http://linux.duke.edu/metadata/filelists}'
    with gzip.open(path,'rb') as data:
        result={}
        for _,r in ET.iterparse(data,events=('end',)):
            if r.tag!=ns+'package':continue
            v=r.find(ns+'version')
            if r.get('arch')=='x86_64' and v.get('ver')=='22.1.8' and v.get('rel')=='3.1':
                result[r.get('name')]={'rpm_sha256':r.get('pkgid'),
                                      'paths':sorted({f.text for f in r.findall(ns+'file')}),
                                      'repodata':base+href}
            r.clear()
        return result

with ThreadPoolExecutor(2) as ex:
    published={}
    for data in ex.map(filelists,('packages','debug')):
        published.update(data)
logfile=root/'gbs.log'
txt=logfile.read_text(errors='replace')
lines=txt.splitlines()
checks={}
def refs(regex):
    return [[i,l[:800]] for i,l in enumerate(lines,1) if re.search(regex,l)][:30]
checks['profile_use']=refs(r'^\[.*\]\s+(?:\+.*-fprofile-instr-use=|PGO_PROFILE_(?:SELECT|PASS)|PGO_NINJA_(?:PASS|TIMING)|PGO_RUNTIME_(?:PASS|FAIL))')
checks['profile_source_unpack']=refs(r'^\[.*\]\s+\+.*(?:xz|unxz).*\b[TD]-clang\.')
checks['bolt_gate']=refs(r'^\[.*\]\s+(?:\{\x22)?(?:BOLT_GATE_(?:PASS|FAIL)|BOLT_STRIP_LAYOUT_(?:PASS|FAIL)|BOLT_PROFILE\b)')
checks['bolt_tool']=refs(r'^\[.*\]\s+\+.*clang-bolt-helper\.py (?:pipeline|prepare|record-rewrite)\b')
checks['cmake']=refs(r'^\[.*\] \+ (?:command )?cmake .*LLVM_ENABLE_PROJECTS=')
checks['actual_packaging']=refs(r'^\[.*\] Wrote: ')
for i,ln in enumerate(lines,1):
    if '"input_sha256":' in ln and '"tool_sha256"' in ln:
        d=json.loads(ln[ln.index('{'):])
        checks['bolt_receipt']={'line':i,**{k:d[k] for k in ('counts','argv','profile_sha256','input_sha256','output_sha256')}}
checks['requested_macros']=[i for i in state['argv'] if i.startswith('_without_clang_')]
assert not checks['profile_use'] and not checks['profile_source_unpack']
if mode=='T-B0':
    assert not checks['bolt_gate'] and not checks['bolt_tool']
elif not any('BOLT_STRIP_LAYOUT_PASS' in l for _,l in checks['bolt_gate']):
    raise RuntimeError('BOLT strip pass line missing')
if mode=='T-B1':
    bolt=checks['bolt_receipt']
    assert '-stale-threshold=5' in bolt['argv'] and bolt['counts']['R'] <= 0.05 and bolt['counts']['S_over_N'] <= 0.05
scratch=root/'gbs-root/local/BUILD-ROOTS/scratch.x86_64.0'
inventory=sp.check_output(['rpm','--dbpath',str(scratch/'var/lib/rpm'),'-qa','--qf',
                           '%{NAME}-%{VERSION}-%{RELEASE}\n'],text=True)
actual=set(inventory.splitlines())
pre=json.loads((out/f'{mode}-buildroot-diff.json').read_text())
assert actual == set(pre['installed_expected']), sorted(actual-set(pre['installed_expected']))
locrepo=root/'gbs-root/local/repos/tizen_base_toolchain_standard/x86_64'
receipts={}
for artifact in sorted((locrepo/'RPMS').rglob('*.rpm')):
    p=destination/artifact.name
    if p.exists() and p.stat().st_ino != artifact.stat().st_ino:
        raise RuntimeError(f'Two distinct artefacts for {artifact.name}')
    if not p.exists():os.link(artifact,p)
    name,vc,sourcerpm,arch=query(p,['-qp','--qf','%{NAME}\n%{VCS}\n%{SOURCERPM}\n%{ARCH}\n'])
    if arch!='x86_64': continue
    assert vc.endswith('#'+state['revision']), p
    old=published.get(name)
    paths=set(query(p,['-qpl']))
    receipt={'filename':p.name,'sha256':digest(p),'bytes':p.stat().st_size,'vcs':vc,
             'source_rpm':sourcerpm,'path':str(p),'path_count':len(paths)}
    if old:
        ref=set(old['paths'])
        receipt.update(reference_path_count=len(ref),reference_sha256=old['rpm_sha256'],
                       reference_filelists=old['repodata'],
                       only_local=sorted(paths-ref),only_qb=sorted(ref-paths))
    else:
        receipt.update(reference_unavailable=True,local_paths=sorted(paths))
    receipts[name]=receipt
assert {'clang','llvm','libllvm'}<=receipts.keys()
(out/f'{mode}-rpm-audit.json').write_text(json.dumps({
    'files':receipts,'build_root_rpm_q':sorted(actual),'gates':checks,'qb_only_packages':sorted(set(published)-set(receipts)),
    'note': 'Comparison is of installed path sets. Debug build-ID paths are retained in the diff.',
},indent=2)+'\n')
# Keep the original timestamped build and source RPM logs in the task archive.
for log in (root/'preflight-rpm.log', logfile):
    target=out/f'{mode}-{log.name}.gz'
    # Keep delta evidence compact; the full logs are already in the task archive.
    if log.name=='preflight-rpm.log':
        target.write_bytes(gzip.compress(log.read_bytes(),compresslevel=5,mtime=0))
before=shutil.disk_usage(root).free
if sp.run(['systemctl','--user','is-active','--quiet',f'llvm-opt-task230-{mode.lower()}.service']).returncode==0:
    raise RuntimeError('The build service must finish before cleanup')
mounts={Path(re.sub(r'\\([0-7]{3})',lambda m:chr(int(m[1],8)),s.split()[4]))
        for s in Path('/proc/self/mountinfo').read_text().splitlines()}
cleanup={}
for name in ('BUILD','BUILDROOT'):
    p=scratch/'home/abuild/rpmbuild'/name
    if not p.exists(): continue
    if p.resolve()!=p or p.stat().st_uid!=os.getuid() or any(t.is_relative_to(p) for t in mounts):
        cleanup[str(p)]='protected or foreign owner'
        continue
    cp=sp.run(['rm','-rf','--one-file-system','--',p],capture_output=True,text=True)
    cleanup[str(p)]='removed' if cp.returncode==0 and not p.exists() else cp.stderr
(out/f'{mode}-cleanup.json').write_text(json.dumps({'actions':cleanup,'before':before,
                                                   'after':shutil.disk_usage(root).free},indent=2)+'\n')
