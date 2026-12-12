#!/usr/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ ${4:-} == --deps ]]; then exit 98; fi
unit="llvm-opt-task230-pkg-$1-${2,,}-$3"
cpus=1-7
if [[ ${4:-} == --preflight ]]; then
    unit="$unit-preflight"
    cpus=8-19
fi
limit=$(python3 -B - <<'PY'
from pathlib import Path
import os,time,shutil
G=1<<30
while True:
    mem=int(next(line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines()
                  if line.startswith('MemAvailable:')))*1024
    page=os.sysconf('SC_PAGE_SIZE')
    free=shutil.disk_usage('.').free
    cap=min(mem-8*G,20*G)//page*page
    if cap >= 10*G and free >= 50*G:
        print(cap)
        break
    report=Path('../report/tools/bolt/results/task230/package-resource-wait.tsv')
    with report.open('a') as stream:
        print(time.strftime('%Y-%m-%dT%H:%M:%S%z'),mem,free,cap,'waiting 600s',sep='\t',file=stream)
    time.sleep(600)
PY
)
exec systemd-run --user --wait --pipe --collect --unit="$unit" \
    -p "MemoryMax=$limit" -p MemorySwapMax=0 -p CPUQuota=800% -p CPUWeight=50 -p Nice=10 \
    -p IOSchedulingClass=idle -p KillMode=control-group -p OOMPolicy=stop -p "AllowedCPUs=$cpus" \
    --setenv="TASK230_UNIT=$unit.service" --working-directory="$PWD" \
    /usr/bin/taskset -c "$cpus" /usr/bin/python3 -B "$PWD/package-worker.py" "$@"
