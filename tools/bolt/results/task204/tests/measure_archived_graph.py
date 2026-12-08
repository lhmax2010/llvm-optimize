import json
from pathlib import Path
import time

from test_driver_gate import HERE, h

archive = HERE/'verify/archived-ninja'
build = HERE/'verify/archived-graph-relocated'
logs = HERE/'verify/archived-graph-queries'
for path in (build/'CMakeFiles',logs):
    path.mkdir(parents=True,exist_ok=True)
for item in ('build.ninja','CMakeFiles/rules.ninja'):
    original = (archive/item).read_bytes()
    # Change the original build root and cmake_ninja_workdir aliases together.
    (build/item).write_bytes(original.replace(b'/home/abuild/rpmbuild/BUILD/llvm-22.1.8/build',
                                              str(build).encode()))
metrics = {'ninja_calls':0}
start = time.monotonic()
status = {'ninja_calls':0}
try:
    rows = h.ninja_graph(build,logs,start+120,metrics=metrics)
    status = {'result':'PASS','rows':len(rows)}
except (h.GateError, OSError, ValueError) as error:
    status = {'result':'STOP','error':str(error)}
finally:
    print('ARCHIVED_GRAPH',json.dumps({**status,**metrics,'seconds':round(time.monotonic()-start,3)}),flush=True)
