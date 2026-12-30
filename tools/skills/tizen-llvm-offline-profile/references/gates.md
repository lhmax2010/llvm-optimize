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

Before G2, require the G1/G4 compile flag receipt. Both staging recipes start from
the pinned project's RPM `%{optflags}`. The private G1 recipe also installs the
bootstrap compiler-rt library so instrumentation can link CMake feature probes.
In G1 the adapter expands the original
G4 recipe in the same RPM environment and configures a temporary Ninja graph
with the resulting arguments. The G4 preview does not need G3 profdata. After
building G1, compare the main C and C++ edges by output, including target and ISA
flags, optimization levels, code-generation and macro options, and the ThinLTO
phase. Record debug differences and ignore the intentional switch between
instrumentation and profile use. Missing edges, missing snapshot target options
and other flag differences stop G2. Keep `g1-g4-compile-flags.json` with G1.

Record the count and original static-counter warnings in the G1 receipt and continue. Inspect the combined output of each G2 compiler process, including the smoke compile. Stop at the first `Running out of static counters` warning, preserve the input number, original line and hashes of available products, and withhold the G2 success receipt so G3 cannot start. Increase `-vp-counters-per-site` for the instrumentation build, then repeat training with a fresh output directory. The Ninja gate verifies effective profile use and the benchmark measures the resulting compiler performance.

## Failure diagnostics

The G7 qualification invocation adds the diagnostic option `-report-stale`. Its rewrite log retains at most the first 200 listed functions. On a nonzero BOLT exit or a rejected successful run the driver prints a summary and the bounded list to the build log and writes bolt-failure.log. N counts profiled functions, S stale functions and U ignored objects. R is (S + U) / (N + U). Both R and S/N must be at most 5%. Missing or contradictory counters produce UNKNOWN diagnostics. A failed rewrite never qualifies, even if its partial counters look acceptable.
