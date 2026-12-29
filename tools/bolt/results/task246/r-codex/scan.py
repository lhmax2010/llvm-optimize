import re,collections,subprocess as sp
from pathlib import Path as P
r=P(__file__).parent;root=P('r-codex-work/src-s1/libstdc++-v3/include')
def clean(s):
 return re.sub(r'/\*.*?\*/|//[^\n]*',lambda m:'\n'*m[0].count('\n'),s,flags=re.S)
files={str(h.relative_to(root)):clean(h.read_text(errors='replace')) for h in sorted(root.rglob('*')) if h.is_file() and h.name not in ('Makefile.am','Makefile.in','version.def')}
def rows():
 for f,s in files.items():
  for i,line in enumerate(s.splitlines(),1):yield f,i,line
decl={}; base=[]; call=[]; diag=[]; fam=[]; stacks=collections.defaultdict(list)
for f,i,l in rows():
 for m in re.finditer(r'\b(?:this->|(?:[a-zA-Z_0-9]*[Bb]ase\w*|_Impl|_S_storage|_Extents|__mdspan)::(?:template\s+)?)(\w+)',l):
  base.append((f,i,m[0],m[1]))
 for m in re.finditer(r'\b_\w+\b',l):
  if l[:m.start()].endswith(('::','.','->')):continue
  k=m[0]
  if k not in decl:decl[k]=f+':'+str(i)
 if '_M_insert_unique_node' in l:call.append((f,i,l.strip()))
 if re.search(r'\b(__do_uninit\w*|__uninit\w*|__copy_move\w*|__fill\w*|__niter_base|__unwrappable_niter)\b',l):
  fam.append((f,i,l.strip()))
 m=re.search(r'diagnostic\s+(push|pop)\b',l)
 if m:
  if m[1]=='push':stacks[f].append(i)
  else:diag.append((f,stacks[f].pop() if stacks[f] else 'MISSING',i))
for f,v in stacks.items():
 for i in v:diag.append((f,i,'MISSING'))
def dump(name,rr):
 with open(r/name,'w') as out:
  for row in rr: print(*row,sep='\t',file=out)
dump('diag.tsv',diag);dump('unique.tsv',call);dump('family.tsv',fam)
dump('members.tsv',[(f,i,expr,decl.get(k,'unresolved' if k.startswith('_') else 'public')) for f,i,expr,k in base])
print('files',len(files),'qualified',len(base),'unique',len(call),'family',len(fam),'diag pairs/incidents',len(diag))
print('unresolved',collections.Counter(k for f,i,expr,k in base if k.startswith('_') and k not in decl))
print('imbalance',[x for x in diag if 'MISSING' in x])
legacy=[]
for f,s in files.items():
 cond=[]
 for i,line in enumerate(s.splitlines(),1):
  raw=line.strip()
  if re.match(r'#\s*(if|ifdef|ifndef)\b',raw):cond.append(raw);continue
  if re.match(r'#\s*else\b',raw) and cond:cond[-1]='NOT '+cond[-1];continue
  if re.match(r'#\s*elif\b',raw) and cond:cond[-1]=raw;continue
  if re.match(r'#\s*endif\b',raw) and cond:cond.pop();continue
  if not any(re.search(r'__cplusplus\s*(?:[<=]+\s*199711|<\s*201103)',x) and not x.startswith('NOT') or x.startswith('NOT') and re.search(r'__cplusplus\s*(?:>\s*199711|>=\s*201103)',x) for x in cond):continue
  for k in re.findall(r'\b((?:__|_M_|_S_)\w+)\s*(?:<[^;()]*?>)?\s*\(',line):
   legacy.append((f,i,k,raw))
dump('legacy.tsv',legacy)
print('C++98 branches',len(legacy))
