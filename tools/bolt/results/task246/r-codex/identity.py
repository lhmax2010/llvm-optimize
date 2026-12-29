from pathlib import Path as P
import re,subprocess as s
r=P(__file__).parent
def g(tree,*a):return s.check_output(['git','-C','data/'+tree,*a],text=True)
def norm(x):
 x=x[x.index('diff --git '):].split('\n-- \n')[0]
 return re.sub('^index [0-9a-f.]+','index',x.rstrip(),flags=re.M)
for stage,rr in [('s0','S0..fix/s0'),('s1','fix/s0..fix/s1')]:
 revs=g('gcc','rev-list','--reverse',rr).split()
 fs=sorted((r.parent/'e-patches'/stage).glob('*.patch'))[1:]
 assert len(revs)==len(fs)
 for n,(f,rev) in enumerate(zip(fs,revs),1):
  patch=f.read_text()
  assert patch.startswith('From '+rev+' '),f.name
  assert norm(patch)==norm(g('gcc','show','--format=',rev)),f.name
  print(stage,n,rev,'patch diff matches')
inc='libstdc++-v3/include/'
def fragment(tree,rev,file,start,lines):
 a=g(tree,'show',rev+':'+inc+file).splitlines()
 n=next(i for i,v in enumerate(a) if start in v)
 return a[n:n+lines]
for f,ref,token,n in [('bits/stl_iterator.h','gcc16','using __iter_key_t',21),('std/mdspan','0bcb57a2294','template<typename _IndexType, typename _OIndexTypeRef>',31)]:
 a=fragment('gcc','fix/s1',f,token,n)
 b=fragment('upstream',ref,f,token,n)
 print(f,ref,token,n,'lines equal:',a==b)
print('gcc16',g('upstream','rev-parse','gcc16').strip())
