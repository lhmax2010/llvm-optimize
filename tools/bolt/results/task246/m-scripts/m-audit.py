from pathlib import Path
from acquire import OUT,git
import csv,hashlib,re
rows=list(csv.DictReader((OUT/'m-series.tsv').open(),delimiter='\t'))
assert len(rows)==109
with (OUT/'m-audit.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow(['layer','number','file','sha256','files','v4_subject_equal','v4_paths_edits_equal','v4_author_equal'])
 for r in rows:
  layer=r['layer']
  p,=(OUT/'g5-patches'/layer).glob(r['number']+'-*.patch')
  c=r['commit'];v4=r['original']
  assert p.read_text().splitlines()[0].split()[1]==c
  def same(n):return git('show','-s','--format='+n,c)==git('show','-s','--format='+n,v4)
  def diff(q):return [x for x in git('diff','--no-renames','--no-abbrev',q+'^',q).splitlines() if x.startswith(("diff --git ","+","-"))]
  files=git('diff','--name-only',c+'^',c).splitlines()
  result=['new']*3
  if v4!='local':
   result=[same('%s'),diff(c)==diff(v4),same('%an%n%ae%n%aI')]
   assert result[2] and result[0]==(layer!='l1' or r['number']!='0009')
   if layer!='l1':assert result[1]
  w.writerow([layer,r['number'],p.name,hashlib.sha256(p.read_bytes()).hexdigest(),','.join(files),*result])
