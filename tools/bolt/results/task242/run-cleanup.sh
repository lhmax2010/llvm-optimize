#!/bin/bash
set -uo pipefail
python3 -B cleanup.py execute
rc=$?
if [ "$rc" -ne 0 ]; then
    python3 -B -c 'from cleanup import *; d={"status":"FAIL","at":now(),"after":free(),"reason":"protected data check or cleanup orchestration failed; see cleanup.service.log"}; write(evidence/"completion.json",d); write(local/"complete.json",d)'
fi
python3 -B publish.py
exit "$rc"
