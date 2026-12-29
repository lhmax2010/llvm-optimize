#!/bin/bash
set -eu
r=report/tools/bolt/results/task246/r-codex
for v in base s0 s1;do
 for std in 17 20;do
  echo "== $v $std"
  bash $r/box g++ -std=c++$std -nostdinc++ -isystem $v -isystem $v/x86_64-tizen-linux-gnu -isystem $v/backward /src/live.cc -o live
  bash $r/box ./live
 done
done
