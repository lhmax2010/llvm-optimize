from acquire import DATA,OUT,git
from e_overlay import overlay
import json,csv,hashlib,subprocess as sp,os
results={}
rows=list(csv.DictReader((OUT/'l-series.tsv').open(),delimiter='\t'))
with (OUT/'l-am-trees.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow(['endpoint','layer','number','commit','tree','mail_sha256','result'])
 for tag,ref,stack in [('L1F4','l1',['l1']),('L1F4opt','opt',['l1','l1-opt']),('L2F4','l2',['l1','l2']),('L2F4opt','l2opt',['l1','l1-opt','l2'])]:
  ref='refs/verify/g4-'+ref
  commits=git('rev-list','--reverse','S0..'+ref).splitlines()
  expected=[r for r in rows if r['layer'] in stack]
  for c,r in zip(commits,expected,strict=True):
   a=r['commit']
   def desc(q):return git('show','-s','--format=%an%n%ae%n%aI%n%B',q)
   assert desc(a)==desc(c)
   def tree(q):return git('rev-parse',q+'^{tree}').strip()
   if tag!='L2F4opt' or r['layer']!='l2':assert tree(c)==tree(a)
   p,=(OUT/'g4-patches'/r['layer']).glob(r['number']+'-*.patch')
   w.writerow([tag,r['layer'],r['number'],c,tree(c),hashlib.sha256(p.read_bytes()).hexdigest(),'PASS'])
  results[tag]=dict(stack=stack,count=len(commits),tree=tree(ref),head=commits[-1],apply='PASS')
  (OUT/f'l-overlay-{tag}.json').write_text(json.dumps(overlay(ref,DATA/'l/headers'/tag),indent=2)+'\n')
# Applying the optional changes after L2 must yield the same combined tree.
env=dict(os.environ,GIT_INDEX_FILE=str(DATA/'l/check-index'))
def command(*a,**kw):return sp.check_output(['git','-C',DATA/'gcc',*a],env=env,**kw)
command('read-tree','refs/verify/g4-l2')
command('apply','--cached','--whitespace=nowarn',input=command('diff','refs/g4/l1','refs/g4/l1-opt'))
assert command('write-tree').decode().strip()==results['L2F4opt']['tree']
(OUT/'l-am.json').write_text(json.dumps(results,indent=2)+'\n')
