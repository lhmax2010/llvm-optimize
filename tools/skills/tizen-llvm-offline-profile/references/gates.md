# Build and release gates

| Gate | Required evidence |
| --- | --- |
| Source selection | The x86_64 build uses the expected T or D Source pair and verifies the manifest and each compressed and expanded digest and length. The manifest LLVM version must match the spec Version. Missing, duplicate, stale or corrupt selections stop before CMake. |
| Ninja profile check | The product helper asks the same Clang driver to interpret a compile command with `-###` and checks the effective cc1 profile operand. Main compilation requires one correct profile. Runtime compilation must be free of profile options. Link edges may repeat the same effective profile input twice. Unsupported shell forms and driver failures stop the build. |
| Graph coverage | The check includes auxiliary and non-default compile edges, uses bounded probes and has a 300-second total budget. Keep both `PGO_NINJA_TIMING` and zero-violation `PGO_NINJA_CHECK` pairs from before the build and after BOLT reconfiguration. Observed checks took about 43–79 seconds. Record exact seconds, workers, Ninja calls, budget and remaining time. |
| Runtime payload audit | Use the product inventory and runtime audit for shipped executables, shared libraries, objects and static archive members. Record a nonzero inspected file count, archive members and findings. Approved compiler-rt profile-provider exceptions are explicit. An unexpected dependency, profiling artifact or mismatched build root fails. |
| Archive converter | Four parallel jobs use a 4 GiB per-process address-space cap. A confirmed allocation failure allows one 8 GiB serial retry of that member. Record `ARCHIVE_MEMBER_RETRY` and its result. Repeated failure stays fatal. |
| BOLT profile matching | Use the recorded G5 ELF and its fdata with `-stale-threshold=5`. Retain N/M/S/U/Q, R and S/N. Both ratios must be at most 5%. A different ELF needs its own qualification and can require retraining. |
| Strip and packaging replay | Replay the product post-rewrite flow on the qualified ELF. The strip gate compares the loaded image and allows valid file-offset movement with unchanged load addresses, bytes, flags, allocated sections and entry point. Keep LOAD and PHDR evidence, debuglink, security and compilation checks. |
| Product QA | Use the QB worker's actual inputs and results for each architecture. Check the installed ARM acceleration package's patchelf version where it is relevant. Keep the original first failing output and surrounding context. |

The local G4 and G5 adapters must emit the product helper's original gate records. G4 supplies one Ninja check and a runtime audit. G5 supplies one new Ninja check after reconfiguration and before relink. The paired QB build supplies both Ninja checks and its final runtime audit. Raw driver checks and result hashes are more informative than searching a Ninja command line for a flag string.

Record profile warnings by generation stage separately from BOLT stale statistics. The Ninja gate verifies effective profile use and the benchmark measures the resulting compiler performance.
