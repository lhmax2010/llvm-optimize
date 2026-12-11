# Projects and snapshot inputs

| Profile pair | Generation project | Initial x86_64 RPM macro |
| --- | --- | --- |
| T | Tizen-Base-Toolchain | `_toolchain` is `clang` |
| D | Tizen-Base-Dev | `_toolchain` is undefined |

Generate both IR profdata and BOLT fdata separately for T and D. Use the same ordered training workload with each project's own instrumented compiler, build configuration, snapshot and PGO Clang. The G5 ELF identity binds the BOLT input to the specific PGO compiler used to generate the fdata. Keep each project's G5 ELF identity and G7 counts in the external provenance. Match that record to the manifest through its profile asset SHA256 values and sizes.

Undefined `_toolchain` on x86_64 also selects D on projects such as Tizen-Base, Base-X and Base-SC. Assess those builds by their own gate results. An initial value other than `clang` selects the baseline path and emits `PGO_PROFILE_FALLBACK`. Selected T or D builds reject missing, duplicate or corrupt mappings before CMake. `_without_clang_pgo` disables PGO. ARM builds keep the baseline path.

Use the same pinned generation snapshot in each project's QB configuration. QB has no facility for setting project macros. For a custom LLVM revision in Tizen-Base, use the uploaded Gerrit change and patch set. A sandbox revision can be rejected by its source branch policy.

Confirm the ARM acceleration builds use a patchelf containing the PT_PHDR fix. On Base-Dev, attach [364303](https://review.tizen.org/gerrit/c/platform/upstream/patchelf/+/364303) for older snapshots or use a snapshot containing the fix. On Toolchain, attach the pending keyutils fix for lld until the snapshot includes it. Record the input commits and verify actual package versions in the worker logs.
