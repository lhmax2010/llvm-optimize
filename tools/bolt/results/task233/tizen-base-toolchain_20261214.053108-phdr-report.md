# Offline profile refresh verification

Workspace: `/home/linhao/Toolchain/development/llvm-optimize/archive/task233/local/base/tizen-base-toolchain_20261214.053108`

Updated: 2026-12-15T05:54:25+00:00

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
- T LLVM tree: not run
- T recipe SHA256: not run
- T ordered training identity SHA256: not run
- T packaging ASCII preflight: not run
- T preflight free memory and disk (bytes): not run and not run
- D LLVM tree: not run
- D recipe SHA256: not run
- D ordered training identity SHA256: not run
- D packaging ASCII preflight: not run
- D preflight free memory and disk (bytes): not run and not run
- T generation and QB snapshot: not run
- T build.conf SHA256: not run (compressed: not run)
- T sysroot packages: not run
- T LLVM revision: not run
- T check: not run
- T preflight: not run
- T generate --dry-run: not run
- D generation and QB snapshot: not run
- D build.conf SHA256: not run (compressed: not run)
- D sysroot packages: not run
- D LLVM revision: not run
- D check: not run
- D preflight: not run
- D generate --dry-run: not run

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

| Project | Ninja gate | Seconds | Workers | Ninja calls | Budget s | Seconds remaining | Violations |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| T | G4 before build | not run | not run | not run | not run | not run | not run |
| T | G5 reconfiguration | not run | not run | not run | not run | not run | not run |
| D | G4 before build | not run | not run | not run | not run | not run | not run |
| D | G5 reconfiguration | not run | not run | not run | not run | not run | not run |

## Qualification and diagnostics

A RUN PASS records successful profile generation. Qualification requires separate QB and benchmark evidence.
- T manifest LLVM version: not run
- T training warnings: not run
- T runtime audit: not run
- T in-root loader: not run
- T QB, ARM patchelf, strip qualification and benchmark: not run
- D manifest LLVM version: not run
- D training warnings: not run
- D runtime audit: not run
- D in-root loader: not run
- D QB, ARM patchelf, strip qualification and benchmark: not run

### Published ARM acceleration packages

- aarch64 clang-accel PHDR: PASS /home/linhao/Toolchain/development/llvm-optimize/archive/task233/local/base/tizen-base-toolchain_20261214.053108/reports/logs/1797314065408442411/accel-aarch64.log
- armv7l clang-accel PHDR: PASS /home/linhao/Toolchain/development/llvm-optimize/archive/task233/local/base/tizen-base-toolchain_20261214.053108/reports/logs/1797314065408442411/accel-armv7l.log
- ARM build-root start and compile smoke: record separately.

### First failure

No failure recorded for the latest invocation.

Invocation logs: `/home/linhao/Toolchain/development/llvm-optimize/archive/task233/local/base/tizen-base-toolchain_20261214.053108/reports/logs/1797314065408442411`
