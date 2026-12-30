from acquire import OUT, DATA,git
import csv, json
with (OUT/'g3-am-trees.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow(['path','position','layer','no','commit','tree','tree_check','author_subject_body_check'])
 def history(ref,n):
  rows=git('log','--reverse','--format=%H %T',f'{ref}~{n}..{ref}').splitlines()
  assert len(rows)==n
  return [r.split() for r in rows]
 for stack,ref in [(['l1','l2'],'l2'),(['l1','l1-opt','l2'],'l2opt')]:
  count=100 if ref=='l2' else 106
  actual=iter(history('refs/verify/g3-'+ref,count))
  i=0
  for group in stack:
   n={'l1':23,'l1-opt':6,'l2':77}[group]
   expected=history('refs/g3/'+group,n)
   trees=history('refs/g2/l2',n) if ref=='l2opt' and group=='l2' else expected
   for j,((commit,_),(_,tree)) in enumerate(zip(expected,trees),1):
    got,tip=next(actual)
    i+=1
    assert tree==tip
    def msg(c):return git('show','-s','--format=%an%n%ae%n%aI%n%B',c)
    assert msg(got)==msg(commit)
    w.writerow(['+'.join(stack),i,group,f'{j:04}',got,tip,'PASS','PASS'])
  assert i==count
