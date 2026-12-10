# Offline profile refresh verification

Workspace: `$WORKSPACE`

Updated: 2026-12-10T08:31:14+00:00

## Inputs and host checks

- Host tools: not run.
- Sparse evidence checkout: not run.
- Training inputs and SHA256: not run.
- T snapshot and sysroots: not run.
- D snapshot and sysroots: not run.
- LLVM source and revision: not run.
- GBS export branch and tag: not run.
- Repository Git identity: not run.
- Refresh and GBS configuration: not run.
- T LLVM tree: b58acaab195ca09ad9c5b53a93cda99fc5e1a4f9
- T recipe SHA256: a186daf58e6c05c34065fe44f52bd27737edd4510089c73f4270de9939de249f
- T corpus SHA256SUMS digest: f856aece4d60811cf9527fb1bf849b57bfe0c091a13f84b78345803362129646
- T packaging ASCII preflight: {'text_files': ['SOURCE_PROVENANCE', 'clang-bolt-helper.py', 'libcxx-llvm22.map', 'libcxx-runtimes.manifest', 'libcxx-runtimes.spec', 'llvm-profiles.manifest', 'llvm-static-archives-native.py', 'llvm-tools-subpkgs.spec', 'llvm.manifest', 'llvm.spec', 'mlgo-input-checksums.json', 'verify-mlgo-inputs.py'], 'archives': ['D-clang.fdata.xz', 'D-clang.profdata.xz', 'T-clang.fdata.xz', 'T-clang.profdata.xz', 'clang-bolt-v2.fdata.xz', 'mlgo_inliner_aarch64.tar.gz', 'mlgo_inliner_armv7l.tar.gz', 'mlgo_inliner_x86_64.tar.gz', 'mlgo_regalloc_aarch64.tar.gz', 'mlgo_regalloc_armv7l.tar.gz', 'mlgo_regalloc_x86_64.tar.gz', 'mlgo_runtime_aarch64.tar.gz', 'mlgo_runtime_armv7l.tar.gz', 'mlgo_runtime_x86_64.tar.gz'], 'hits': []}
- T preflight free memory and disk (bytes): 13916270592 and 174501388288
- D LLVM tree: b58acaab195ca09ad9c5b53a93cda99fc5e1a4f9
- D recipe SHA256: a186daf58e6c05c34065fe44f52bd27737edd4510089c73f4270de9939de249f
- D corpus SHA256SUMS digest: f856aece4d60811cf9527fb1bf849b57bfe0c091a13f84b78345803362129646
- D packaging ASCII preflight: {'text_files': ['SOURCE_PROVENANCE', 'clang-bolt-helper.py', 'libcxx-llvm22.map', 'libcxx-runtimes.manifest', 'libcxx-runtimes.spec', 'llvm-profiles.manifest', 'llvm-static-archives-native.py', 'llvm-tools-subpkgs.spec', 'llvm.manifest', 'llvm.spec', 'mlgo-input-checksums.json', 'verify-mlgo-inputs.py'], 'archives': ['D-clang.fdata.xz', 'D-clang.profdata.xz', 'T-clang.fdata.xz', 'T-clang.profdata.xz', 'clang-bolt-v2.fdata.xz', 'mlgo_inliner_aarch64.tar.gz', 'mlgo_inliner_armv7l.tar.gz', 'mlgo_inliner_x86_64.tar.gz', 'mlgo_regalloc_aarch64.tar.gz', 'mlgo_regalloc_armv7l.tar.gz', 'mlgo_regalloc_x86_64.tar.gz', 'mlgo_runtime_aarch64.tar.gz', 'mlgo_runtime_armv7l.tar.gz', 'mlgo_runtime_x86_64.tar.gz'], 'hits': []}
- D preflight free memory and disk (bytes): 13344813056 and 174499901440
- T generation and QB snapshot: tizen-base-toolchain_20261127.122133
- T build.conf SHA256: 8f201a0d58eb634e60a1f213f47fc09dfa953d9869cdc5724f326a76203587bf (compressed: 02fca0396be6ab06a0202fb8fe7d62f32b65847defc350f85c65c4e945f8a086)
- T sysroot packages: libstdc++-devel-14.2.0-1.12.armv7l.rpm, libstdc++-14.2.0-1.12.armv7l.rpm, libgcc-14.2.0-1.12.armv7l.rpm, glibc-devel-2.40-1.14.armv7l.rpm, glibc-2.40-1.14.armv7l.rpm, libstdc++-devel-14.2.0-1.13.aarch64.rpm, libstdc++-14.2.0-1.13.aarch64.rpm, libgcc-14.2.0-1.13.aarch64.rpm, glibc-devel-2.40-1.15.aarch64.rpm, glibc-2.40-1.15.aarch64.rpm, clang-22.1.8-2.3.x86_64.rpm
- T LLVM revision: 19c064831d35f2a3b6efe99991a63bffb3df2116
- T check: PASS $WORKSPACE/reports/logs/1796891467547874611/T-check.log
- T preflight: PASS $WORKSPACE/reports/logs/1796891467547874611/T-preflight.log
- T generate --dry-run: PASS $WORKSPACE/reports/logs/1796891467547874611/T-dry-run.log
- D generation and QB snapshot: tizen-base-dev_20261127.025007
- D build.conf SHA256: 8ace286a5f98f2e02a79be275a64c22a86ea2b0034174c1e293381e181ce3f6a (compressed: 645e0b077cb49808932cc27f29040ff9b7028ed5959fa2517d93a1e0f538da74)
- D sysroot packages: libstdc++-devel-14.2.0-1.14.armv7l.rpm, libstdc++-14.2.0-1.14.armv7l.rpm, libgcc-14.2.0-1.14.armv7l.rpm, glibc-devel-2.40-1.15.armv7l.rpm, glibc-2.40-1.15.armv7l.rpm, libstdc++-devel-14.2.0-1.13.aarch64.rpm, libstdc++-14.2.0-1.13.aarch64.rpm, libgcc-14.2.0-1.13.aarch64.rpm, glibc-devel-2.40-1.14.aarch64.rpm, glibc-2.40-1.14.aarch64.rpm, clang-22.1.8-2.1.x86_64.rpm
- D LLVM revision: 19c064831d35f2a3b6efe99991a63bffb3df2116
- D check: PASS $WORKSPACE/reports/logs/1796891467547874611/D-check.log
- D preflight: PASS $WORKSPACE/reports/logs/1796891467547874611/D-preflight.log
- D generate --dry-run: PASS $WORKSPACE/reports/logs/1796891467547874611/D-dry-run.log

## Generation receipts

| Project | Stage | Status | Start / end (UTC) | Elapsed s | Wait s | MemoryMax bytes | cgroup peak / VmHWM bytes | Free disk before / after bytes | Receipt |
| --- | --- | --- | --- | ---: | ---: | ---: | --- | --- | --- |
| T | G1 instrumented-build | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| T | G2 ir-train | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| T | G3 merge-profdata | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| T | G4 pgo-build | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| T | G5 bolt-tools-relink | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| T | G6 bolt-instrument-train-merge | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| T | G7 bolt-match | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| T | G8 write-manifest | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |

- T driver report: not run
| D | G1 instrumented-build | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| D | G2 ir-train | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| D | G3 merge-profdata | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| D | G4 pgo-build | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| D | G5 bolt-tools-relink | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| D | G6 bolt-instrument-train-merge | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| D | G7 bolt-match | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |
| D | G8 write-manifest | not run | not run / not run | not run | not run | not run | not run / not run | not run / not run | not run |

- D driver report: not run

| Project | Asset | Raw bytes | Raw SHA256 | XZ bytes | XZ SHA256 |
| --- | --- | ---: | --- | ---: | --- |
| T | profdata | not run | not run | not run | not run |
| T | fdata | not run | not run | not run | not run |
| D | profdata | not run | not run | not run | not run |
| D | fdata | not run | not run | not run | not run |

| Project | N | M | S | U | Q | R (%) | S/N (%) | Strip result |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| T | not run | not run | not run | not run | not run | not run | not run | not run |
| D | not run | not run | not run | not run | not run | not run | not run | not run |

| Project | Ninja gate | Seconds | Workers | Ninja calls | Seconds remaining of 120 | Violations |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| T | G4 before build | not run | not run | not run | not run | not run |
| T | G5 reconfiguration | not run | not run | not run | not run | not run |
| D | G4 before build | not run | not run | not run | not run | not run |
| D | G5 reconfiguration | not run | not run | not run | not run | not run |

## Qualification and diagnostics

- T manifest: not run
- T training warnings: not run
- T runtime audit: not run
- T in-root loader: not run
- T QB, ARM patchelf, strip qualification and benchmark: not run
- D manifest: not run
- D training warnings: not run
- D runtime audit: not run
- D in-root loader: not run
- D QB, ARM patchelf, strip qualification and benchmark: not run

### First failure

No failure recorded for the latest invocation.

Invocation logs: `$WORKSPACE/reports/logs/1796891467547874611`
