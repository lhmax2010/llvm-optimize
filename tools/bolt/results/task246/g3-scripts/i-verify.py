from acquire import OUT,DATA,git
from e_overlay import overlay
import json
results={}
for tag,ref,stack,target in [('L1F3','l1',['l1'],'refs/g3/l1'),('L1F3opt','opt',['l1','l1-opt'],'refs/g2/l1'),('L2F3','l2',['l1','l2'],'refs/g3/l2'),('L2F3opt','l2opt',['l1','l1-opt','l2'],'refs/g2/l2')]:
 ref='refs/verify/g3-'+ref
 actual=git('rev-list','--reverse','S0..'+ref).splitlines()
 expected=[]
 for layer in stack:expected+=git('rev-list','--reverse',('S0' if layer=='l1' else 'refs/g3/l1')+'..refs/g3/'+layer).splitlines()
 assert len(actual)==len(expected)
 for a,b in zip(actual,expected):
  assert git('show','-s','--format=%an%n%ae%n%at%n%B',a)==git('show','-s','--format=%an%n%ae%n%at%n%B',b),(a,b)
 tree=git('rev-parse',ref+'^{tree}').strip()
 assert tree==git('rev-parse',target+'^{tree}').strip()
 results[tag]=dict(stack=stack,count=len(actual),tree=tree,head=actual[-1],matches=target,message_author_date='PASS')
 (OUT/f'g3-overlay-{tag}.json').write_text(json.dumps(overlay(ref,DATA/'g3/headers'/tag),indent=2)+'\n')
 (OUT/'g3-am.json').write_text(json.dumps(results,indent=2)+'\n')
