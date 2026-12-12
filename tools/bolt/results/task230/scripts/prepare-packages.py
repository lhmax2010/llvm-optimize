import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
import re
import subprocess as sp
import tarfile

from repository import local, repo, url

out = local.parent / 'report/tools/bolt/results/task230'
qb = 'https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261210.124421/'
packages = {
    'bzip2': 'small C, compression',
    'libcap': 'small C, Linux capabilities',
    'libxml2': 'medium C, XML parsing',
    'zstd': 'medium C, compression',
    'curl': 'large C, network library and CLI',
    'jsoncpp': 'small C++, JSON parsing',
    'libffi': 'small C, calling convention library',
    'cmake': 'large C++, build tool and utilities',
}
benchmark = local / 'packages'
srcdir = benchmark / 'sources'
common = benchmark / 'common'
product = local / 'size/T-qb'
for folder in [srcdir, common, product]:
    folder.mkdir(exist_ok=True,parents=True)
state = json.loads((out/'package-survey.json').read_text())
core = json.loads((local/'metadata/T-batch1.json').read_text())
published = json.loads((local/'metadata/T-qb.json').read_text())
llvm = {v[3]:v for key,v in published.items() if key.endswith('-22.1.8-3.1') and v[3]!='libllvm' and
        v[3].startswith(('llvm','clang','lldb','compiler-rt','libomp','python-clang'))}
llvm['libllvm']=published['libllvm-22.1.8-3.1']
assert len(llvm) == 12
def sha(path):
    with path.open("rb") as stream:return hashlib.file_digest(stream, "sha256").hexdigest()
def fetch(uri, path, digest=None):
    if path.exists() and (not digest or sha(path)==digest):
        return
    temp=path.with_suffix('.download')
    sp.run(['curl','-fsSL','--retry','2','--max-time','300','-o',temp,uri],check=True)
    if digest and sha(temp)!=digest:
        raise RuntimeError(f'Checksum mismatch for {uri}')
    temp.rename(path)

def source_package(pkg,reason):
    row=state[pkg]
    assert all(k in row and row[k].get('clang') and not row[k]['check'] for k in ('qb1255392','official'))
    logpath=local/'package-survey'/f'{pkg}.qb1255392.txt'
    logs=[(local/'package-survey'/f'{pkg}.{tag}.txt').read_text() for tag in ('qb1255392','official')]
    srcmd5=[re.search(r"srcmd5 '([^']+)'", s)[1] for s in logs]
    assert srcmd5[0]==srcmd5[1], (pkg,srcmd5)
    name=re.search(r'Wrote: [^\n]+/([^/\n]+\.src\.rpm)',logs[0])[1]
    uri=qb+'repos/standard/source/'+name
    source=srcdir/name
    fetch(uri,source)
    sp.run(['rpm','-K','--nosignature',source],check=True,stdout=sp.DEVNULL)
    p=srcdir/pkg/'packaging'
    p.mkdir(parents=True,exist_ok=True)
    with sp.Popen(['rpm2cpio', source],stdout=sp.PIPE) as first:
        assert first.stdout is not None
        sp.run(['cpio','--quiet','-idm','--no-absolute-filenames'],stdin=first.stdout,cwd=p,check=True)
        first.stdout.close()
        assert not first.wait()
    spec=p/f'{pkg}.spec'
    assert spec.is_file()
    version,release,vcs=sp.check_output(['rpm','-qp','--qf','%{VERSION}\n%{RELEASE}\n%{VCS}\n',source],text=True).splitlines()
    actual_header=re.search(r'(?m)^Release:\s*(\S+)',spec.read_text())[1]
    raw_version=re.search(r'(?m)^Version:\s*(\S+)',spec.read_text())[1]
    sources={}
    for path in sorted(p.iterdir()):
        if not path.is_file():continue
        try:
            with tarfile.open(path,mode='r|*') as source_tar:
                file_count={'C':0,'C++':0}
                for item in source_tar:
                    if not item.isfile():
                        continue
                    ext=PurePosixPath(item.name).suffix.lower()
                    if ext in ('.cc','.cpp','.cxx','.c++') or PurePosixPath(item.name).suffix=='.C':
                        file_count['C++']+=1
                    elif ext=='.c':
                        file_count['C']+=1
                sources[path.name]=file_count
        except (tarfile.ReadError,tarfile.CompressionError):
            pass
    dependencies=set(re.findall(r'\bcumulate ([\w.+~%-]+)\s*$',logs[0],re.M))
    return pkg,{'reason':reason,'source_url':uri,'source_rpm':str(source),'source_sha256':sha(source),'srpm_vcs':vcs,
                 'spec':str(spec),'spec_version':raw_version,'spec_release':actual_header,
                 'rpm_header_version':version,'rpm_header_release':release,
                 'srcmd5_qb_and_official':srcmd5[0],'archive_c_cpp_sources':sources,
                 'source_files':{lang:sum(s[lang] for s in sources.values()) for lang in ('C','C++')},
                 'worker_nevr':sorted(dependencies), 'qb_seconds':row['qb1255392']['wall_seconds_reported']}
with ThreadPoolExecutor(max_workers=3) as pool:
    result=dict(pool.map(lambda p:source_package(*p),packages.items()))
names=set(llvm)
for row in result.values():
    for n in row['worker_nevr']:
        names.add(n.rsplit('-',2)[0])
# Include all snapshot equivalents of the original QB dependency names, plus
# the libraries needed when the pinned snapshot uses an older version.
names.update(['libedit','libform6','libmenu6','libpanel6','liblzma-devel','libzstd-devel',
              'libopenssl-devel','libopenssl1.1-devel','libcurl','libcurl-devel','openssl','rpm-devel',
              'liblldb','liblldb-devel','llvm-libunwind','libstdc++-devel','libmagic'])
def providers():
    for row in core.values():
        if row[3] in names and row[3] not in llvm:
            yield common,row
    for row in llvm.values():
        yield product,row

def fill(args):
    dest,row=args
    uri,algo,digest,name=row
    assert algo=='sha256'
    p=dest/uri.rsplit('/',1)[1]
    previous=local/'bootstrap'/p.name
    if not p.exists() and previous.is_file() and sha(previous)==digest:
        os.link(previous,p)
    else:
        fetch(uri,p,digest)
    return name,dict(path=str(p),sha256=digest,url=uri)
with ThreadPoolExecutor(max_workers=4) as pool:
    provenance=dict(pool.map(fill,providers()))
sp.run(['createrepo_c','--workers','1',common],check=True)
(out/'package-sources.json').write_text(json.dumps(result,indent=2)+'\n')
(out/'package-repos.json').write_text(json.dumps({'common_snapshot':'tizen-base-toolchain_20261127.122133',
  'compiler_overlay':'QB 1255392 PGO+BOLT','inputs':provenance},indent=2)+'\n')
for name,row in result.items():
    print(name,row['source_files'],row['spec_version'],row['spec_release'],row['qb_seconds'])
