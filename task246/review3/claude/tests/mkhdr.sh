# mkhdr.sh <srctree> <outdir>: assemble an installed-style include dir from a libstdc++ source tree
set -e; V=$1/libstdc++-v3; O=$2; rm -rf $O; mkdir -p $O/{bits,ext,debug,backward,parallel,pstl,experimental/bits,tr1,tr2,decimal,profile}
cp $V/include/std/* $O/; for d in bits ext debug backward parallel pstl experimental tr1 tr2 decimal; do cp -r $V/include/$d/. $O/$d/; done
for f in $V/include/c_global/*; do cp $f $O/; done; for f in complex fenv math stdatomic stdlib tgmath stdbit stdckdint; do cp $V/include/c_compatibility/$f.h $O/ 2>/dev/null || true; done
cp $V/libsupc++/{compare,cxxabi.h,exception,initializer_list,new,typeinfo} $O/; cp $V/libsupc++/{atomic_lockfree_defines,cxxabi_forced,exception_defines,exception_ptr,hash_bytes,nested_exception,exception}.h $O/bits/
cp $V/libsupc++/cxxabi_init_exception.h $O/bits/ 2>/dev/null || true
: ${G14:?usr/ of the unpacked GCC 14.2.0 packages}
python3 -I $(dirname "$0")/cfg.py $V/include/bits/c++config $G14/include/x86_64-linux-gnu/c++/14/bits/c++config.h $O/bits/c++config.h
rm -f $O/bits/c++config
sed -i 's/^#undef _GLIBCXX_VERBOSE_ASSERT/#define _GLIBCXX_VERBOSE_ASSERT 1/; s/^#define _GLIBCXX_EXTERN_TEMPLATE -1/# define _GLIBCXX_EXTERN_TEMPLATE 1/' $O/bits/c++config.h
mkdir -p $O/first; cp $O/stdatomic.h $O/first/  # must be found before the compiler's own <stdatomic.h>
