#!/bin/bash
set -eu
ulimit -c 0
r=report/tools/bolt/results/task246/r-codex
function one(){
 local mode=$1 std=$2 rc=0
 shift 2
 echo "== $v $std $mode $*"
 local flags=()
 if [[ "$mode" == run ]];then flags+=(-o test);else flags+=(-fsyntax-only);fi
 bash $r/box g++ -nostdinc++ -isystem $v -isystem $v/x86_64-tizen-linux-gnu -isystem $v/backward -I/suite/util -std=c++$std -fmax-errors=2 -ftemplate-backtrace-limit=2 "${flags[@]}" "$@" || rc=$?
 if [[ $mode == run && $rc == 0 ]];then bash $r/box ./test || rc=$?;fi
 echo "rc=$rc"
}
for v in base s0 s1 cand;do
 one compile 17 /src/socket.cc
 one compile 17 /src/diag.cc
 one compile 23 /suite/25_algorithms/sort/118209.cc
 if [[ $v == s1 || $v == cand ]];then
  for m in unordered_map unordered_multimap;do
   one compile 17 /suite/23_containers/$m/cons/deduction.cc
   one compile 20 /suite/23_containers/$m/cons/deduction.cc
  done
  one run 23 /src/flat.cc
  one run 23 /src/flat.cc -DRESERVE
  one run 23 /src/flat.cc -DMOVEONLY
  one run 23 /src/alg.cc
  one run 23 /src/alg.cc -D_GLIBCXX_DEBUG
  for t in int char16_t wchar_t;do one compile 23 /src/stride.cc -DSTRIDE=$t;done
 fi
done
for std in 20 23 26; do
 one compile $std -Wall -Wextra -Wpedantic -Wsystem-headers -x c++ - <<<'#include <bits/ranges_base.h>
__int128 user_code;'
done
one run 23 vector-int.cc
one run 23 vector-bool.cc
