#!/bin/bash
set -eu
r=report/tools/bolt/results/task246/r-codex
function check(){
 local v=point$1 std=$2
 shift 2
 echo "== $v $std $*"
 bash $r/box g++ -std=c++$std -nostdinc++ -isystem $v -isystem $v/x86_64-tizen-linux-gnu -isystem $v/backward -no-pie -fsanitize=address "$@" -o point
 bash $r/box ./point
 echo rc=0
}
check 1 11 /src/hash.cc
check 1 23 /src/hash.cc -D_GLIBCXX_DEBUG
check 2 98 /src/fill.cc
check 3 11 /src/deque.cc
check 3 23 /src/deque.cc
check 4 17 /src/live.cc
check 4 20 /src/live.cc
for std in 20 23 26;do
 echo "== point5 $std"
 bash $r/box g++ -std=c++$std -nostdinc++ -isystem point5 -isystem point5/x86_64-tizen-linux-gnu -isystem point5/backward -Wpedantic -fsyntax-only /suite/std/ranges/diagnostic-scope.cc
 echo rc=0
done
