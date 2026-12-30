from acquire import OUT,DATA
from pathlib import Path
import datetime,os,sys,json,shutil
p=OUT/'state.json';s=json.loads(p.read_text())
s['heartbeat']=datetime.datetime.now(datetime.timezone.utc).isoformat()
v=s.setdefault('246h',{})
v.update(heartbeat=s['heartbeat'],status=sys.argv[1],free_bytes=shutil.disk_usage(DATA).free,runtest=shutil.which('runtest') or 'MISSING',steps=(DATA.parent/'gccbuild/status').read_text().splitlines())
s['246g2']['status']='v2 exported and verified on E3. Partial release suite compatibility. Full acceptance UNVERIFIED.'
if sys.argv[1]=='L2F tested':
 a=json.loads((OUT/'h-comparison.json').read_text())
 v.update(trees={k:dict(tests=x['tests'],new_failures=len(x['new_failures']),direct_abi_exit=x['abi']['compare'],export_names_added=len(x['deltas']['exports']['added']),export_names_removed=len(x['deltas']['exports']['removed'])) for k,x in a.items()},full_testsuite='UNVERIFIED',full_QB='UNVERIFIED',report='docs/bolt/246h_real_build_check.md')
 s['246g2'].update(report='docs/bolt/246g2_backports.md',full_acceptance='UNVERIFIED',patches=dict(l1=29,l2=77))
p.write_text(json.dumps(s,indent=2,ensure_ascii=False)+'\n')
