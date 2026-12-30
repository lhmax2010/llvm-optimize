from acquire import DATA,OUT
import subprocess as sp,csv
u=DATA/'g/tree';d=DATA/'g2'
def git(*a):return sp.check_output(['git','-C',u,*a],text=True).strip()
with (OUT/'g2-followups.tsv').open('w') as f:
 print('上游提交','分支','对应用例','是否适用','结论及理由',sep='\t',file=f)
 for l in (d/'map').read_text().splitlines():
  ids,b,case,patch,why=l.split(' ',4)
  oid=ids.split('/')[case=='PR122661']
  subj=git('show','-s','--format=%s',oid)
  if patch!='-':patch='/'.join(('L1' if int(x)<=29 else 'L2')+'-%04d'%int(x) for x in patch.split('/'))
  print(ids,'master' if b=='m' else 'releases/gcc-'+b,case,'YES' if patch!='-' else 'NOT-APPLICABLE',patch+' '+why+' | '+subj,sep='\t',file=f)
for case,title,fix,note in [
 ('G8multi','Initializer-list assignment can separate equivalent unordered keys','Use _M_insert_multi_node for non-unique containers, with a scoped node guarding the allocation. Retain the duplicate check and unique insertion for unique containers.','The two equivalent elements must remain adjacent and count(7) must return two. With a constant hash, the unique insertion primitive places the intervening key inside that group.'),
 ('G8','A failed rehash during unordered_set list assignment leaks a node','After duplicate detection, construct _Scoped_node from the reuse generator. Pass the owned pointer to _M_insert_unique_node and clear it only after insertion succeeds.','The allocator permits one node and rejects the larger bucket allocation. All live allocations should be released when the exception unwinds. Passing the raw node directly to insertion leaves it without an owner if rehash throws.')]:
 rows=[r for r in csv.DictReader((OUT/'g2-before.tsv').open(),delimiter='\t') if r['case']==case and r['tree'].startswith('up')]
 body='# Draft for libstdc++ maintainers\n\n## '+title+'\n\n'+note+'\n\n~~~cpp\n'+(OUT/f'g-cases/{case}.cc').read_text()+'~~~\n\n## Reproduction\n\nUse g++ -std=gnu++17 -fsanitize=address,undefined -no-pie example.cc and run with leak detection enabled. A zero exit indicates success.\n\nI used the GCC 14.2 compiler and runtime with upstream header overlays and definitions for unavailable configuration macros. Native builds of these upstream revisions remain unverified.\n\n| Header revision | Mode | Execution |\n|---|---|---|\n'
 for r in rows:
  tag={'upmain':'master','upgcc15':'gcc15','upgcc16':'gcc16'}[r['tree']]
  body+=f'| {tag} {git("rev-parse","refs/g2/"+tag)} | GNU++{r["mode"]} | {r["result"]} ({r["phase"]}) |\n'
 body+='\n## Suggested change\n\n'+fix+'\n'
 (OUT/('g2-draft-'+('multi' if case=='G8multi' else 'unique')+'.md')).write_text(body)
