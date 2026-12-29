#!/bin/bash
set -eu
r=report/tools/bolt/results/task246/r-codex
for v in base s0 s1 cand;do
 for mode in MULTI UNIQUE;do
  echo "== $v $mode"
  rc=0
  bash $r/box g++ -std=c++17 -nostdinc++ -isystem $v -isystem $v/x86_64-tizen-linux-gnu -isystem $v/backward -no-pie -fsanitize=address -g1 -D$mode /src/rehash.cc -o rehash
  bash $r/box ./rehash || rc=$?
  echo "rc=$rc"
 done
done
