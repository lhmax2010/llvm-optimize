



































































Name:      llvm
Summary:   The LLVM Project is a collection of modular and reusable compiler and toolchain technologies
Version:   22.1.8
Release:   1
Group:     Development/Toolchain
License:   NCSA
Source0:   llvm-22.1.8.tar.gz
Source1001: llvm.manifest









Source1002: mlgo_inliner_armv7l.tar.gz
Source1003: mlgo_inliner_aarch64.tar.gz
Source1004: mlgo_inliner_x86_64.tar.gz
Source1005: llvm-static-archives-native.py
Source1006: mlgo_regalloc_armv7l.tar.gz
Source1007: mlgo_regalloc_aarch64.tar.gz
Source1008: mlgo_regalloc_x86_64.tar.gz
Source1009: mlgo_runtime_armv7l.tar.gz
Source1010: mlgo_runtime_aarch64.tar.gz
Source1011: mlgo_runtime_x86_64.tar.gz
Source1029: verify-mlgo-inputs.py
Source1030: mlgo-input-checksums.json
Source1200: clang-bolt-v2.fdata.xz
Source1201: clang-bolt-helper.py
Source1202: T-clang.profdata.xz
Source1204: llvm-profiles.manifest
Source1203: T-clang.fdata.xz

BuildRequires: util-linux





















BuildRequires: cmake
BuildRequires: python3
BuildRequires: python3-devel
BuildRequires: patchelf
BuildRequires: binutils-devel
BuildRequires: libxml2-devel

BuildRequires: sed

BuildRequires: ninja

BuildRequires: python3 >= 3.9

BuildRequires: xz elfutils





BuildRequires: clang, llvm, libllvm





Requires: libllvm = 22.1.8-1

Provides: llvm-xray = 22.1.8-1
Obsoletes: llvm-xray < 22.1.8-1
Provides: llvm-prof-tools = 22.1.8-1
Obsoletes: llvm-prof-tools < 22.1.8-1

%description
LLVM is a compiler infrastructure designed for compile-time, link-time, runtime,
and idle-time optimization of programs from arbitrary programming languages.
LLVM is written in C++ and has been developed since 2000 at the University of
Illinois and Apple. It currently supports compilation of C and C++ programs,
using front-ends derived from GCC 4.0.1. A new front-end for the C family of
languages is in development. The compiler infrastructure
includes mirror sets of programming tools as well as libraries with equivalent
functionality.

%package devel
Summary: Libraries and Header Files for LLVM 22.1.8
Requires: llvm = 22.1.8

%description devel
This package contains library and header files needed to develop
new native programs that use the LLVM infrastructure.

%package static-devel
Summary: Static libraries for LLVM
Requires: llvm = 22.1.8

%description static-devel
This package contains static libraries needed to develop new
native programs that use the LLVM infrastructure.

%package -n libllvm
Summary: LLVM shared libraries

%description -n libllvm
Shared libraries for the LLVM compiler infrastructure.

%package -n clang
Summary: Clang 22.1.8 (C Language family frontend for LLVM)
License: NCSA
Requires: llvm = 22.1.8-1
Provides: libclang.so.22.1.8

Provides: clang-analyzer = 22.1.8-1
Obsoletes: clang-analyzer < 22.1.8-1

%description -n clang
A new front-end for the C family of languages is in development.

%package -n clang-devel
Summary: Clang 22.1.8 Development Library
Requires: clang = 22.1.8-1

%description -n clang-devel
This package contains the clang (C language) frontend for LLVM.
(development files)

%package -n lldb
Summary: LLDB
License: NCSA

%description -n lldb
LLDB is a next generation, high-performance debugger. It is built as a set
of reusable components which highly leverage existing libraries in the
larger LLVM Project, such as the Clang expression parser and LLVM
disassembler.

%package -n lldb-devel
Summary: Development header files for LLDB
Requires: lldb = 22.1.8-1

%description -n lldb-devel
The package contains header files for the LLDB debugger.

%package -n compiler-rt
Summary: Compiler runtime libraries

%description -n compiler-rt
Compiler runtime libraries

%package -n libomp
Summary:    OpenMP runtime

%description -n libomp
OpenMP runtime.

%package -n libomp-devel
Summary:    Development files for the OpenMP runtime

%description -n libomp-devel
Development files for the OpenMP runtime.

%package -n python-clang
Summary: Python bindings to parts of the Clang library

%description -n python-clang
Python bindings to parts of the Clang library

%prep
export AR=llvm-ar RANLIB=llvm-ranlib;

%setup -q

mlgo_source_checksums=$(sha256sum "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo_inliner_x86_64.tar.gz" "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo_regalloc_x86_64.tar.gz" "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo_runtime_x86_64.tar.gz") || exit 1 
if [ "$mlgo_source_checksums" != "$(cat mlgo_verify_assets/.archive-sha256 2>/dev/null)" ]; then 
    rm -rf mlgo_verify_assets || exit 1 
    mkdir -p mlgo_verify_assets || exit 1 
    for mlgo_source in "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo_inliner_x86_64.tar.gz" "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo_regalloc_x86_64.tar.gz" "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo_runtime_x86_64.tar.gz"; do 
        tar -C mlgo_verify_assets -xzf "$mlgo_source" || exit 1 
    done 
    printf '%s' "$mlgo_source_checksums" > mlgo_verify_assets/.archive-sha256 || exit 1 
fi

%build
export AR=llvm-ar RANLIB=llvm-ranlib;
export CC=x86_64-tizen-linux-gnu-clang CXX=x86_64-tizen-linux-gnu-clang++;

# Not to build debug info
RELCFLAGS=$(echo $CFLAGS | sed -e 's*\(^\|[[:space:]]\)-g\([[:digit:]]\+\|gdb\|dwarf-[[:digit:]]\)\?* *g')
export CFLAGS=${RELCFLAGS}
RELCXXFLAGS=$(echo $CXXFLAGS | sed -e 's*\(^\|[[:space:]]\)-g\([[:digit:]]\+\|gdb\|dwarf-[[:digit:]]\)\?* *g')
export CXXFLAGS=${RELCXXFLAGS}
RELFFLAGS=$(echo $FFLAGS | sed -e 's*\(^\|[[:space:]]\)-g\([[:digit:]]\+\|gdb\)|dwarf-[[:digit:]]\\?* *g')
export FFLAGS=${RELFFLAGS}

cp /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/llvm.manifest .



TIZEN_LLVM_RELEASE=1
# BEGIN TIZEN_LLVM_FIXED_FLAGS
# The x86_64 policy is the certified Toolchain command (QB 1215143).
# Only architecture and debug-mode options are inherited. Token matching is
# exact: stripping -fstack-protector must never leave a -strong suffix.
# Reviewed Base-Dev options (QB 1214821) that this policy knowingly discards.
TIZEN_LLVM_EXPECTED_DROPPED='-fno-inline-functions -Wl,-z,relro,--as-needed -feliminate-unused-debug-types --param=ssp-buffer-size=4'
tizen_llvm_flags()
{
    tizen_llvm_kind=$1
    tizen_llvm_input=$2
    tizen_llvm_release=$3
    case $tizen_llvm_release in 0|1) ;; *)
        echo "TIZEN_LLVM_FIXED_FLAGS_FAILED invalid TIZEN_LLVM_RELEASE=$tizen_llvm_release" >&2
        return 1 ;;
    esac
    tizen_llvm_debug_sequence=
    TIZEN_LLVM_UNREVIEWED=
    tizen_llvm_arch=
    tizen_llvm_debug_head=
    tizen_llvm_debug_tail=
    TIZEN_LLVM_NORMALIZED=
    TIZEN_LLVM_DROPPED=
    tizen_llvm_ifs_set=${IFS+x}
    tizen_llvm_saved_ifs=${IFS-}
    unset IFS
    case $- in *f*) tizen_llvm_glob_off=1 ;; *) tizen_llvm_glob_off=0; set -f ;; esac
    for tizen_llvm_token in $tizen_llvm_input; do
        case $tizen_llvm_token in
            -O0|-O1|-O2|-O3|-Os|-Oz|-Og|-Ofast|\
            -fstack-protector|-fstack-protector-strong|-fstack-protector-all|\
            -momit-leaf-frame-pointer|-fno-omit-frame-pointer)
                TIZEN_LLVM_NORMALIZED="${TIZEN_LLVM_NORMALIZED}${TIZEN_LLVM_NORMALIZED:+ }$tizen_llvm_token"
                continue ;;
            -march=native|-mtune=native)
                if test "$tizen_llvm_ifs_set" = x; then IFS=$tizen_llvm_saved_ifs; else unset IFS; fi
                if test "$tizen_llvm_glob_off" = 0; then set +f; fi
                echo "TIZEN_LLVM_FIXED_FLAGS_FAILED host-dependent option: $tizen_llvm_token" >&2
                return 1 ;;
            -m64|-march=*|-mtune=*|-msse*|-mfpmath=*)
                tizen_llvm_arch="${tizen_llvm_arch}${tizen_llvm_arch:+ }$tizen_llvm_token"
                continue ;;
            -g|-g[0-9]|-ggdb*|-gdwarf-*|-gline*|-gno-*)
                tizen_llvm_debug_sequence="${tizen_llvm_debug_sequence}${tizen_llvm_debug_sequence:+ }$tizen_llvm_token"
                if test "$tizen_llvm_release" = 0; then
                    tizen_llvm_debug_head="${tizen_llvm_debug_head}${tizen_llvm_debug_head:+ }$tizen_llvm_debug_tail"
                    tizen_llvm_debug_tail=$tizen_llvm_token
                fi
                continue ;;
        esac
        case $tizen_llvm_kind:$tizen_llvm_token in
            CFLAGS:-ffunction-sections|CXXFLAGS:-ffunction-sections|\
            CFLAGS:-fdata-sections|CXXFLAGS:-fdata-sections|\
            CFLAGS:-Wno-unused-command-line-argument|CXXFLAGS:-Wno-unused-command-line-argument|\
            CFLAGS:-Wno-error=unused-but-set-variable|CXXFLAGS:-Wno-error=unused-but-set-variable|\
            CFLAGS:-Wno-error=unused-command-line-argument|CXXFLAGS:-Wno-error=unused-command-line-argument|\
            CFLAGS:-pipe|CXXFLAGS:-pipe|CFLAGS:-Wall|CXXFLAGS:-Wall|\
            CFLAGS:-Wp,-D_FORTIFY_SOURCE=2|CXXFLAGS:-Wp,-D_FORTIFY_SOURCE=2|\
            CFLAGS:-fexceptions|CXXFLAGS:-fexceptions|CFLAGS:-Wformat|CXXFLAGS:-Wformat|\
            CFLAGS:-Wformat-security|CXXFLAGS:-Wformat-security|\
            CFLAGS:-fmessage-length=0|CXXFLAGS:-fmessage-length=0|\
            CFLAGS:-frecord-gcc-switches|CXXFLAGS:-frecord-gcc-switches|\
            CFLAGS:-fdiagnostics-color=never|CXXFLAGS:-fdiagnostics-color=never|\
            CFLAGS:-fasynchronous-unwind-tables|CXXFLAGS:-fasynchronous-unwind-tables|\
            CFLAGS:-flto=thin|CXXFLAGS:-flto=thin|\
            CFLAGS:-fomit-frame-pointer|CXXFLAGS:-fomit-frame-pointer|\
            LDFLAGS:-Wl,-z,relro,--as-needed|LDFLAGS:-Wl,--gc-sections) ;;
            *)
                TIZEN_LLVM_DROPPED="${TIZEN_LLVM_DROPPED}${TIZEN_LLVM_DROPPED:+ }$tizen_llvm_token"
                case " $TIZEN_LLVM_EXPECTED_DROPPED " in
                    *" $tizen_llvm_token "*) ;;
                    *) TIZEN_LLVM_UNREVIEWED="${TIZEN_LLVM_UNREVIEWED}${TIZEN_LLVM_UNREVIEWED:+ }$tizen_llvm_token" ;;
                esac ;;

        esac
    done
    if test "$tizen_llvm_ifs_set" = x; then IFS=$tizen_llvm_saved_ifs; else unset IFS; fi
    if test "$tizen_llvm_glob_off" = 0; then set +f; fi
    case $tizen_llvm_kind:$tizen_llvm_release in
        CFLAGS:0|CXXFLAGS:0)
            if test "$tizen_llvm_debug_sequence" != '-g2 -gdwarf-4 -g'; then
                if test -n "$tizen_llvm_debug_sequence"; then
                    tizen_llvm_debug_description="[$tizen_llvm_debug_sequence]"
                else
                    tizen_llvm_debug_description="no debug options"
                fi
                echo "TIZEN_LLVM_FLAGS_WARNING uncertified debug option sequence: $tizen_llvm_debug_description"
                echo "TIZEN_LLVM_FLAGS_WARNING uncertified debug option sequence: $tizen_llvm_debug_description" >&2
            fi ;;
    esac
    case $tizen_llvm_kind in
        CFLAGS|CXXFLAGS)
            # Preserve the exact certified CMake string, including whitespace,
            # option order and the repeated warning option. Do not inherit
            # other project flags, even when the project selects GCC.
            TIZEN_LLVM_RESULT=" -ffunction-sections -fdata-sections  -Wno-unused-command-line-argument -Wno-error=unused-but-set-variable -Wno-error=unused-command-line-argument   $tizen_llvm_debug_head -pipe -Wall -Wp,-D_FORTIFY_SOURCE=2 -fexceptions -Wformat -Wformat-security -fmessage-length=0 -frecord-gcc-switches -fdiagnostics-color=never $tizen_llvm_arch -fasynchronous-unwind-tables  $tizen_llvm_debug_tail -O3 -flto=thin -fomit-frame-pointer -Wno-unused-command-line-argument" ;;
        LDFLAGS)
            # Executable/shared linker flags are explicit in the spec, not read
            # from LDFLAGS. CMAKE_MODULE_LINKER_FLAGS is initialized from this
            # environment value, unchanged from the Toolchain project value.
            TIZEN_LLVM_RESULT="-Wl,-z,relro,--as-needed -Wl,--gc-sections${tizen_llvm_arch:+ }$tizen_llvm_arch${tizen_llvm_debug_head:+ }$tizen_llvm_debug_head${tizen_llvm_debug_tail:+ }$tizen_llvm_debug_tail" ;;
        *) return 1 ;;
    esac
}
tizen_llvm_report_warnings()
{
    if test -n "$1$2$3"; then
        tizen_llvm_warning="TIZEN_LLVM_FLAGS_WARNING unreviewed project options dropped: CFLAGS=[$1] CXXFLAGS=[$2] LDFLAGS=[$3] (manual review of the build log required)"
        printf '%s\n' "$tizen_llvm_warning"
        printf '%s\n' "$tizen_llvm_warning" >&2
    fi
}
tizen_llvm_flags CFLAGS "$CFLAGS" "$TIZEN_LLVM_RELEASE" || exit 1
CFLAGS=$TIZEN_LLVM_RESULT
tizen_llvm_normalized_c=$TIZEN_LLVM_NORMALIZED
tizen_llvm_dropped_c=$TIZEN_LLVM_DROPPED
tizen_llvm_unreviewed_c=$TIZEN_LLVM_UNREVIEWED
tizen_llvm_flags CXXFLAGS "$CXXFLAGS" "$TIZEN_LLVM_RELEASE" || exit 1
CXXFLAGS=$TIZEN_LLVM_RESULT
tizen_llvm_normalized_cxx=$TIZEN_LLVM_NORMALIZED
tizen_llvm_dropped_cxx=$TIZEN_LLVM_DROPPED
tizen_llvm_unreviewed_cxx=$TIZEN_LLVM_UNREVIEWED
tizen_llvm_flags LDFLAGS "$LDFLAGS" "$TIZEN_LLVM_RELEASE" || exit 1
LDFLAGS=$TIZEN_LLVM_RESULT
printf 'TIZEN_LLVM_NORMALIZED_FLAGS CFLAGS=[%s] CXXFLAGS=[%s] LDFLAGS=[%s]\n' "$tizen_llvm_normalized_c" "$tizen_llvm_normalized_cxx" "$TIZEN_LLVM_NORMALIZED"
printf 'TIZEN_LLVM_DROPPED_FLAGS CFLAGS=[%s] CXXFLAGS=[%s] LDFLAGS=[%s]\n' "$tizen_llvm_dropped_c" "$tizen_llvm_dropped_cxx" "$TIZEN_LLVM_DROPPED"
tizen_llvm_report_warnings "$tizen_llvm_unreviewed_c" "$tizen_llvm_unreviewed_cxx" "$TIZEN_LLVM_UNREVIEWED"
export CFLAGS CXXFLAGS LDFLAGS
# END TIZEN_LLVM_FIXED_FLAGS

# Set up MLGO AOT model paths from bundled verify assets
# Refresh when %prep was skipped and the source archives changed.

mlgo_source_checksums=$(sha256sum "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo_inliner_x86_64.tar.gz" "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo_regalloc_x86_64.tar.gz" "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo_runtime_x86_64.tar.gz") || exit 1 
if [ "$mlgo_source_checksums" != "$(cat mlgo_verify_assets/.archive-sha256 2>/dev/null)" ]; then 
    rm -rf mlgo_verify_assets || exit 1 
    mkdir -p mlgo_verify_assets || exit 1 
    for mlgo_source in "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo_inliner_x86_64.tar.gz" "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo_regalloc_x86_64.tar.gz" "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo_runtime_x86_64.tar.gz"; do 
        tar -C mlgo_verify_assets -xzf "$mlgo_source" || exit 1 
    done 
    printf '%s' "$mlgo_source_checksums" > mlgo_verify_assets/.archive-sha256 || exit 1 
fi
MLGO_AOT_DIR="$PWD/mlgo_verify_assets"
python3 -B "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/verify-mlgo-inputs.py" --arch x86_64 --checksums "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/mlgo-input-checksums.json" "${MLGO_AOT_DIR}" || exit 1
MLGO_BUILD_DIR="$PWD/build"
MLGO_RUNTIME_OBJECTS="${MLGO_AOT_DIR}/xla_runtime_objects/xla_compiled_cpu_function.cc.o;${MLGO_AOT_DIR}/xla_runtime_objects/cpu_function_runtime.cc.o;${MLGO_AOT_DIR}/xla_runtime_objects/custom_call_status.cc.o;${MLGO_AOT_DIR}/xla_runtime_objects/executable_run_options.cc.o;${MLGO_AOT_DIR}/xla_runtime_objects/runtime_single_threaded_matmul_f32.cc.o"
MLGO_REQUIRED_RUNTIME_OBJECTS="xla_compiled_cpu_function.cc.o cpu_function_runtime.cc.o custom_call_status.cc.o executable_run_options.cc.o runtime_single_threaded_matmul_f32.cc.o"

mkdir -p build
cd build
python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py pgo-prepare "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/llvm-profiles.manifest" D "$PWD/pgo-profiles" "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/T-clang.profdata.xz" --bolt-profile "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/T-clang.fdata.xz" || exit 1
cmake \
    -G Ninja \
    -DTIZEN=1 \
    -DLLVM_PROFDATA_FILE="$PWD/pgo-profiles/clang.profdata" \
    -DTIZEN_PGO_EXCLUDE_RUNTIMES=ON \
    -DCMAKE_C_COMPILER=clang \
    -DCMAKE_CXX_COMPILER=clang++ \
    -DLLVM_HOST_TRIPLE=x86_64-tizen-linux-gnu \
    -DLLVM_DEFAULT_TARGET_TRIPLE=x86_64-tizen-linux-gnu \
    -DLLVM_TARGET_TRIPLE_ENV=x86_64-tizen-linux-gnu \
    -DCMAKE_ASM_FLAGS="$CFLAGS" \
    -DCMAKE_C_FLAGS="$CFLAGS" \
    -DCMAKE_CXX_FLAGS="$CXXFLAGS" \
    -DCMAKE_SHARED_LINKER_FLAGS="-fuse-ld=lld -flto=thin -ffunction-sections -fdata-sections -Wl,--gc-sections -Wl,--build-id=sha1" \
    -DCMAKE_EXE_LINKER_FLAGS="-fuse-ld=lld -flto=thin -ffunction-sections -fdata-sections -Wl,--gc-sections -Wl,--build-id=sha1" \
    -DLLVM_USE_LINKER=lld \
    -DLLVM_ENABLE_LTO=Thin \
    -DCMAKE_RANLIB=/usr/bin/llvm-ranlib \
    -DCMAKE_AR=/usr/bin/llvm-ar \
    -DLLVM_ENABLE_ASSERTIONS=No \
    -DLLVM_ENABLE_RTTI=ON \
    -DCMAKE_BUILD_TYPE=Release \
    -DLLVM_TARGETS_TO_BUILD='X86;ARM;AArch64;BPF' \
    -DCLANG_ENABLE_ARCMT=OFF \
    -DLLVM_BUILD_LLVM_DYLIB=ON \
    -DCLANG_BUILD_CLANG_DYLIB=ON \
    -DLLVM_LINK_LLVM_DYLIB=ON \
    -DCLANG_LINK_CLANG_DYLIB=ON \
    -DTIZEN_HYBRID_LINK=ON \
    -DBUILD_SHARED_LIBS=OFF \
    -DLLVM_TOOL_LLVM_DRIVER_BUILD=OFF \
    -DLLVM_ENABLE_PROJECTS="clang;lldb;clang-tools-extra;lld;compiler-rt;openmp" \
    -DLLVM_ENABLE_PER_TARGET_RUNTIME_DIR=OFF \
    -DLLVM_BUILD_EXAMPLES=OFF \
    -DLLVM_INCLUDE_EXAMPLES=OFF \
    -DLLVM_BUILD_TESTS=OFF \
    -DLLVM_INCLUDE_TESTS=OFF \
    -DLLVM_ENABLE_DOXYGEN=OFF \
    -DLLVM_BUILD_DOCS=OFF \
    -DLLVM_INCLUDE_DOCS=OFF \
    -DLLVM_OPTIMIZED_TABLEGEN=ON \
    -DCMAKE_INSTALL_PREFIX=/usr \
    -DLLVM_LIBDIR_SUFFIX=`echo lib64 | sed s/lib//g` \
    -DCLANG_RESOURCE_DIR="../lib64/clang/22" \
    -DLLVM_BINUTILS_INCDIR=/usr/include \
    -DLLVM_PARALLEL_COMPILE_JOBS=6 \
    -DLLVM_PARALLEL_LINK_JOBS=2 \
    -DTENSORFLOW_AOT_PATH="${MLGO_AOT_DIR}/mlgo_sysroot" \
    -DLLVM_MLGO_EXPORT_TF_XLA_RUNTIME=OFF \
    -DLLVM_MLGO_EMBED_TF_XLA_RUNTIME_OBJECTS="${MLGO_RUNTIME_OBJECTS}" \
    -DLLVM_OVERRIDE_MODEL_HEADER_INLINERSIZEMODEL="${MLGO_AOT_DIR}/InlinerSizeModel.h" \
    -DLLVM_OVERRIDE_MODEL_OBJECT_INLINERSIZEMODEL="${MLGO_AOT_DIR}/InlinerSizeModel.o" \
    -DLLVM_OVERRIDE_MODEL_HEADER_REGALLOCEVICTMODEL="${MLGO_AOT_DIR}/RegAllocEvictModel.h" \
    -DLLVM_OVERRIDE_MODEL_OBJECT_REGALLOCEVICTMODEL="${MLGO_AOT_DIR}/RegAllocEvictModel.o" \
    ../llvm
test -f build.ninja || exit 1
python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py pgo-check-ninja "$PWD" || exit 1


# Full build using ninja (already in build/ directory after cd build)
ninja -d keeprsp -j 6 || exit 1
# Run the embedded models through the new clang: each inliner selector with the
# release regalloc advisor, then require that a missing selector is rejected
# rather than silently ignored.
mlgo_smoke_dir="${MLGO_BUILD_DIR}/../mlgo_smoke"
rm -rf "${mlgo_smoke_dir}" || exit 1
mkdir -p "${mlgo_smoke_dir}" || exit 1
cat > "${mlgo_smoke_dir}/smoke.c" <<'EOF_MLGO_SMOKE'
static int mlgo_add(int a, int b) { return a + b; }
int mlgo_smoke(int x) { return mlgo_add(x, 1) * mlgo_add(x, 2); }
EOF_MLGO_SMOKE
for mlgo_selector in official custom; do
    bin/clang -Oz -c "${mlgo_smoke_dir}/smoke.c" -o /dev/null \
        -mllvm -enable-ml-inliner=release \
        -mllvm -ml-inliner-model-selector="${mlgo_selector}" \
        -mllvm -regalloc-enable-advisor=release || {
        echo "MLGO_SMOKE_FAILED selector=${mlgo_selector}" >&2; exit 1;
    }
done
if bin/clang -Oz -c "${mlgo_smoke_dir}/smoke.c" -o /dev/null \
    -mllvm -enable-ml-inliner=release 2> "${mlgo_smoke_dir}/no-selector.err"; then
    echo "MLGO_SMOKE_FAILED missing selector was accepted" >&2; exit 1
fi
grep -q 'A model selector was not specified' "${mlgo_smoke_dir}/no-selector.err" || {
    cat "${mlgo_smoke_dir}/no-selector.err" >&2
    echo "MLGO_SMOKE_FAILED unexpected error without selector" >&2; exit 1;
}
echo MLGO_SMOKE_PASS
# These drivers must retain component linkage even when BOLT is disabled.
for hybrid_tool in bin/clang-22 bin/lld bin/llvm-ar bin/llvm-tblgen bin/clang-tblgen bin/lldb-tblgen bin/llvm-config bin/llvm-exegesis; do
    if ! test -f "$hybrid_tool"; then
        case "$hybrid_tool" in
            bin/clang-22|bin/lld|bin/llvm-ar)
                echo "TIZEN_HYBRID_LINK_FAILED missing $hybrid_tool" >&2; exit 1 ;;
            *) echo "TIZEN_HYBRID_LINK_SKIP $hybrid_tool"; continue ;;
        esac
    fi
    hybrid_dynamic=$(LC_ALL=C readelf -dW "$hybrid_tool") || {
        echo "TIZEN_HYBRID_LINK_FAILED readelf: $hybrid_tool" >&2; exit 1;
    }
    if LC_ALL=C grep -E '\(NEEDED\).*\[(libLLVM[^]]*\.so|libclang-cpp[^]]*\.so)' <<EOF_HYBRID_DYNAMIC
$hybrid_dynamic
EOF_HYBRID_DYNAMIC
    then
        echo "TIZEN_HYBRID_LINK_FAILED shared LLVM/Clang dependency: $hybrid_tool" >&2
        exit 1
    else
        hybrid_grep_status=$?
        test "$hybrid_grep_status" = 1 || {
            echo "TIZEN_HYBRID_LINK_FAILED grep status=$hybrid_grep_status: $hybrid_tool" >&2; exit 1;
        }
    fi
done
echo TIZEN_HYBRID_LINK_OK


%install
export AR=llvm-ar RANLIB=llvm-ranlib;
export CC=x86_64-tizen-linux-gnu-clang CXX=x86_64-tizen-linux-gnu-clang++;

cd build
export TIZEN_PGO_STATE="$PWD/pgo-profiles/state.json"
# Use DESTDIR with the normal install prefix: OpenMP creates the
# libgomp/libiomp5 symlinks under $DESTDIR plus its configured
# library directory (/usr/lib64 for this build).
DESTDIR=/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64 cmake -DCMAKE_INSTALL_PREFIX=/usr -P cmake_install.cmake
# Do not ship the GCC-compatible libgomp/libiomp5 links: gcc's libgomp package
# provides libgomp.so and libgomp.so.1 on the target.
rm -f /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/lib64/libgomp.so /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/lib64/libgomp.so.1 /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/lib64/libiomp5.so

# Reject debug-named buildroots before any BOLT action.
# Keep the ordinary install and BOLT payload under the same platform debug-path policy.
case $(printf '%s' '/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64' | LC_ALL=C tr '[:upper:]' '[:lower:]') in
  *debug*) echo 'BOLT buildroot absolute path contains debug' >&2; exit 1 ;;
esac
BOLT_BUILD="$PWD"
BOLT_WORK="$PWD/clang-bolt"
BOLT_INSTALL_ROOT="/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64"
BOLT_PROFILE_SOURCE="/home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-v2.fdata.xz"
export BOLT_BUILD BOLT_WORK BOLT_INSTALL_ROOT BOLT_PROFILE_SOURCE
bolt_fail() {
  python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py disk-diagnose "$1" "$2" || bolt_status_exit $?
  exit 1
}
bolt_status_exit() {
  case "$1" in
    129|130|143) exit "$1" ;;
    *) exit 1 ;;
  esac
}
bolt_checked() {
  bolt_stage=$1
  bolt_log=$2
  shift 2
  if bolt_output=$("$@" 2>&1); then
    printf '%s\n' "$bolt_output" || bolt_fail "$bolt_stage-output" -
  else
    bolt_status=$?
    printf '%s\n' "$bolt_output" || true
    case "$bolt_status" in
      129|130|143) exit "$bolt_status" ;;
    esac
    printf '%s\n' "$bolt_output" | python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py disk-diagnose "$bolt_stage" /dev/stdin || bolt_status_exit $?
    exit 1
  fi
}
bolt_optional() {
  if "$@"; then
    return 0
  else
    bolt_optional_rc=$?
    case $bolt_optional_rc in
      129|130|143) exit "$bolt_optional_rc" ;;
      *) return 0 ;;
    esac
  fi
}
bolt_step() {
  bolt_stage=$1
  shift
  bolt_checked "$bolt_stage" "$BOLT_WORK/$bolt_stage.log" python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py run-step "$bolt_stage" "$BOLT_WORK/$bolt_stage.log" -- "$@"
}
bolt_optional python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py disk-report begin
echo "BOLT_BUILDROOT_OK /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64"
python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py preflight || bolt_status_exit $?
python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py certified || bolt_status_exit $?
if [ -r /proc/self/stat ]; then echo BOLT_PROC_OK; else echo BOLT_PROC_MISSING; fi
# One relink: emit-relocs, then LLVM strip-debug, BOLT and full strip.
# The handed-off build owns its original ThinLTO cache; do not duplicate it.
mkdir -p "$BOLT_WORK" || exit 1
# File-list baseline is the actual ordinary CMake install, not a name whitelist.
python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py installed-baseline "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64" "$BOLT_WORK/installed-baseline.json" || bolt_status_exit $?
python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py snapshot "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64" "$BOLT_WORK/install-before.json" || bolt_status_exit $?
bolt_step manifest-copy cp install_manifest.txt "$BOLT_WORK/install-manifest-before.txt"
bolt_step ordinary-copy cp -p bin/clang-22 "$BOLT_WORK/ordinary-clang-22"
bolt_checked link-command "$BOLT_WORK/link-command.log" python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py run-step link-command "$BOLT_WORK/link-command.log" --output "$BOLT_WORK/link.original" -- ninja -t commands -s bin/clang-22
cp "$PWD/pgo-profiles/clang.fdata" "$BOLT_WORK/profile.fdata" || bolt_status_exit $?
bolt_step configure cmake -S ../llvm -B . \
  '-DLLVM_ENABLE_PROJECTS=clang;lldb;clang-tools-extra;lld;compiler-rt;openmp;bolt' \
  -DBOLT_BUILD_TOOLS=OFF -DBOLT_ENABLE_RUNTIME=OFF \
  -DBOLT_INCLUDE_TESTS=OFF -DBOLT_TARGETS_TO_BUILD=X86
# Only certified BOLT tasks and the paired configure-refreshed TF anchor.
bolt_step dry-run-begin /bin/echo BOLT_TOOL_DRY_RUN_BEGIN
# LC_ALL=C applies only to this ninja invocation.
bolt_checked tool-dry-run "$BOLT_WORK/tool-dry-run.log" python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py run-step tool-dry-run "$BOLT_WORK/tool-dry-run.log" --output "$BOLT_WORK/tool-dry-run.txt" -- env LC_ALL=C NINJA_STATUS='[%f/%t] ' ninja -n llvm-bolt
bolt_step dry-run-end /bin/echo BOLT_TOOL_DRY_RUN_END
python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py tool-plan "$BOLT_WORK/tool-dry-run.txt" > "$BOLT_WORK/tool-plan.json" || bolt_status_exit $?
cat "$BOLT_WORK/tool-plan.json"
python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py tool-prepare "$PWD" "$BOLT_WORK/tool-plan.json" "$BOLT_WORK/tool-before.json" || bolt_status_exit $?
# LC_ALL=C applies only to this ninja invocation.
bolt_checked tool-build "$BOLT_WORK/tool-build.txt" python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py run-step tool-build "$BOLT_WORK/tool-build.txt" --success-marker BOLT_NINJA_EXIT_0 -- env LC_ALL=C NINJA_STATUS='[%f/%t] ' ninja -j 6 llvm-bolt
python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py tool-verify "$PWD" "$BOLT_WORK/tool-plan.json" "$BOLT_WORK/tool-build.txt" \
  "$BOLT_WORK/tool-before.json" "$BOLT_WORK/tool-build-verification.json" || bolt_status_exit $?
cat "$BOLT_WORK/tool-build-verification.json"
bolt_optional python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py disk-report tool-built
python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py pipeline "$PWD" "$BOLT_WORK" "$PWD/bin/llvm-bolt" || bolt_status_exit $?
echo BOLT_PIPELINE_PASS
bolt_optional python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py disk-report pipeline
# BOLT configuration/build/rewrite must not change the ordinary installation.
# Do not reinstall: that would add BOLT libraries, unregistered aliases and exports.
python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py compare-root "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64" "$BOLT_WORK/install-before.json" \
  "$BOLT_WORK/install-after-pipeline.json" || bolt_status_exit $?
echo BOLT_COMPARE_ROOT_PASS
# No subsequent step consumes this ThinLTO cache.
# Release it only inside the enabled x86_64 BOLT block.
bolt_optional python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py cache-release "$PWD" "$BOLT_WORK"
# Any subsequent buildroot mutation (including native archive conversion) must follow this gate.

ln -sf /usr/bin/clang++ /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/bin/clang++-22

ln -sf clang /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/bin/x86_64-tizen-linux-gnu-clang
ln -sf clang++ /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/bin/x86_64-tizen-linux-gnu-clang++
# Use host triple and resource dir by default via <lang>.cfg
cat >> /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64//usr/bin/clang.cfg << EOF
-target x86_64-tizen-linux-gnu
-resource-dir /usr/lib64/clang/22
EOF
ln -sf clang.cfg /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64//usr/bin/clang++.cfg

# copy lldb for sdk
mkdir -p /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/home/owner/share/tmp/sdk_tools/lldb/bin
mkdir -p /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/home/owner/share/tmp/sdk_tools/lldb/lib64

mv /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/bin/lldb /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/home/owner/share/tmp/sdk_tools/lldb/bin
mv /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/bin/lldb-argdumper /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/home/owner/share/tmp/sdk_tools/lldb/bin
mv /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/bin/lldb-server /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/home/owner/share/tmp/sdk_tools/lldb/bin

ln -sf /home/owner/share/tmp/sdk_tools/lldb/bin/lldb /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/bin/

cp -P /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/lib64/liblldb.so* /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/home/owner/share/tmp/sdk_tools/lldb/lib64/

# Install the clang python bits
mkdir -p /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64%{python3_sitelib}
cp -a ../clang/bindings/python/clang /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64%{python3_sitelib}/

rm -rf /home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/lib64/debug/*

# Run after compilation has finished; these workers do not overlap build jobs.
# Preserve the standard RPM post-processing, including archive strip -g.
rm -rf "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILD/llvm-22.1.8/build/native-archive-conversion"
python3 /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/llvm-static-archives-native.py --root "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64" \
    --build "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILD/llvm-22.1.8/build" \
    --evidence "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILD/llvm-22.1.8/build/native-archive-conversion" \
    --arch x86_64 \
    --debug-info no \
    --compiler "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILD/llvm-22.1.8/build/bin/clang-22" \
    --disassembler "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILD/llvm-22.1.8/build/bin/llvm-dis" \
    --nm "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILD/llvm-22.1.8/build/bin/llvm-nm" \
    --jobs 4 --address-space-bytes 4294967296 --retry-address-space-bytes 8589934592 || bolt_status_exit $?

# Candidate is fully stripped before the one unchanged platform post-processing chain.
python3 -B /home/linhao/Toolchain/development/llvm-optimize/archive/task187/candidate/packaging/clang-bolt-helper.py install "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64" "$BOLT_WORK/clang.candidate" \
  "$BOLT_WORK/install-state.json" "$BOLT_WORK/identity.json" || bolt_status_exit $?

sed -i '1s|^#!/usr/bin/env python$|#!/usr/bin/env python3|' "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/bin/scan-view"
sed -i '1s|^#!/usr/bin/env python$|#!/usr/bin/env python3|' "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/share/clang/run-find-all-symbols.py"
sed -i '1s|^#!/usr/bin/env python$|#!/usr/bin/env python3|' "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/share/opt-viewer/opt-diff.py"
sed -i '1s|^#!/usr/bin/env python$|#!/usr/bin/env python3|' "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/share/opt-viewer/opt-stats.py"
sed -i '1s|^#!/usr/bin/env python$|#!/usr/bin/env python3|' "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/share/opt-viewer/opt-viewer.py"
sed -i '1s|^#!/usr/bin/env python$|#!/usr/bin/env python3|' "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/usr/share/opt-viewer/optrecord.py"
for f in usr/bin/scan-view usr/share/clang/run-find-all-symbols.py \
         usr/share/opt-viewer/opt-diff.py usr/share/opt-viewer/opt-stats.py \
         usr/share/opt-viewer/opt-viewer.py usr/share/opt-viewer/optrecord.py; do
    test "$(head -n 1 "/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-static/BUILDROOT/llvm-22.1.8-1.x86_64/$f")" = '#!/usr/bin/env python3' ||
        { echo "Unexpected interpreter in $f" >&2; exit 1; }
done

%post -n clang -p /sbin/ldconfig
%postun -n clang -p /sbin/ldconfig

%post -n lldb
echo "plugin load /usr/share/dotnet.tizen/netcoreapp/SOS/libsosplugin.so" > /root/.lldbinit

%files
%manifest llvm.manifest
%defattr(-,root,root,-)
/usr/bin/bugpoint
/usr/bin/clang-linker-wrapper
/usr/bin/clang-offload-packager
/usr/bin/clang-repl
/usr/bin/llc
/usr/bin/lld
/usr/bin/ld.lld
/usr/bin/ld64.lld
/usr/bin/lld-link
/usr/bin/wasm-ld
/usr/bin/lli
/usr/bin/llvm-ar
/usr/bin/llvm-as
/usr/bin/llvm-bcanalyzer
/usr/bin/llvm-bitcode-strip
/usr/bin/llvm-c-test
/usr/bin/llvm-cat
/usr/bin/llvm-cgdata
/usr/bin/llvm-ctxprof-util
/usr/bin/llvm-config
/usr/bin/llvm-cov
/usr/bin/llvm-cvtres
/usr/bin/llvm-cxxdump
/usr/bin/llvm-cxxfilt
/usr/bin/llvm-debuginfo-analyzer
/usr/bin/llvm-debuginfod
/usr/bin/llvm-debuginfod-find
/usr/bin/llvm-diff
/usr/bin/llvm-dis
/usr/bin/llvm-dlltool
/usr/bin/llvm-dwarfdump
/usr/bin/llvm-dwarfutil
/usr/bin/llvm-dwp
/usr/bin/llvm-extract
/usr/bin/llvm-gsymutil
/usr/bin/llvm-lib
/usr/bin/llvm-libtool-darwin
/usr/bin/llvm-link
/usr/bin/llvm-lto
/usr/bin/llvm-lto2
/usr/bin/llvm-mc
/usr/bin/llvm-ml
/usr/bin/llvm-ml64
/usr/bin/llvm-modextract
/usr/bin/llvm-mt
/usr/bin/llvm-nm
/usr/bin/llvm-objdump
/usr/bin/llvm-opt-report
/usr/bin/llvm-otool
/usr/bin/llvm-remarkutil
/usr/bin/llvm-pdbutil
/usr/bin/llvm-profdata
/usr/bin/llvm-profgen
/usr/bin/llvm-ranlib
/usr/bin/llvm-readelf
/usr/bin/llvm-readobj
/usr/bin/llvm-readtapi
/usr/bin/llvm-rtdyld
/usr/bin/llvm-sim
/usr/bin/llvm-size
/usr/bin/llvm-split
/usr/bin/llvm-stress
/usr/bin/llvm-strings
/usr/bin/llvm-symbolizer
/usr/bin/llvm-tblgen
/usr/bin/llvm-tli-checker
/usr/bin/llvm-windres
/usr/bin/llvm-xray
/usr/bin/offload-arch
/usr/bin/opt
/usr/bin/run-clang-tidy
/usr/bin/sancov
/usr/bin/sanstats
/usr/bin/scan-view
/usr/share/scan-view
/usr/bin/verify-uselistorder
/usr/bin/diagtool
/usr/bin/dsymutil
/usr/bin/hmaptool
/usr/bin/lldb-dap
/usr/bin/lldb-instr
/usr/bin/llvm-addr2line
/usr/bin/llvm-cfi-verify
/usr/bin/llvm-cxxmap
/usr/bin/llvm-exegesis
/usr/bin/llvm-ifs
/usr/bin/llvm-install-name-tool
/usr/bin/llvm-jitlink
/usr/bin/llvm-lipo
/usr/bin/llvm-mca
/usr/bin/llvm-objcopy
/usr/bin/llvm-rc
/usr/bin/llvm-reduce
/usr/bin/llvm-strip
/usr/bin/llvm-undname
/usr/bin/pp-trace
/usr/bin/reduce-chunk-list
/usr/bin/llvm-cas
/usr/bin/llvm-ir2vec
/usr/bin/llvm-offload-binary
/usr/bin/llvm-offload-wrapper
/usr/bin/yaml2macho-core

%files devel
%manifest llvm.manifest
%defattr(-,root,root,-)
/usr/include/lld/*
/usr/include/llvm/*
/usr/include/llvm-c/*
/usr/share/*
%exclude /usr/share/scan-build
%exclude /usr/share/scan-view
%exclude /usr/share/man/man1/scan-build.1*
/usr/lib64/cmake/lld/*
/usr/lib64/cmake/llvm/*
/usr/lib64/libLTO*.so*
/usr/lib64/LLVMgold.so
/usr/lib64/libRemarks.so*
/usr/bin/amdgpu-arch
/usr/bin/nvptx-arch

%files static-devel
%manifest llvm.manifest
%defattr(-,root,root,-)
/usr/lib64/lib*.a

%files -n libllvm
%manifest llvm.manifest
%defattr(-,root,root,-)
/usr/lib64/libLLVM*.so*

%files -n clang
%manifest llvm.manifest
%defattr(-,root,root,-)
/usr/bin/analyze-build
/usr/bin/intercept-build
/usr/bin/scan-build
/usr/bin/scan-build-py
/usr/share/scan-build
/usr/share/man/man1/scan-build.1*
/usr/bin/clang
/usr/bin/clang++
/usr/bin/x86_64-tizen-linux-gnu-clang
/usr/bin/x86_64-tizen-linux-gnu-clang++
/usr/bin/clang-22
/usr/bin/clang++-22
/usr/bin/clang-apply-replacements
/usr/bin/clang-change-namespace
/usr/bin/clang-check
/usr/bin/clang-cl
/usr/bin/clang-cpp
/usr/bin/clang-doc
/usr/bin/clang-extdef-mapping
/usr/bin/clang-move
/usr/bin/clang-refactor
/usr/bin/clang-scan-deps
/usr/bin/clang-format
/usr/libexec/analyze-c++
/usr/libexec/analyze-cc
/usr/libexec/c++-analyzer
/usr/libexec/ccc-analyzer
/usr/libexec/intercept-c++
/usr/libexec/intercept-cc
/usr/lib/libscanbuild
/usr/lib/libear
/usr/bin/clang-include-cleaner
/usr/bin/clang-include-fixer
/usr/bin/clang-offload-bundler
/usr/bin/clang-query
/usr/bin/clang-sycl-linker
/usr/bin/clang-reorder-fields
/usr/bin/clang-tidy
/usr/bin/clang-installapi
/usr/bin/clang-nvlink-wrapper
/usr/bin/clangd
/usr/bin/git-clang-format
/usr/bin/find-all-symbols
/usr/bin/modularize
/usr/lib64/clang/22/include/*
/usr/lib64/libclang*.so*
/usr/lib64/cmake/clang/*
/usr/bin/clang.cfg
/usr/bin/clang++.cfg

%files -n clang-devel
%manifest llvm.manifest
%defattr(-,root,root,-)
/usr/bin/clang-tblgen
/usr/include/clang/*
/usr/include/clang-c/*
/usr/include/clang-tidy/*

%files -n lldb
%manifest llvm.manifest
%defattr(-,root,root,-)
/home/owner/share/tmp/sdk_tools/lldb/bin/lldb
/usr/bin/lldb
/home/owner/share/tmp/sdk_tools/lldb/bin/lldb-argdumper
/home/owner/share/tmp/sdk_tools/lldb/bin/lldb-server
/home/owner/share/tmp/sdk_tools/lldb/lib64/liblldb*.so*
/usr/bin/lldb-mcp

%files -n lldb-devel
%manifest llvm.manifest
%defattr(-,root,root,-)
/usr/include/lldb/*
/usr/lib64/liblldb*.so*
/usr/bin/lldb-tblgen

%files -n compiler-rt
%manifest llvm.manifest
%defattr(-,root,root,-)
/usr/lib64/clang/22/include/sanitizer/*
/usr/lib64/clang/22/*

%files -n libomp
/usr/lib64/libomp.so
/usr/lib64/libompd.so
/usr/lib64/libarcher.so

%files -n libomp-devel
/usr/lib64/libarcher_static.a
/usr/lib64/cmake/openmp/FindOpenMPTarget.cmake

%files -n python-clang
%{python3_sitelib}/clang

