from acquire import OUT,DATA
from pathlib import Path
import datetime,os,sys,json,shutil
p=OUT/'state.json';s=json.loads(p.read_text())
s['heartbeat']=datetime.datetime.now(datetime.timezone.utc).isoformat()
v=s.setdefault('246h',{})
v.update(heartbeat=s['heartbeat'],status=sys.argv[1],free_bytes=shutil.disk_usage(DATA).free,runtest=shutil.which('runtest') or 'MISSING',steps=(DATA.parent/'gccbuild/status').read_text().splitlines())
s['246g2']['status']='v2 exported and verified on E3. Partial release suite compatibility. Full acceptance UNVERIFIED.'
p.write_text(json.dumps(s,indent=2,ensure_ascii=False)+'\n')
