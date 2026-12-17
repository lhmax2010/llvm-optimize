"""Paired CPU timing with fixed P-core affinity and a common private loader."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
import argparse,hashlib,json,math,os,random,resource,shutil,statistics,subprocess,time

root=Path.cwd()
prior=Path('../../task229').resolve()
reference=json.loads((prior/'report/tools/bolt/results/task229/manifest.json').read_text())
common=prior/'local/compilers/B3'
loader=common/'lib64/ld-linux-x86-64.so.2'
runtime=':'.join(str(common/k) for k in ('lib64','usr/lib64'))
bench={
 'G':root/'bin-G/clang',
 'T0':prior/'local/compilers/B0/usr/bin/clang-22',
 'T1':prior/'local/compilers/B1/usr/bin/clang-22',
 'T3':Path('../../task233/local/base/tizen-base-dev_20261214.053025/elf/x86_64-clang').resolve(),
}
bench['T3M']=bench['T3']
mimalloc=next(root.glob('mimalloc/usr/lib/*/libmimalloc.so.2.1'))
parser=argparse.ArgumentParser()
parser.add_argument('suite',choices=['chromium','tizen','heavy'])
parser.add_argument('--modes',nargs='+',default=['single','multi'],choices=['single','multi'])
parser.add_argument('--variants',nargs='+',default=['G','T0','T1','T3'],choices=list(bench))
parser.add_argument('--pilot',action='store_true')
parser.add_argument('--multi-cpus',nargs='+',type=int,default=[1,2,3,4])
args=parser.parse_args()
result=Path('../report/tools/bolt/results/task237')/args.suite/('-'.join(args.variants)+('-pilot' if args.pilot else ''))
result.mkdir(parents=True,exist_ok=True)
scratch=root/'bench-scratch'; scratch.mkdir(exist_ok=True)

# Each batch is an atomic checkpoint with a fixed compiler and core set.
def load_inputs(mode):
 if args.suite=='tizen':
  return reference['inputs' if mode=='multi' else 'single_inputs']
 return json.loads((root/f'{args.suite}-inputs.json').read_text())
def resolve_flags(flags):
 result=[]
 for flag in flags:
  if flag=='--warning-suppression-mappings=../build/config/warning_suppression.txt':
   flag=f"--warning-suppression-mappings={root/'chromium/build/config/warning_suppression.txt'}"
  elif flag=='--sysroot=../../../../../../':
   flag=f"--sysroot={root/'sysroot'}"
  result.append(flag)
 return result
def sample(cpus):
 return {str(n):{k:((f.read_text().strip()) if f.exists() else None)
                   for k,f in ((k,Path(f'/sys/devices/system/cpu/cpu{n}/cpufreq')/k)
                               for k in ('scaling_governor','scaling_cur_freq'))} for n in cpus}
def compile_one(tu,cpu,compiler):
 path=Path(tu['path'])
 tmp=scratch/f'cpu{cpu}.o'
 err=scratch/f'cpu{cpu}.err'
 tmp.unlink(missing_ok=True)
 lang='c++-cpp-output' if tu['language']=='c++' else 'cpp-output'
 argv=['taskset','-c',str(cpu),str(loader),'--inhibit-cache','--library-path',runtime,
       str(bench[compiler]),'--no-default-config',*resolve_flags(tu['flags']),'-x',lang,'-c',str(path),'-o',str(tmp)]
 env={k:v for k,v in os.environ.items() if k not in ('LD_LIBRARY_PATH','LD_PRELOAD')}
 env['LC_ALL']='C'
 if compiler=='T3M':env['LD_PRELOAD']=str(mimalloc)
 start=time.monotonic()
 with err.open('wb') as fd:
  pid=os.posix_spawnp(argv[0],argv,env,file_actions=[(os.POSIX_SPAWN_DUP2,fd.fileno(),2)])
  _,status,usage=os.wait4(pid,0)
 wall=time.monotonic()-start
 code=os.waitstatus_to_exitcode(status)
 if code or not tmp.is_file():
  raise RuntimeError(f"{compiler} {tu['id']} rc={code}\n{err.read_text(errors='replace')[-5000:]}")
 tmp.unlink()
 err.unlink(missing_ok=True)
 return dict(tu=tu['id'],compiler=compiler,cpu=cpu,wall_s=wall,user_s=usage.ru_utime,sys_s=usage.ru_stime,cpu_s=usage.ru_utime+usage.ru_stime,rss_kib=usage.ru_maxrss,minor_faults=usage.ru_minflt,major_faults=usage.ru_majflt,
             voluntary_context_switches=usage.ru_nvcsw,involuntary_context_switches=usage.ru_nivcsw)
def run_lane(rows,cpu,compiler):return [compile_one(row,cpu,compiler) for row in rows]
def summarize(rows,mode):
 entries=defaultdict(dict)
 for row in rows:
  if row['round']>=0:entries[row['tu'],row['compiler']][row['round']]=row['cpu_s']
 order=args.variants
 reference_name=order[0]
 cpu_summary={}
 for v in order:
  a=[r for r in rows if r['compiler']==v and r['round']>=0]
  totals=defaultdict(float)
  for r in a:totals[r['round']]+=r['cpu_s']
  cpu_summary[v]={'round_cpu_s':dict(totals),'median_cpu_s':statistics.median(totals.values()),'max_rss_kib':max(r['rss_kib'] for r in a)}
 comparisons=[(v,reference_name) for v in order[1:]]
 if set(("T3","T1"))<=set(order):
  comparisons.append(("T3","T1"))
 for v,reference_name in comparisons:
  pairs={}
  for (tu,c),observed in entries.items():
   if c!=v:continue
   other=entries[tu,reference_name]
   ratios=[observed[k]/d for k,d in other.items() if d>0 and observed[k]>0]
   if ratios:pairs[tu]=statistics.median(ratios)
  ar=[math.log(x) for x in pairs.values()]
  rng=random.Random(f'{mode}-{v}-{reference_name}-237')
  boots=sorted(math.exp(statistics.mean(rng.choices(ar,k=len(ar)))) for _ in range(10000))
  cpu_summary[v]['vs_'+reference_name]=dict(n=len(ar),geomean=math.exp(statistics.mean(ar)),ci95=[boots[249],boots[9749]],tu_medians=pairs)
 return cpu_summary
for mode in args.modes:
 items=load_inputs(mode)
 for row in items:
  with Path(row['path']).open('rb') as stream:
   assert hashlib.file_digest(stream,'sha256').hexdigest()==row['sha256'],row
 cpus=[1] if mode=='single' else args.multi_cpus
 n=1 if args.pilot else 5 if mode=='single' else 10
 dest=result/mode;dest.mkdir(exist_ok=True)
 raw=[];batches=[]
 for rnd in range(-1,n):
  i=rnd%len(args.variants)
  order=args.variants[i:]+args.variants[:i]
  for v in order:
   done=dest/f'{rnd}-{v}.json'
   if done.exists():
    x=json.loads(done.read_text())
    if set(cpus)!={row['cpu'] for row in x['rows']}:
     raise RuntimeError(f'Existing result uses different affinity: {done}')
    raw.extend(x['rows']);batches.append(x['batch']);continue
   if shutil.disk_usage(root).free<42_949_672_960:
    raise RuntimeError('Shared disk guard, last completed benchmark batch is preserved')
   start=time.monotonic();env0=sample(cpus);load0=os.getloadavg()
   with ThreadPoolExecutor(max_workers=len(cpus)) as pool:
    futures=[pool.submit(run_lane,items[j::len(cpus)],c,v) for j,c in enumerate(cpus)]
    rs=[r for f in futures for r in f.result()]
   for r in rs:r['round']=rnd
   bat=dict(round=rnd,compiler=v,wall_s=time.monotonic()-start,governor_start=env0,governor_end=sample(cpus),loadavg_start=load0,loadavg_end=os.getloadavg())
   temp=done.with_suffix('.partial')
   temp.write_text(json.dumps(dict(rows=rs,batch=bat),indent=2)+'\n');temp.replace(done)
   raw.extend(rs);batches.append(bat)
   print(args.suite,mode,rnd,v,round(bat['wall_s'],2),flush=True)
 stat=summarize(raw,mode)
 for v in args.variants:
  stat[v]['wall_rounds_s']=[b['wall_s'] for b in batches if b['compiler']==v and b['round']>=0]
  stat[v]['median_wall_s']=statistics.median(stat[v]['wall_rounds_s'])
 (dest/'summary.json').write_text(json.dumps(stat,indent=2)+'\n')
 print({v:{k:({a:x for a,x in y.items() if a!='tu_medians'} if isinstance(y,dict) else y)
              for k,y in stat[v].items() if k.startswith(('median_','max_rss','vs_'))}
        for v in stat},flush=True)
