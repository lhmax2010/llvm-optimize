#!/usr/bin/env python3
"""run.py HDRDIR SRCTREE STDS TEST... [--dbg] [--cow] [--flags=a,b] [--verbose]
Small dg runner (not DejaGnu).  Honours -std in dg-options, target selectors and
dg-do kinds; any unexpected diagnostic is a FAIL (as dg "excess errors").  Max 2 jobs."""
import sys,re,subprocess,os,tempfile,shutil,glob,resource,concurrent.futures as cf
from collections import Counter
W=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/work'
a=[x for x in sys.argv[1:] if not x.startswith('--')]; o=[x for x in sys.argv[1:] if x.startswith('--')]
hdr,tree,stds,tests=W+'/hdr/'+a[0],W+'/t/'+a[1]+'/libstdc++-v3/testsuite',a[2].split(','),a[3:]
xf=(['-D_GLIBCXX_DEBUG'] if '--dbg' in o else [])+(['-D_GLIBCXX_USE_CXX11_ABI=0'] if '--cow' in o else [])
for x in o:
    if x.startswith('--flags='): xf+=x[8:].split(',')
YR={'98':98,'03':98,'11':111,'14':114,'17':117,'20':120,'23':123,'26':126,'2b':123,'2a':120,'2c':126}
files=[]
for t in tests:
    p=t if t.startswith('/') else tree+'/'+t
    files+=[p] if p.endswith('.cc') else sorted(glob.glob(p+'/**/*.cc',recursive=True))
def one(job):
    f,std=job; s=open(f,errors='replace').read()
    do=re.search(r'\{ dg-do (\w+)([^\n]*)',s); kind=do[1] if do else 'run'; tgt=do[2] if do else ''
    opts=[y for m in re.finditer(r'\{ dg-(?:additional-)?options "([^"]*)"',s) for y in m[1].split()]
    fs=[x for x in opts if x.startswith('-std=')]; opts=[x for x in opts if not x.startswith('-std=')]
    if fs: std=fs[-1][-2:]
    n=YR[std]; name=(os.path.relpath(f,tree) if f.startswith(tree) else os.path.basename(f))+' c++'+std
    for m in re.finditer(r'c\+\+(\d\d)(_only|_down)?',tgt):
        y=YR.get(m[1])
        if y and ((m[2]=='_only' and y!=n) or (m[2]=='_down' and n>y) or (m[2] is None and n<y)): return name,'UNSUPPORTED',''
    if 'dg-require-debug-mode' in s and '--dbg' not in o: return name,'UNSUPPORTED',''
    d=tempfile.mkdtemp(dir=W+'/bin'); exe=d+'/x'
    experr='dg-error' in s; expwarn='dg-warning' in s
    try:
        c=['nice','-n19','ionice','-c3','bash',W+'/../tests/cc.sh',hdr,'-std=gnu++'+std,'-I'+tree+'/util','-D_GLIBCXX_ASSERT','-g0','-O0',*opts,*xf,f]
        c+=['-fsyntax-only'] if kind=='compile' else ['-o',exe,W+'/lib/libtest-%s.a'%('cow' if '--cow' in o else 'n')]
        r=subprocess.run(c,capture_output=True,text=True,timeout=110)
        if experr: return name,'PASS' if r.returncode else 'FAIL','expected error absent'
        if r.returncode: return name,'FAIL','compile: '+next((l for l in r.stderr.split('\n') if 'error' in l),r.stderr[-200:])
        if expwarn!=('warning' in r.stderr): return name,'FAIL','warning mismatch: '+next((l for l in r.stderr.split('\n') if 'warning' in l),'none')
        if kind=='run':
            lim=None if '-fsanitize=address' in xf else (lambda:resource.setrlimit(resource.RLIMIT_AS,(3<<29,3<<29)))
            r=subprocess.run([exe],capture_output=True,text=True,timeout=30,cwd=d,preexec_fn=lim)
            if ('xfail *-*-*' in tgt)!=bool(r.returncode): return name,'FAIL','run %d: %s'%(r.returncode,(r.stderr[:300] if 'Sanitizer' in r.stderr else r.stderr[-250:]).strip().replace('\n',' '))
        return name,'PASS',''
    except subprocess.TimeoutExpired: return name,'FAIL','timeout'
    finally: shutil.rmtree(d,ignore_errors=True)
jl=[(f,s) for f in files for s in stds]
seen={}
for r in cf.ThreadPoolExecutor(2).map(one,jl): seen[r[0]]=r
for n,k,m in seen.values():
    if k=='FAIL' or '--verbose' in o: print(k,n,'|',m[:260])
print(a[0],'tests from',a[1],' '.join(xf),dict(Counter(r[1] for r in seen.values())))
