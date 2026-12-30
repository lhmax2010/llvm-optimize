---
name: tizen-llvm-offline-profile
description: Regenerate and qualify independent Clang PGO and BOLT profile pairs for Tizen-Base-Toolchain and Tizen-Base-Dev after an LLVM or build input change. Covers pinned inputs, the eight offline stages, package gates, QB and release handoff.
---

# Refresh the Tizen Clang profile pairs

## Quick path

```sh
mkdir -p -- "$WORKSPACE" && (test -s "$WORKSPACE/host_verify.py" || (curl -fsSL https://raw.githubusercontent.com/lhmax2010/llvm-optimize/bolt-v4/tools/skills/tizen-llvm-offline-profile/scripts/host_verify.py -o "$WORKSPACE/host_verify.py.part" && mv -- "$WORKSPACE/host_verify.py.part" "$WORKSPACE/host_verify.py")) && python3 -B "$WORKSPACE/host_verify.py" setup --workspace "$WORKSPACE" --llvm-source "$LLVM_SOURCE" --llvm-revision "$LLVM_REVISION" --t-snapshot "$T_SNAPSHOT" --d-snapshot "$D_SNAPSHOT" --name "$MAINTAINER_NAME" --email "$MAINTAINER_EMAIL"
python3 -B "$WORKSPACE/host_verify.py" dryrun --workspace "$WORKSPACE"
python3 -B "$WORKSPACE/host_verify.py" run --workspace "$WORKSPACE" --project "$PROJECT"
```

For the Native Server verification, use LLVM revision
`67192b4ef0f409fe1853cb4f503f40ac4acebda0` from Gerrit `refs/changes/11/365211/2`.

## Workflow reference

Use the [new-host guide](references/new-host.md) to set up a fresh build host and run the first preflight. Use the [maintainer workflow](../../../docs/workflow/llvm-pgo-bolt-refresh.md) to run, resume and qualify a refresh. Keep the T and D runs separate and use the same snapshot for each project's generation and QB. A build host with download-only access should return the [report template](references/report-template.md) and make local artifacts available to the maintainer.

## Profile selection and release

PGO is on by default on x86_64. The initial RPM `%_toolchain` selects T when it is `clang` and D when it is undefined. Other defined values print a fallback notice and use the baseline build. Set `_without_clang_pgo` to disable PGO. ARM stays on the baseline path. QB cannot supply project macros. [Project and snapshot rules](references/per-project.md)

Refresh when the LLVM version, source tree, recipe, snapshot toolchain identity, build configuration, snapshot, ordered compiler flags or ordered training identity changes. The toolchain identity uses compiler and binutils RPM versions from verified snapshot primary metadata. When package versions are unavailable, the pinned snapshot ID, its primary metadata digest when recorded, and the separate build.conf digest provide the refresh locks.

Generate both profiles for each project. Train BOLT on that project's actual PGO Clang and record the identity of its relocation-bearing input. Report each gate against the exact profile files and build under test. [Training inputs](references/training-set.md) · [Manifest](references/manifest-schema.md) · [Gates](references/gates.md)

Use the resource policy in the driver and keep per-stage logs. Stop on a product gate failure and keep the first failing output. [Resource policy](references/resource-budget.md) · [Common failures](references/common-failures.md)

After generation, integrate both version-matched pairs in one commit and use that revision directly for QB. The package checks that the manifest LLVM version and the spec Version are nonempty and exactly equal before CMake. Regenerate the pairs when the version changes or explicitly disable PGO for that build. Record qualification in the maintainer report and review discussion. Use the existing Gerrit Change-Id for subsequent patch sets. [Qualification and upload](references/qualification.md)

Declare any required fixes in other packages in the LLVM commit message and
release record. Verify that the Base snapshots and their Unified consumers
carry the fixes before merging. After publication, audit both clang-accel
program-header mappings and smoke-test the compiler wrapper in both ARM build
roots. See the [release and ARM checks](../../../docs/workflow/llvm-pgo-bolt-refresh.md#declare-external-fixes-before-release).

## Before QB after GCC or libstdc++ changes

Record the x86_64 libstdc++-devel NVR and the digest of the extracted C++ include tree for each snapshot. Run the [header precheck](references/header-precheck.md) against the frozen task246 panel before QB. Supply a new output path and either the include directory or a verified local devel RPM.

```sh
python3 -B "$SKILL/scripts/header_precheck.py" --task246 "$TASK246" --headers "$NEW_HEADERS" --output "$WORKSPACE/header-impact.json" --log-dir "$WORKSPACE/header-logs"
```

Refresh if more than 5% of comparable D branch weight changes. Always honor identity changes and the full release gates. A failed G7 prints counters and up to 200 stale function names in the build log. See the attempt's bolt-failure.log and rewrite.txt.
