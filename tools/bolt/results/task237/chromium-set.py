"""Prepare selected Chromium inputs and build only their generated dependencies."""
import argparse,collections,hashlib,json,os,re,shlex,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

here=Path.cwd()
tree=here/'chromium'
output='out.chrome.tz_v11.0.standard.x86_64'
objdir=tree/output
mount='/home/abuild/rpmbuild/BUILD/chromium-efl-1.1.144'
families=[
 ('blink','third_party/blink/',8),('v8','v8/',7),('base','base/',7),
 ('skia','third_party/skia/',6),('net','net/',6),('components','components/',6),
]
runroot=['bash','root-exec.sh']
ninja=runroot+['/usr/bin/ninja','-C',output]
def text(argv):
 return subprocess.check_output(argv,text=True)
def write(name,x):
 Path(name).write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
def args_for(row):
 a=shlex.split(row['command'])
 assert a[0].endswith(('/clang','/clang++')),a[0]
 src=row['file']
 out=[];i=1
 while i<len(a):
  v=a[i]
  if v in ('-MMD','-MD','-MP','-c',src):
   i+=1;continue
  if v in ('-o','-MF','-MT','-MQ'):
   i+=2;continue
  if v.startswith(('-MF','-MT','-MQ')) and len(v)>3:
   i+=1;continue
  out.append(v);i+=1
 return out
def pick():
 assert re.search(r'^rule cxx$',(objdir/'toolchain.ninja').read_text(),re.M)
 db=json.loads(text(ninja+['-t','compdb','-x','cxx']))
 qb=Path('../../task236/local/1260642/x86_64/chromium.txt').read_text()
 built=set(re.findall(r'\] \[\d+/52103\] CXX (\S+)',qb))
 print('cxx entries',len(db),'A1 built object paths',len(built),flush=True)
 used=[]
 for family,prefix,num in families:
  choices={}
  for row in db:
   src=row['file'].removeprefix('../')
   p=tree/src
   if row['output'] not in built or not row['output'].startswith('obj/') or not src.startswith(prefix) or not p.is_file() or p.suffix not in ('.cc','.cpp','.cxx'):continue
   if src.endswith('/layout_object.cc'):continue
   if re.search(r'(?:unittests?|fuzzer|browsertest|perftest|/test/|/tests/)',src):continue
   # CXX commands, not similarly named Rust/GYP helper rules.
   if not re.search(r'/clang\+\+\s',row['command']):continue
   choices.setdefault(src,row)
  pool=sorted(choices,key=lambda p:((tree/p).stat().st_size,p))
  assert len(pool)>=num,(family,len(pool))
  # Upper quantiles oversample template-heavy / long files. Timing
  # order is recorded from the G warmup, not guessed from QB timestamps.
  quantiles=[.18,.33,.48,.60,.73,.85,.95,.998]
  indexes=[min(int(len(pool)*q),len(pool)-1) for q in quantiles[-num:]]
  for idx in indexes:
   src=pool[idx];row=choices[src]
   row.update(id=f'{family}-{len(used):02d}',component=family,source=src,source_bytes=(tree/src).stat().st_size,language='c++')
   row['pre_flags']=args_for(row)
   used.append(row)
 assert len(used)==len({r['source'] for r in used})==40
 write('chromium-picked.json',used)
 return used
def compiled_flags(argv):
 final=[];i=0
 while i<len(argv):
  v=argv[i]
  if v in ('-I','-D','-U','-isystem','-iquote','-idirafter','-include','-imacros','-resource-dir'):
   i+=2;continue
  if v.startswith(('-I','-D','-U','-isystem','-iquote','-idirafter','-include','-imacros','-resource-dir=')):
   i+=1;continue
  final.append(v);i+=1
 return final
def preprocess(row):
 dest=here/'inputs'/(row['id']+'.ii')
 if dest.is_file():return row,None
 temp=dest.with_suffix('.temp')
 driver=mount+'/third_party/llvm-build/Release+Asserts/bin/clang++'
 cmd=runroot+['/bin/bash','-c','cd "$GN_GENERATOR_OUTPUT"; exec "$@"','cpp',driver,'--no-default-config',*row['pre_flags'],'-fno-color-diagnostics','-E','../'+row['source'],'-o','/experiment/'+temp.name]
 r=subprocess.run(cmd,text=True,stderr=subprocess.PIPE,stdout=subprocess.DEVNULL)
 if r.returncode==0:
  temp.replace(dest)
  return row,None
 temp.unlink(missing_ok=True)
 return row,r.stderr
def targets_for(missing,argv,known):
 exact=[]
 for i,v in enumerate(argv):
  if v in ('-I','-isystem','-iquote'):
   exact.append(argv[i+1])
  elif v.startswith('-I'):
   exact.append(v[2:])
 candidates=[os.path.normpath(os.path.join(d,missing)) for d in exact]
 match=[x for x in candidates if x.startswith('gen/') and x in known]
 if match:return match[0]
 match=sorted(x for x in known if x.endswith('/'+missing))
 return match[0] if len(match)==1 else None
def additional_missing(row, known):
 seed='gen/third_party/blink/renderer/bindings/buildflags.h'
 required={seed} if row["id"]=="blink-07" and seed in known and not (objdir/seed).is_file() else set()
 driver=mount+'/third_party/llvm-build/Release+Asserts/bin/clang++'
 cmd=runroot+['/bin/bash','-c','cd "$GN_GENERATOR_OUTPUT"; exec "$@"','deps',driver,
              '--no-default-config',*row['pre_flags'],'-fno-color-diagnostics','-MM','-MG','../'+row['source']]
 r=subprocess.run(cmd,text=True,capture_output=True)
 if r.returncode:
  return required
 words=shlex.split(r.stdout.replace(chr(92)+chr(10),' '))[1:]
 missing=required
 for word in words:
  if word.startswith(('../','/','gen/')):
   continue
  match=targets_for(word,row['pre_flags'],known)
  if match and not (objdir/match).is_file():
   missing.add(match)
 return missing
def build_targets(targets,seq):
 argv=ninja+['-j4',*sorted(targets)]
 dry=text(ninja+['-n','-j4',*sorted(targets)])
 Path(f'generated-{seq:02d}.plan').write_text(dry)
 if 'ninja: no work to do.' in dry:
  raise RuntimeError(f'Generated header lookup did not advance: {sorted(targets)}')
 links=re.findall(r'^\[\d+/\d+\] (?:SO)?LINK(?:\s+\(.*?\))?\s+(\S+)',dry,re.M)
 allowed=r'(?:^|/)(?:torque[^/]*|protoc[^/]*|mksnapshot[^/]*|v8_.*|gen[^/]*|character_data_generator|bytecode_builtins_list_generator|cppgen_plugin|protozero_plugin|ipc_plugin|protozero_descriptor_diff|flatc|python[^/]*|cxxbridge[^/]*)$'
 bad=[p for p in links if not re.search(allowed,p)]
 if bad:raise RuntimeError(f'Review generator dependency links in generated-{seq:02d}.plan: {bad}')
 print('generate',seq,len(targets),'targets',len(dry.splitlines()),'ninja dry-run lines',flush=True)
 with Path(f'generated-{seq:02d}.log').open('w') as f:
  subprocess.run(argv,stdout=f,stderr=subprocess.STDOUT,check=True)
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--select-only',action='store_true')
 opts=parser.parse_args()
 rows=json.loads(Path('chromium-picked.json').read_text()) if Path('chromium-picked.json').exists() else pick()
 if opts.select_only:return
 known={l.rsplit(': ',1)[0] for l in text(ninja+['-t','targets','all']).splitlines() if l.startswith('gen/')}
 last=max((int(p.stem.rsplit("-",1)[1]) for p in here.glob("generated-*.plan")),default=0)
 for iteration in range(last+1,last+512):
  missing=[]
  with ThreadPoolExecutor(max_workers=4) as pool:
   for row,err in pool.map(preprocess,rows):
    if err:missing.append((row,err))
  print('pass',iteration,'remaining',len(missing),flush=True)
  if not missing:break
  targets=set();unresolved=[]
  for row,err in missing:
   err=re.sub(r'\x1b\[[0-9;]*m','',err)
   m=re.search(r"fatal error: '([^']+)' file not found",err)
   target=targets_for(m[1],row['pre_flags'],known) if m else None
   if target:targets.add(target)
   else:unresolved.append([row['id'],row['source'],err[-4000:]])
  if len(missing)<=9:
   with ThreadPoolExecutor(max_workers=4) as pool:
    for more in pool.map(lambda item:additional_missing(item[0],known),missing):
     targets.update(more)
  write('preprocess-unresolved.json',unresolved)
  if not targets:raise RuntimeError('Preprocessor inputs still missing, see preprocess-unresolved.json')
  build_targets(targets,iteration)
 else:raise RuntimeError('Generated-header discovery did not converge')
 results=[]
 for row in rows:
  p=here/'inputs'/(row['id']+'.ii')
  with p.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
  results.append(dict(id=row['id'],component=row['component'],path=str(p),source=row['source'],
    source_bytes=row['source_bytes'],output=row['output'],language='c++',bytes=p.stat().st_size,sha256=sha,
    flags=compiled_flags(row['pre_flags']),pre_argv=row['pre_flags'],original=row['command']))
 write('chromium-inputs.json',results)
 for p in objdir.rglob('*.o'):
  p.unlink()
 print('Chromium 40 inputs ready',flush=True)
if __name__=='__main__':main()
