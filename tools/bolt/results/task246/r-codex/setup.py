from pathlib import Path as P
import shutil,subprocess as s
w=P('r-codex-work')
(w/'tmp').mkdir(exist_ok=True,parents=True)
inc='libstdc++-v3/include/'
rpm=next(P('data/S0/root/usr/lib64/gcc').glob('*/14*/include/c++'))
def git(*a):return s.check_output(['git','-C','data/gcc',*a])
for v,rev in [('base','S0'),('s0','fix/s0'),('s1','fix/s1')]:
 d=w/v
 shutil.copytree(rpm,d,dirs_exist_ok=True)
 for name in ('flat_map','flat_set','mdspan'):(d/name).unlink(missing_ok=True)
 src=w/('src-'+v)
 src.mkdir(exist_ok=True)
 p=s.Popen(['git','-C','data/gcc','archive',rev,inc],stdout=s.PIPE)
 s.run(['tar','-xC',src],stdin=p.stdout,check=True)
 assert p.wait()==0
 count=0
 for f in (src/inc).rglob('*'):
  if not f.is_file():continue
  rel=f.relative_to(src/inc)
  target=d/rel
  k=rel.parts[0]
  if k in ('std','c_global','c_compatibility'):target=d/f.name
  elif k=='precompiled':target=d/'x86_64-tizen-linux-gnu/bits'/f.name
  if target.is_file() or k=='std':
   shutil.copyfile(f,target)
   count+=1
 print(v,git('rev-parse',rev).decode().strip(),count)
for v,other in [('s0','pre5'),('s1','stagepre5')]:
 shutil.copytree(w/v,w/other,dirs_exist_ok=True)
 assert (w/v/'bits/ranges_base.h').read_bytes()==git('show','fix/s0:'+inc+'bits/ranges_base.h')
 (w/other/'bits/ranges_base.h').write_bytes(git('show','fix/s0~1:'+inc+'bits/ranges_base.h'))
for i,rev in enumerate(git('rev-list','--reverse','S0..fix/s0').decode().split(),1):
 d=w/('point'+str(i))
 shutil.copytree(w/'base',d,dirs_exist_ok=True)
 for path in git('diff','--name-only','S0',rev,'--',inc).decode().splitlines():
  assert path.startswith(inc+'bits/')
  (d/path[len(inc):]).write_bytes(git('show',rev+':'+path))
