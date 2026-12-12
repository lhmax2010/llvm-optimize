from datetime import datetime
import json
import subprocess as sp
import time
from zoneinfo import ZoneInfo
from repository import local

out=local.parent/'report/tools/bolt/results/task230'
unit='llvm-opt-task230-t-b0.service'
def active():
    return sp.run(['systemctl','--user','is-active','--quiet',unit]).returncode==0
while active():
    time.sleep(30)
status=json.loads((out/'T-B0-state.json').read_text())
print(datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(),status['state'],flush=True)
if status['state']!='built':
    raise SystemExit('T-B0 did not finish. Keep the existing build checkpoint.')
