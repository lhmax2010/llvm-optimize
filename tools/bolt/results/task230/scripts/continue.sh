#!/usr/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
out=../report/tools/bolt/results/task230
python3 -B wait-b0.py
if [[ ! -s "$out/T-B0-rpm-audit.json" ]]; then
    systemd-run --user --wait --pipe --collect --unit=llvm-opt-task230-audit-t-b0 \
        -p MemoryMax=5G -p MemorySwapMax=0 -p CPUQuota=400% -p Nice=10 -p IOSchedulingClass=idle \
        --working-directory="$PWD" /usr/bin/python3 -B "$PWD/audit-toolchain.py" T-B0
fi
if [[ ! -s "$out/T-B1-rpm-audit.json" ]]; then
    if [[ ! -f "$out/T-B1-state.json" ]]; then
        printf '%s\n' 'Starting the optional BOLT-only Toolchain control.'
        if ! bash start-toolchain.sh --only-bolt --ignore-old-lldb; then
            printf '%s\n' 'T-B1 did not finish; proceeding with T-B0 and T-B3.'
        fi
    fi
    if [[ -f "$out/T-B1-state.json" ]] && jq -e '.state == "built"' "$out/T-B1-state.json" >/dev/null; then
        if ! systemd-run --user --wait --pipe --collect --unit=llvm-opt-task230-audit-t-b1 \
            -p MemoryMax=5G -p MemorySwapMax=0 -p CPUQuota=400% -p Nice=10 -p IOSchedulingClass=idle \
            --working-directory="$PWD" /usr/bin/python3 -B "$PWD/audit-toolchain.py" T-B1; then
            printf '%s\n' 'T-B1 audit failed; proceeding with T-B0 and T-B3.'
        fi
    fi
fi
for variant in T-B0 T-B1 T-B3; do
    if [[ "$variant" == T-B1 && ! -s "$out/T-B1-rpm-audit.json" ]]; then continue; fi
    if [[ -s "packages/overlays/$variant/images.json" ]]; then continue; fi
    systemd-run --user --wait --pipe --collect --unit="llvm-opt-task230-overlay-${variant,,}" \
        -p MemoryMax=4G -p MemorySwapMax=0 -p CPUQuota=400% -p Nice=10 -p IOSchedulingClass=idle \
        --working-directory="$PWD" /usr/bin/python3 -B "$PWD/overlay.py" "$variant"
done
if [[ ! -s "$out/admission.json" ]]; then
    systemd-run --user --wait --pipe --collect --unit=llvm-opt-task230-calibration \
        -p MemoryMax=6G -p MemorySwapMax=0 -p CPUQuota=400% -p Nice=10 -p IOSchedulingClass=idle \
        -p AllowedCPUs=1-7 --working-directory="$PWD" \
        /usr/bin/taskset -c 1-7 /usr/bin/python3 -B "$PWD/calibrate.py"
fi
/usr/bin/python3 -B "$PWD/run-packages.py"
