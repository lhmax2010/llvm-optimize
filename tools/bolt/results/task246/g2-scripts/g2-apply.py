import os,sys,json,subprocess as sp
from acquire import DATA,OUT,git
from e_overlay import overlay
from probe import admit
d=DATA/'g2';layer=sys.argv[1];label=layer.upper()+'F'
start='S0' if layer=='l1' else 'refs/g2/l1'
ref='refs/g2/'+layer
p=OUT/'g-patches'/layer
p.mkdir(parents=True,exist_ok=True)
for f in p.glob('[0-9]*.patch'):f.unlink()
git('format-patch','--no-signature','--no-stat','--subject-prefix=PATCH v2','-o',str(p),start+'..'+ref)
w=d/label
admit()
if w.exists():git('worktree','remove',str(w))
git('worktree','add','-q','--detach',str(w),'0d24f8c06f5')
def wg(*args):return sp.check_output(['git','-C',w,*args],text=True).strip()
with (OUT/f'g2-am-{label}.tsv').open('w') as out:
 print('patch\tcommit\ttree\tresult',file=out)
 for lvl in ['l1']+(['l2'] if layer=='l2' else []):
  files=sorted((p.parent/lvl).glob('[0-9]*.patch'))
  base=wg('rev-parse','HEAD')
  wg('am','--quiet','--whitespace=nowarn',*files)
  for f,a,b in zip(files,wg('rev-list','--reverse',base+'..HEAD').splitlines(),wg('rev-list','--reverse',('S0' if lvl=='l1' else 'refs/g2/l1')+'..refs/g2/'+lvl).splitlines(),strict=True):
   tree=wg('rev-parse',a+'^{tree}')
   assert tree==wg('rev-parse',b+'^{tree}')
   assert wg('show','-s','--format=%an <%ae>',a)==wg('show','-s','--format=%an <%ae>',b)
   print(f.name,a,tree,'PASS',sep='\t',file=out)
 wg('update-ref','refs/verify/g2-'+layer,'HEAD')
 (OUT/f'g2-overlay-{label}.json').write_text(json.dumps(overlay(wg('rev-parse','HEAD'),d/'headers'/label),indent=2)+'\n')
