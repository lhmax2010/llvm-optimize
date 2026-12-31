# suite.sh: existing tests of every directory the nine patches affect, 14.2.0 headers+tests vs. full l1 series headers+tests
cd "$(dirname "$0")/.."; mkdir -p work/log
all="21_strings/basic_string 23_containers/deque 23_containers/unordered_map 23_containers/unordered_multimap 23_containers/unordered_set 23_containers/unordered_multiset 23_containers/map 23_containers/multimap 23_containers/list 23_containers/forward_list 23_containers/vector 20_util/specialized_algorithms"
old="21_strings/basic_string 23_containers/deque 23_containers/unordered_map 23_containers/unordered_multimap 23_containers/unordered_set 23_containers/unordered_multiset 20_util/specialized_algorithms"
for st in 17 23 11 98; do case $st in 17|23) l=$all;; *) l=$old;; esac
for d in $l; do for h in base s25; do o=work/log/suite-$h-$st-$(echo $d | tr / _).txt
grep -q 'tests from' $o 2>/dev/null && continue
while [ -f ../../../tools/bolt/results/task248/TIMING_ACTIVE ]; do sleep 20; done
python3 -I tests/run.py $h $h $st $d > $o 2>&1; done; done; done; echo finished > work/log/suite.done
