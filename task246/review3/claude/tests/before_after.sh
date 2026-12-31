# before_after.sh PATCHNO PREV STDS [flags]: run the tests a patch touches, from its own tree, against headers before/after it
cd "$(dirname "$0")/.."; n=$1; prev=$2; st=$3; shift 3
fs=$(grep -hoP '^diff --git a/libstdc\+\+-v3/testsuite/\K\S+\.cc' libstdcxx-range-backport-fixes/l1/00$n-*)
for h in $prev s$n; do timeout 115 python3 -I tests/run.py $h s$n $st $fs "$@"; done
