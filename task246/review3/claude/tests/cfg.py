import re,sys
tmpl,inst,out=sys.argv[1:]
t=open(tmpl).read(); i=open(inst).read()
mark='// End of prewritten config'
head=t[:t.index(mark)] if mark in t else t
tail=i[i.index(mark):]
vals={m[1]:m[2] for m in re.finditer(r'^#\s*define (\w+) (\S.*)$',i[:i.index(mark)],re.M)}
from collections import Counter
cnt=Counter(re.findall(r'^#\s*define (\w+)',head,re.M))
def f(m):
    n=m[2]
    return m[1]+n+' '+vals[n] if n in vals and (cnt[n]==1 or n in ('_GLIBCXX_EXTERN_TEMPLATE','_GLIBCXX_USE_DUAL_ABI','_GLIBCXX_USE_CXX11_ABI')) else m[0]
head=re.sub(r'^(#\s*define )(\w+)[ \t]*$',f,head,flags=re.M)
open(out,'w').write(head+tail)
