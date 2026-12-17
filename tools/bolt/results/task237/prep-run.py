from pathlib import Path
import os,shutil,signal,subprocess,time,sys
root=Path.cwd()
deadline=int((root/'prep-start.epoch').read_text())+21600
# Physical free-space samples protect other workspace users. Allocated task
# bytes are checked directly to keep the absolute cap independent of them.
def guard():
 free=shutil.disk_usage(root).free
 items=[p for p in root.iterdir() if p.name!='chromium']
 items.extend((root/'chromium').glob('out.*'))
 sizes=subprocess.check_output(['du','-scx','--block-size=1',*items],text=True)
 # Git's 4 KiB per-file estimate plus a conservative directory allowance.
 own=25_551_201_280+int(sizes.splitlines()[-1].split()[0])
 if own>=60_000_000_000 or free<42_949_672_960 or time.time()>=deadline:
  raise RuntimeError(f'Preparation cap reached, task_bytes={own} available={free}')
 with (root/'prep-resources.tsv').open('a') as f:
  print(int(time.time()),own,free,sep='\t',file=f)
guard()
proc=subprocess.Popen(sys.argv[1:],start_new_session=True)
try:
 while proc.poll() is None:
  try:proc.wait(timeout=90)
  except subprocess.TimeoutExpired:guard()
 guard()
 sys.exit(proc.wait())
except BaseException:
 if proc.poll() is None:
  os.killpg(proc.pid,signal.SIGTERM)
  try:proc.wait(timeout=5)
  except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
 raise
