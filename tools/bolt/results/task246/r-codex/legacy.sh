#!/bin/bash
set -eu
r=report/tools/bolt/results/task246/r-codex
for v in s0 s1 cand;do
 for mode in NORMAL _GLIBCXX_DEBUG; do
 echo "== $v $mode"
 bash $r/box g++ -std=c++98 -nostdinc++ -isystem $v -isystem $v/x86_64-tizen-linux-gnu -isystem $v/backward -no-pie -fsanitize=address -D$mode /src/legacy.cc -o legacy
 bash $r/box ./legacy
 echo rc=0
 done
done
