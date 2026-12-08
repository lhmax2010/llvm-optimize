import collections
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import time
from unittest.mock import patch

from test_driver_gate import HERE, W, CLANG, PROFILE, h, load
original = load(HERE/'verify/helper-202.py', 'replay_parser_202')

path = next((W/'archive/task160/run/G-profiles').glob('pgo-build-*/compdb-0.txt'))
data = path.read_bytes()
rows = json.loads(data)
old_build = Path(rows[0]['directory'])
assert all(row['directory'] == str(old_build) for row in rows)
source_root = old_build.parent
touch = [(i,row['output']) for i,row in enumerate(rows,1) if 'KMP_VERSION=1 test-touch-rt/test-touch' in row['command']]
print('GRAPH_OPENMP_TOUCH',json.dumps(touch),flush=True)
mirror = HERE/'verify/graph-mirror'
build = mirror/old_build.name
build.mkdir(parents=True, exist_ok=True)
scratch = mirror/'driver-probe'
scratch.mkdir(exist_ok=True)
original_profile, = {p for row in rows for p in
                     re.findall(r'-fprofile-instr-use="([^"]+)"',row['command'])}
assert {str(Path(row['directory']).resolve()) for row in rows} == {str(old_build)}
allowed = {str(Path(os.path.abspath(build/row['output']))) for row in rows if row['output']}
generated = {value for value in allowed if not os.path.lexists(value)}
counts = collections.Counter()
(build/'CMakeCache.txt').write_text(
    f'CMAKE_C_COMPILER:FILEPATH={CLANG}\nCMAKE_CXX_COMPILER:FILEPATH={CLANG.with_name("clang++")}\n')
external = mirror/'external-libs'
external.mkdir(exist_ok=True)
def relocate_library(match):
    fake = external/Path(match[0]).name
    fake.touch(exist_ok=True)
    return str(fake)

for row in rows:
    old = row['command']
    if not old or not re.search(r'/bin/clang(?:\+\+)?\s', old):
        row['directory'] = str(build)
        continue
    command = old.replace(original_profile, str(PROFILE)).replace(str(source_root), str(mirror))
    command = re.sub(r'(?<!\S)/bin/(clang\+\+|clang)(?=\s)',
                     lambda m: str(CLANG.with_name(m[1])), command)
    command = re.sub(r'(?<!\S)/usr/lib64/lib[\w.+-]+\.(?:so(?:\.[0-9.]+)?|a)(?=\s|$)', relocate_library, command)
    row['command'] = command
    row['directory'] = str(build)
    row['file'] = row['file'].replace(str(source_root), str(mirror))
    start = build
    for segment in original.ninja_segments(command):
        if segment[0] == 'cd' and len(segment) == 2:
            start = Path(os.path.abspath(start/segment[1]))
            if start.is_relative_to(mirror):
                start.mkdir(parents=True, exist_ok=True)
        invocation = original.compiler_invocation(segment)
        if invocation is None:
            continue
        counts['invocations'] += 1
        if row['file']:
            # compdb records link edges once per input. Preserve those rows
            # and all options while replacing missing source contents only.
            file = Path(os.path.abspath(start/row['file']))
            if file.is_relative_to(mirror) and str(file) not in allowed and not file.exists():
                file.parent.mkdir(parents=True, exist_ok=True)
                file.touch()
                counts['mirrored_sources'] += 1

print('GRAPH_SOURCE',path,hashlib.sha256(data).hexdigest(),flush=True)
print('DRIVER',subprocess.check_output([CLANG,'--version'],text=True),flush=True)
print('PROFILE',PROFILE,original_profile,flush=True)
print('GRAPH_REPLAY_SETUP',dict(counts),'external-libraries',sorted(x.name for x in external.iterdir()),'generated',len(generated),'rows',len(rows),flush=True)
checks = time.monotonic()
with patch.object(h,'pgo_tool',side_effect=AssertionError('unexpected Ninja query in saved compdb replay')) as ninja:
    report = h.scan_pgo_commands(rows, PROFILE, checks+120, generated, scratch, build)
print('GRAPH_NINJA_CALLS',ninja.call_count,flush=True)

elapsed = time.monotonic()-checks
print('GRAPH_REPLAY_SECONDS', '%.3f' % elapsed, flush=True)
print('GRAPH_COUNTS',json.dumps({k:v for k,v in report.items() if k!='violations'}),flush=True)
print('GRAPH_VIOLATION_CAUSES',dict(collections.Counter(
    row['reason'][:360] for row in report['violations']).most_common(35)),flush=True)
for item in report['violations'][:25]:
    print('GRAPH_FAILURE',json.dumps({**item,'command':item['command'][:4000]}),flush=True)
assert not report['violations'] and elapsed < 120, (report['violation_count'],elapsed)
assert (report['profile_use'],report['runtime_compile']) == (5357,873), report
