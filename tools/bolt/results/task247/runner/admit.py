import sys,time,os,subprocess as sp,re,math
from shared import *
out=phases[244].parent
def record(name,row):
 with (out/name).open('a') as f: print(json.dumps(row),file=f)
peaks={}
for line in (t240.parent/'report/tools/bolt/results/task240/resources.jsonl').open():
 r=json.loads(line); m=re.search(r'MemoryPeak=(\d+)',r['systemd'])
 k=r['unit'].split('task240-')[-1].rsplit('-',1)[0]
 if m: peaks[k]=max(peaks.get(k,0),int(m[1]))
if __name__=='__main__':
 phase=sys.argv[1]
 kind={'corpus':'chromium-training','chromium':'chromium-single','diag':'tizen177','full':'chromium-training'}.get(phase,phase)
 floor,space={'corpus':(6,56),'g1':(14,4),'g2-g3':(8,10),'g4-g5':(14,34),'g6-g7':(17,14),'full':(16,88)}.get(phase,(6,4))
 while True:
  sample=host()
  cap=sample['memory_max']
  jobs=6 if cap>=16*gib else 4 if cap>=14*gib else 2
  peak=max(peaks[kind],chromium_job_memory*jobs if phase=='full' else 0)
  if (out/'runs.jsonl').is_file():
   for line in (out/'runs.jsonl').read_text().splitlines():
    previous=json.loads(line)
    if previous['unit'].startswith('llvm-opt-task247-'+phase+'-'):
     peak=max(peak,previous['peak_sampled'])
  state=load(out.parent/'task246/state.json')['246l']['status']
  load1=os.getloadavg()[0]
  ok=cap>=max(math.ceil(peak*1.15),floor*gib) and sample['free']>=watchdog+space*gib and (phase=='corpus' or (state=='done' and load1<2))
  unit='llvm-opt-task247-'+phase+'-'+str(int(time.time()))
  record('admissions.jsonl',dict(**sample,unit=unit,load1=load1,l_done=state,peak=peak,source=kind,jobs=jobs,admitted=ok))
  if ok: break
  time.sleep(900)
 cmd=['systemd-run','--user','--unit='+unit,'--wait','--pipe','--working-directory='+str(work),'--setenv=PYTHONDONTWRITEBYTECODE=1','--setenv=TMPDIR='+os.environ['TMPDIR'],'-p','MemoryMax='+str(cap),'-p','MemorySwapMax=0','-p','Nice=10','-p','IOSchedulingClass=idle','-p','KillMode=control-group','-p','OOMPolicy=stop','python3','-B','-u',*[s.replace('@jobs',str(jobs)) for s in sys.argv[2:]]]
 print(now(),cmd,flush=True)
 p=sp.Popen(cmd)
 seen=0
 while True:
  try: ret=p.wait(timeout=10);break
  except sp.TimeoutExpired: pass
  row=sp.run(['systemctl','--user','show',unit,'-p','MemoryPeak','--value'],capture_output=True,text=True).stdout.strip()
  if row.isdigit():seen=max(int(row),seen)
  if free()<watchdog:sp.run(['systemctl','--user','stop',unit])
 record('runs.jsonl',dict(unit=unit,end=now(),returncode=ret,peak_sampled=seen,args=sys.argv[2:]))
 sys.exit(ret)
