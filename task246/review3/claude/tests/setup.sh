# setup.sh GCC_GIT_DIR : recreate work/ (header trees base, s00..s25 = state after each l1 patch) next to this directory.
# GCC_GIT_DIR must contain 0d24f8c06f5 and 49c5060508c; it is only read.  Needs G14 = usr/ of unpacked GCC 14.2.0 packages
# (compiler + configured c++config.h) and work/lib/libtest-{n,cow}.a = testsuite/util/testsuite_{hooks,allocator,character}.cc
# compiled for the new / old string ABI.
set -e; export GIT_DIR=$1; cd "$(dirname "$0")/.."; W=$PWD/work; mkdir -p $W/{t,hdr,obj,bin,log,tmp,lib}
export GIT_ALTERNATE_OBJECT_DIRECTORIES=$GIT_DIR/objects GIT_OBJECT_DIRECTORY=$W/obj GIT_INDEX_FILE=$W/index
x(){ mkdir -p $W/t/$1; git archive $2 libstdc++-v3/include libstdc++-v3/libsupc++ libstdc++-v3/testsuite | tar x -C $W/t/$1; bash tests/mkhdr.sh $W/t/$1 $W/hdr/$1; }
x base 49c5060508c; x s00 0d24f8c06f5; git read-tree 0d24f8c06f5
for p in libstdcxx-range-backport-fixes/l1/0*.patch; do n=$(basename $p | cut -c3-4); git apply --cached --whitespace=nowarn $p; t=$(git write-tree); echo "$n $t"; x s$n $t; done
