# suite_cmp.sh: failures present with the l1 series but not with 14.2.0
cd "$(dirname "$0")/../work/log"; for st in 98 11 17 23; do
echo "c++$st: $(cat suite-base-$st-*.txt | grep -c ^FAIL) failures with 14.2.0, $(cat suite-s25-$st-*.txt | grep -c ^FAIL) with l1; pass $(cat suite-base-$st-*.txt | grep -oP "'PASS': \K\d+" | paste -sd+ | bc) -> $(cat suite-s25-$st-*.txt | grep -oP "'PASS': \K\d+" | paste -sd+ | bc)"
comm -13 <(cat suite-base-$st-*.txt | grep ^FAIL | cut -d'|' -f1 | sort) <(cat suite-s25-$st-*.txt | grep ^FAIL | cut -d'|' -f1 | sort) | sed 's/^/   NEW /'; done
