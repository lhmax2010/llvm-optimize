from pathlib import Path
import re
import json
from concurrent.futures import ThreadPoolExecutor
from repository import local
import subprocess as sp

roots={
 'qb1255392':'https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261210.124421/',
 'official':'https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261211.091714/',
}
dest=local/'package-survey'
dest.mkdir(exist_ok=True)
out=local.parent/'report/tools/bolt/results/task230'
packages='brotli bzip2 cmake curl flex fmt gettext glib2 gpgme hwloc json-c jsoncpp libarchive libcap libffi libjpeg-turbo libpng libselinux libsolv libxml2 lz4 ninja openssl patchelf pcre2 sqlite tree xz zlib zstd'.split()
def visit(args):
    key,family=args
    url=roots[family]+f'builddata/buildlogs/standard/x86_64/succeeded/{key}.buildlog.txt'
    path=dest/f'{key}.{family}.txt'
    if not path.exists():
        cp=sp.run(['curl','-fsSL','--max-time','20','-o',path,url],capture_output=True,text=True)
        if cp.returncode: return key,family,{'url':url,'error':cp.stderr.strip()}
    lines=path.read_text(errors='replace').splitlines()
    completed=[int(x.group(1)) for line in lines if (x:=re.match(r'\[\s*(\d+)s\]',line))]
    uses=[]
    tests=[]
    git=[]
    for n,l in enumerate(lines,1):
        if (re.search(r'(?:clang\+\+|clang)\b',l) and
                re.search(r'(?:\s-c\s|CXX=|CC=|CXX compiler identification|C compiler identification)',l) and len(uses)<7):
            uses.append([n,l[:380]])
        if 'Executing(%check)' in l or re.search(r'\+ (ctest|make (check|test)|ninja (check|test))\b',l):
            tests.append([n,l[:380]])
        if ('Build from git' in l or 'Source RPM' in l or 'VCS:' in l or '/SRPMS/' in l) and len(git)<12:
            git.append([n,l[:380]])
    completed=max(completed,default=0)
    return key,family,dict(url=url,wall_seconds_reported=completed,
        clang=uses, check=tests, source=git, dependency_count=sum('cumulate ' in l for l in lines))
result={}
with ThreadPoolExecutor(max_workers=3) as pool:
    for name,family,row in pool.map(visit,[(p,family) for p in packages for family in roots]):
        result.setdefault(name,{})[family]=row
(out/'package-survey.json').write_text(json.dumps(result,indent=2)+'\n')
for name,items in result.items():
    cells=[f'pass {v["wall_seconds_reported"]}s / Clang {len(v["clang"])} / tests {len(v["check"])}' if 'clang' in v else v['error'] for v in items.values()]
    print(name,*cells,sep='\t')
