from acquire import DATA,OUT,git
from pathlib import Path
import csv,os,subprocess as sp,re,json,hashlib
rows=list(csv.DictReader((OUT/'g3-titles.tsv').open(),delimiter='\t'))
assert len(rows)==106
audit=[]
for row in rows:
 a,b=row['v2_commit'],row['v3_commit']
 layer=row['v3_layer']
 msg=git('show','-s','--format=%B',b).rstrip()
 assert msg.split('\n',1)[1]==git('show','-s','--format=%B',a).rstrip().split('\n',1)[1]
 assert all(re.search('^'+key+':',msg,re.M) for key in ['Problem','Root cause','Reproducer','Fix','Upstream','Verification'])
 assert msg.splitlines()[0]==row['v3_subject']
 parts=re.findall(r'^([a-f0-9]{40}) (.+)$',msg,re.M)
 if row['primary']!='local':
  assert (row['primary'],row['v3_subject']) in parts
  for sha,title in parts:assert sp.check_output(['git','-C',DATA/'g/tree','show','-s','--format=%s',sha]).decode().rstrip()==title
 else:assert row['v2_subject']==row['v3_subject']
 p,=(OUT/'g3-patches'/layer).glob(row['v3_no']+'-*.patch')
 audit.append(dict(layer=layer,number=row['v3_no'],upstream_titles=len(parts),subject='PASS',body='PASS',sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
with (OUT/'g3-audit.tsv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=audit[0].keys(),delimiter='\t',lineterminator='\n')
 w.writeheader();w.writerows(audit)
