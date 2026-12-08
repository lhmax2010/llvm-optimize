import json
from pathlib import Path
import re
import test_pgo_review as r

w=r.HERE.parents[1]
raw=next((w/'archive/task160/run/G-profiles').glob('pgo-build-*/compdb-0.txt'))
rows=json.loads(raw.read_text())
profile={match for row in rows for match in re.findall(r'-fprofile-instr-use="([^"]+)"',row["command"])}
assert len(profile)==1,profile
report=r.h.scan_pgo_commands(rows,profile.pop())
print(json.dumps(report,indent=2))
assert not report['violations'] and report['profile_use'] and report['runtime_compile']
