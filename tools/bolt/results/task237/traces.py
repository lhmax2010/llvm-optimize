from pathlib import Path
import json,os,statistics,subprocess,sys
r=Path.cwd()
prior=Path('../../task229/local/compilers/B3').resolve()
ldr=prior/'lib64/ld-linux-x86-64.so.2'
libs=':'.join(str(prior/p) for p in ('lib64','usr/lib64'))
dataset=sys.argv[1]
rows=json.loads((r/f'{dataset}-inputs.json').read_text())
# Prefer longest observed baseline CPU TU from the shared benchmark.
bench_dir=r.parent/'report/tools/bolt/results/task237'/dataset/'G-T0-T1-T3/single'
timings=[]
for f in bench_dir.glob('*-G.json'):
 timings.extend(json.loads(f.read_text())['rows'])
def rank(x):
 ts=[t['cpu_s'] for t in timings if t['tu']==x['id']]
 return statistics.median(ts) if ts else x['bytes']
row=max(rows,key=rank)
out=r.parent/'report/tools/bolt/results/task237'
exe={'G':r/'bin-G/clang','T3':Path('../../task233/local/base/tizen-base-dev_20261214.053025/elf/x86_64-clang').resolve()}
def resolve_flags(flags):
 result=[]
 for flag in flags:
  if flag=='--warning-suppression-mappings=../build/config/warning_suppression.txt':
   flag=f"--warning-suppression-mappings={r/'chromium/build/config/warning_suppression.txt'}"
  elif flag=='--sysroot=../../../../../../':
   flag=f"--sysroot={r/'sysroot'}"
  result.append(flag)
 return result
results={}
samples={v:[] for v in exe}
commands={v:[] for v in exe}
for rep in range(1,4):
 order=list(exe) if rep%2 else list(reversed(exe))
 for label in order:
  bin=exe[label]
  file=r/f'{dataset}-{label}-{rep}.time.json'
  obj=r/'trace.o'
  argv=['taskset','-c','1',str(ldr),'--inhibit-cache','--library-path',libs,str(bin),'--no-default-config',*resolve_flags(row['flags']),'-x','c++-cpp-output','-c',row['path'],'-o',str(obj),f'-ftime-trace={file}']
  commands[label].append(argv)
  r0=subprocess.run(argv,text=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
  if r0.returncode:
   obj.unlink(missing_ok=True)
   raise RuntimeError(f'{label} trace rc={r0.returncode}\n{r0.stderr[-8000:]}')
  data=json.loads(file.read_text())
  summary={item['name'].removeprefix('Total '):item['dur'] for item in data['traceEvents'] if item.get('name','').startswith('Total ')}
  samples[label].append(summary)
  obj.unlink()
for label,traces in samples.items():
 results[label]={'reps_us':traces,'medians_us':{k:statistics.median(t.get(k,0) for t in traces) for k in sorted(set().union(*traces))}}
(out/f'{dataset}-time-trace.json').write_text(json.dumps(dict(suite=dataset,id=row['id'],path=row['source_tu'] if 'source_tu' in row else row['source'],sha256=row['sha256'],argv=commands,results=results),indent=2)+'\n')
print(row['id'],{k:{x:s['medians_us'].get(x) for x in ('ExecuteCompiler','Frontend','Backend','Optimizer','CodeGenPasses','ParseClass','InstantiateClass')} for k,s in results.items()},flush=True)
