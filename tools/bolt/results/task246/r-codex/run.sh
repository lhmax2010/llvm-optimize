#!/bin/bash
set -eu
r=report/tools/bolt/results/task246/r-codex
for v in base s0 s1;do
 for pair in hash:17 fill:98 deque:11 deque:23;do
 for debug in normal debug;do
 [[ $v == base && $debug == debug ]] && continue
 f=${pair%:*};std=${pair#*:}
 flags=()
 if [[ $debug == debug ]];then flags+=(-D_GLIBCXX_DEBUG);fi
 echo "=== $v $pair $debug"
 rc=0
 bash $r/box g++ -std=c++$std -nostdinc++ -isystem $v -isystem $v/x86_64-tizen-linux-gnu -isystem $v/backward -no-pie -fsanitize=address -g1 "${flags[@]}" /src/$f.cc -o probe && bash $r/box ./probe || rc=$?
 echo "rc=$rc"
 done
 done
done
