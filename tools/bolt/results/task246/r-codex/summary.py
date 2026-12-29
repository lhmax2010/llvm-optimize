from pathlib import Path as P
import collections as c,ast
r=P(__file__).parent
for file in ['headers.tsv','extra-headers.tsv']:
 rows=[x.split('\t') for x in (r/file).read_text().splitlines()[1:]]
 assert len({tuple(row[:3]) for row in rows})==len(rows)
 for v in ['s0','s1']:
  sel=[x for x in rows if x[0]==v]
  if not sel:continue
  add=c.Counter()
  print(file,v,'pairs',len(sel),'unchanged failures',sum(a==b!='0' for _,h,s,a,b,*_ in sel))
  for std in ['20','23','26']:
   subset=[x for x in sel if x[2]==std]
   print(std,'total',len(subset),'rc0',sum(x[4]=='0' for x in subset),'added_any',sum(x[7]!='{}' for x in subset),'added_pass',sum(x[7]!='{}' and x[4]=='0' for x in subset))
  for _,h,s,a,b,na,nb,diff,removed in sel:
   if a!=b:print('rc changed',h,s,a,b)
   for msg,n in ast.literal_eval(diff).items():
    add[msg.split(':')[0]]+=n
    if 'error:' in msg:print('new error',h,s,msg[:130])
   if h in ('flat_set','flat_map','mdspan'):print(h,s,a,b,na,nb)
  print('added',add)
for f in ('suite.log','candidate-suite.log'):
 print(f,c.Counter(tuple(x.split('\t')[2:]) for x in (r/f).read_text().splitlines() if '.cc\t' in x and len(x.split('\t'))==4))
