"""Try the unchanged 245 runner first. Never pool diagnostic and qualified batches."""
from timing import *
from shared import Path, run, now
import os,subprocess as sp,time
def policy(cpu):
 base=Path(f'/sys/devices/system/cpu/cpu{cpu}/cpufreq')
 return {k:(base/k).read_text().strip() for k in ('scaling_governor','energy_performance_preference','scaling_driver')}
def main(args):
 full_run=args[0]=='full'
 phase=245 if full_run else int(args[0])
 prefix='full-'+args[2] if full_run else '-'.join(args[1:])
 cpus=list(range(1,1+int(args[3]))) if full_run else list(range(1,8)) if args[1]=='tizen177' else [1]
 strict=all(policy(c)['scaling_governor']=='performance' for c in cpus)
 diag=os.getenv('EPP247')=='1'
 if not strict and not diag:
  setup(phase)
  bench.noise_wait=defer_calibration
  try:bench.admit_benchmark(cpus,prefix+'-strict')
  except CalibrationDeferred:pass
  else:raise RuntimeError('Governor changed during admission, restart for a consistent run')
  print('Strict 245 performance governor unavailable. Trying separately identified EPP diagnostic.',flush=True)
  return sp.run(['powerprofilesctl','launch','-p','performance','-r','247 paired benchmark','--','env','EPP247=1',sys.executable,'-B','-u',__file__,*args]).returncode
 if diag:
  phases[phase]=phases[phase]/'epp-diagnostic'
  sample=bench.sample
  def current(cpus):
   rec=sample(cpus)
   for cpu in cpus:rec['cpus'][cpu].update(policy(cpu))
   return rec
  def quiet(cpus,before,after,busy_before,busy_after):
   return max(*busy_before.values(),*busy_after.values())<=.10 and all(
    state['cpus'][cpu]['scaling_governor']=='powersave' and
    state['cpus'][cpu]['energy_performance_preference']=='performance'
    for cpu in cpus for state in (before,after))
  bench.sample=current
  bench.quiet=quiet
  original=bench.record_round
  def record(prefix,rnd,decision,batches):
   original(prefix,rnd,dict(**{k:v for k,v in decision.items() if k!='controlled'},controlled=False,paired_noise_pass=decision['controlled'],governor_exception='powersave/EPP performance'),batches)
  bench.record_round=record
  if any(policy(cpu)['energy_performance_preference']!='performance' for cpu in cpus):raise RuntimeError('EPP performance hold unavailable')
 save(phases[phase]/(prefix+'-admission.json'),dict(at=now(),cpus={cpu:policy(cpu) for cpu in cpus},diagnostic_only=diag,argv=args))
 if full_run:
  import full
  return full.build(*args[1:])
 bench.noise_wait=defer_calibration
 try:measured(phase,args[1],args[2:])
 except CalibrationDeferred:return 75
 summary=phases[phase]/prefix/'summary.json'
 save(summary,dict(**load(summary),diagnostic_only=diag,strict_governor=not diag))
if __name__=='__main__':sys.exit(worker(main,sys.argv[1:]))
