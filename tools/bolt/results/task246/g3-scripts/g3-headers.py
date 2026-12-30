import g2_log
from acquire import DATA,OUT,git
from probe import compiler,PREFIX
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import re
d=DATA/'g3';base=DATA/'R/root'/PREFIX
tags={'R':base,'L1F3':d/'headers/L1F3','L2F3':d/'headers/L2F3'}
headers=set('algorithm deque forward_list list map set memory queue stack string vector unordered_map unordered_set iterator ranges functional random utility type_traits version span flat_map flat_set mdspan ext/memory debug/vector debug/forward_list debug/deque debug/unordered_map debug/unordered_set debug/list debug/map debug/set bits/stdc++.h'.split())
for p in git('diff','--name-only','base','refs/verify/g3-l2','--','libstdc++-v3/include').splitlines():
 rel=p.split('/',2)[-1].removeprefix('std/')
 if not rel.endswith(('.def','.in','.am')) and not rel.startswith('precompiled/'):headers.add(rel)
def check(job):
 hdr,std=job
 tmp=d/'isolate'/str(std)/hdr.replace('/','_');tmp.mkdir(exist_ok=True,parents=True)
 (tmp/'header.cc').write_text('#include <'+hdr+'>\n')
 counts={};results=[];diags=[]
 for tag,h in tags.items():
  if hdr!='bits/stdc++.h' and not (h/hdr).exists():continue
  res=compiler('R',['-std=c++'+str(std),'-Wall','-Wextra','-Wpedantic','-Wsystem-headers','-fsyntax-only','header.cc'],tmp,extra=['--ro-bind',str(h),'/'+PREFIX])
  messages=Counter();samples={}
  for l in res['stderr'].splitlines():
   if m:=re.search(r'([^ /:]+):(\d+):(\d+): (warning|(?:fatal )?error): (.*)',l):
    key=(m[1],m[4],m[5]);messages[key]+=1;samples[key]=m.group()
  added=messages-counts.get('R',Counter())
  counts[tag]=messages
  if tag!='R':
   for k,num in added.items():diags.append([tag,hdr,std,num,samples[k]])
  results.append([tag,hdr,std,'FAIL' if res['rc'] else 'PASS',sum(n for k,n in messages.items() if k[1]=='warning'),sum(n for k,n in added.items() if k[1]!='warning') if tag!='R' else 0])
 return results,diags
with ThreadPoolExecutor(4) as pool,(OUT/'g3-headers.tsv').open('w') as f,(OUT/'g3-new-diagnostics.tsv').open('w') as g:
 print('tree\theader\tmode\tresult\twarnings\tnew_errors',file=f)
 print('tree\theader\tmode\tcount\tdiagnostic',file=g)
 for r,z in pool.map(check,[(h,m) for h in sorted(headers) for m in (20,23,26)]):
  for row in r:print(*row,sep='\t',file=f,flush=True)
  for row in z:print(*row,sep='\t',file=g,flush=True)
