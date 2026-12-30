from shared import *
from chromium_validity import LINKS,validate_result,validate_steps
import gzip, tempfile
directory=phases[245]/'epp-diagnostic'
name='full-clean247-G'
d=load(directory/(name+'.json'))
assert d['status']==d['validity']=='PASS'
assert sha(d['raw_log'])==d['log_sha256']
folder=Path(d['retained'])
log=folder/'ninja_log'
assert sha(log)==d['ninja_log_sha256']
txt=(directory/(name+'-ninja-timing.txt')).read_text()
with tempfile.TemporaryDirectory(dir=work) as tmp:
 out=Path(tmp)
 (out/'.ninja_log').symlink_to(log)
 verified={}
 for k in LINKS:
  file=folder/k
  assert sha(file)==d['links'][k]['sha256'] and file.stat().st_size==d['links'][k]['bytes']>0
  (out/k).symlink_to(file)
  elf=run("readelf","-hW",file,text=True,capture_output=True).stdout
  verified[k]=[x.strip() for x in elf.splitlines() if 'Class:' in x or 'Machine:' in x or 'Type:' in x]
 result=validate_result(txt,out)
 assert result==d['totals']
 invalid={}
 for k in LINKS:
  (out/k).unlink()
  try:validate_result(txt,out)
  except ValueError as exc:invalid[k]=str(exc)
  else:raise AssertionError(k)
  (out/k).symlink_to(folder/k)
 for n in [4,40157,41797]:
  try:validate_steps(n)
  except ValueError:pass
  else:raise AssertionError(n)
 for n in [40158,40977,41796]:validate_steps(n)
save(directory/(name+'-independent-check.json'),dict(status='PASS',links=verified,missing_link_negative_tests=invalid,totals=result,checksums='match',boundaries=[40158,41796]))
with log.open('rb') as src,gzip.open(directory/(name+'-ninja_log.gz'),'wb',compresslevel=3) as dest:shutil.copyfileobj(src,dest)
