#!/bin/bash
set -eu
r=report/tools/bolt/results/task246/r-codex
w=r-codex-work
function probe(){
 local v=$1 std=$2
 shift 2
 echo "== $v $std $*"
 local rc=0
 data/S0/root/usr/bin/g++ --sysroot="$PWD/data/S0/root" -std=c++$std -nostdinc++ -isystem "$w/$v" -isystem "$w/$v/x86_64-tizen-linux-gnu" -isystem "$w/$v/backward" -fmax-errors=2 -fsyntax-only "$@" || rc=$?
 echo "rc=$rc"
}
for std in 17 20; do
 for v in base s0 s1;do
 echo "== CTAD $std $v"
 bash $r/box g++ -std=c++$std -nostdinc++ -isystem $v -isystem $v/x86_64-tizen-linux-gnu -isystem $v/backward /src/map.cc -o m
 bash $r/box ./m
 probe $v $std $r/map.cc -DOLDALLOC
 probe $v $std $r/map.cc -DREAL
 done
done
for v in base s0 s1;do probe $v 17 $r/diag.cc; done
for std in 20 23 26; do
 for v in stagepre5 s1;do
 probe $v $std -Wall -Wextra -Wpedantic -Wsystem-headers -x c++ - <<<'#include <bits/ranges_base.h>
__int128 user_code;'
 done
done
for type in int char16_t wchar_t; do
 probe s1 23 $r/stride.cc -DSTRIDE=$type
done
probe s1 23 $r/stride.cc -DSTRIDE=char16_t -DINDEX=int
probe s1 23 $r/stride.cc -DSTRIDE=char16_t -D_GLIBCXX_DEBUG
