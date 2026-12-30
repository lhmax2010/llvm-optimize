from acquire import OUT,DATA,git
import os,subprocess as sp,json
env=dict(os.environ,GIT_INDEX_FILE=str(DATA/'g3/dependency-index'))
def run(*a,**kw):return sp.run(['git','-C',DATA/'gcc',*a],env=env,**kw)
res={}
for include in (False,True):
 run('read-tree','S0',check=True)
 for layer in ['l1','l2']:
  start='S0' if layer=='l1' else 'refs/g3/l1'
  for i,c in enumerate(git('rev-list','--reverse',start+'..refs/g3/'+layer).splitlines(),1):
   if layer=='l1' and not include and i==3:continue
   d=run('diff',c+'^',c,stdout=sp.PIPE,check=True).stdout
   rc=run('apply','--cached','--whitespace=nowarn',input=d).returncode
   if rc:break
  if rc:break
 res['with_0003' if include else 'without_0003']=dict(layer=layer,patch=i,rc=rc)
assert res['without_0003']==dict(layer='l2',patch=43,rc=1)
assert res['with_0003']==dict(layer='l2',patch=77,rc=0)
(OUT/'g3-prereq.json').write_text(json.dumps(res,indent=2)+'\n')
