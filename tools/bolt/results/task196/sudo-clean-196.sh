#!/usr/bin/bash
set -euo pipefail
W=/home/linhao/Toolchain/development/llvm-optimize
B=/home/linhao/Toolchain/development/llvm-optimize-bolt
paths=(
  /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run/G1/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0
  /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0
  /home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0
  /home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0
  /home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0
  /home/linhao/Toolchain/development/llvm-optimize/temp/night-20261105/toolchain/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0
  /home/linhao/Toolchain/development/llvm-optimize/temp/rebase-359934-20261111-r6/basedev/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0
  /home/linhao/Toolchain/development/llvm-optimize/temp/rebase-359934-20261111-r6/toolchain/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0
)
mounts=$(/usr/bin/findmnt -rn --raw -o TARGET)
checked=()
for path in "${paths[@]}"; do
  [[ -e "$path" ]] || continue
  resolved=$(/usr/bin/realpath -e -- "$path") || continue
  case "$resolved" in "$W/"*|"$B/"*) ;; *) printf "Skipped outside workspace: %s\n" "$path" >&2; continue ;; esac
  [[ "$resolved" == "$path" && ! -L "$path" ]] || { printf "Skipped changed path: %s\n" "$path" >&2; continue; }
  while IFS= read -r mount; do
    if [[ "$mount" == "$resolved" || "$mount" == "$resolved/"* ]]; then
      printf "Mounted path prevents cleanup: %s\n" "$mount" >&2; exit 1
    fi
  done <<< "$mounts"
  checked+=("$resolved")
done
for path in "${checked[@]}"; do /usr/bin/rm -rf --one-file-system -- "$path"; done
/usr/bin/df -h /home
