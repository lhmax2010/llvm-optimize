#!/usr/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
mode=t-b0
if [[ " $* " == *" --only-bolt "* ]]; then mode=t-b1; fi
limit=$(python3 -B build-toolchain.py --admit "$@")
exec systemd-run --user --wait --pipe --collect --unit=llvm-opt-task230-"$mode" \
    -p "MemoryMax=$limit" -p MemorySwapMax=0 -p CPUQuota=800% -p CPUWeight=50 -p Nice=10 \
    -p IOSchedulingClass=idle -p KillMode=control-group -p OOMPolicy=stop --working-directory="$PWD" \
    /usr/bin/python3 -B "$PWD/build-toolchain.py" "$@"
