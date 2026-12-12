import contextlib,gzip,hashlib,json,sys,subprocess,urllib.parse
from pathlib import Path
import xml.etree.ElementTree as ET
local=Path(__file__).resolve().parent
def curl(url):
    return subprocess.check_output(['curl','--fail','--location','--silent','--show-error','--max-time','30',url])
def repo(base, tag):
    c=local/'metadata'; c.mkdir(exist_ok=True)
    p=c/(tag+'.json')
    if p.is_file(): return json.loads(p.read_text())
    e=ET.fromstring(curl(base+'repodata/repomd.xml'))
    ns='{http://linux.duke.edu/metadata/repo}'
    row=next(r for r in e.findall(ns+'data') if r.get('type')=='primary')
    alg=row.find(ns+'checksum').get('type')
    sha=row.findtext(ns+'checksum')
    loc=row.find(ns+'location').get('href')
    blob=curl(urllib.parse.urljoin(base,loc))
    assert hashlib.new(alg,blob).hexdigest()==sha
    e=ET.fromstring(gzip.decompress(blob))
    ns='{http://linux.duke.edu/metadata/common}'
    ans={}
    for row in e.findall(ns+'package'):
        name=row.findtext(ns+'name')
        arch=row.findtext(ns+'arch')
        if arch not in ('x86_64','noarch'): continue
        ver=row.find(ns+'version').attrib
        nvr='-'.join((name,ver['ver'],ver['rel']))
        h=row.find(ns+'checksum')
        ans[nvr]=[urllib.parse.urljoin(base,row.find(ns+'location').get('href')),h.get('type'),h.text,name]
    p.write_text(json.dumps(ans,indent=2)+'\n')
    return ans
def buildroot_log(qb):
    ws=local.parents[2]
    return ws/f'archive/task222/local/qb/{qb}/x86_64-llvm.buildlog.txt'
def buildroot_nevrs(qb):
    import re
    out=[]
    with buildroot_log(qb).open() as stream:
        for l in stream:
            if 'now installing cumulated packages' in l: break
            if m:=re.search(r'\bcumulate ([\w.+~%-]+)$',l): out.append(m[1])
    return list(dict.fromkeys(out))
def url(scope,project,snapshot):
    return f'https://download.tizen.org/{scope}/TIZEN/Tizen/{project}/{snapshot}/repos/standard/packages/'
if __name__=='__main__':
    t=repo(url('snapshots','Tizen-Base-Toolchain','tizen-base-toolchain_20261030.061318'),'G1-T')
    d=repo(url('snapshots','Tizen-Base-Dev','tizen-base-dev_20261127.025007'),'pinned-D')
    print('G1 snapshot tool RPM:',*[v for k,v in t.items() if k.startswith(('clang-22.','libllvm-22.','llvm-22.'))],sep='\n')
    v=buildroot_nevrs(1255391)
    print('QB 1255391 dependency differences:',len(v),[k for k in v if k not in d])
