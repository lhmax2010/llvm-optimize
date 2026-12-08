# Confirmation review: Batch 2 changes since second-round review (rounds 201/202)

- Second-round release: `75ba111088926a9c`. New release: `ada4be696e5d4553d592f5cf8ecadf31b8522a81` (parent `d690b3a182db`, tree verified in `archive/task202/release`). READY: `3c113c1652788c`. QB-only: `be219ef577ad4e`.
- Material read: `docs/bolt/201_final_fixes.md`, `docs/bolt/202_driver_gate.md`; diffs `task201/{release-fixes,ready,qb}.diff`, `task202/{driver-fix,ready,qb}.diff`, `task202/commit-message.txt`; evidence `task202/{test_driver_gate.txt,test_final_fixes.txt,legacy-helper.txt,manifest-and-status.json}` and `task201` test sources.
- OBSERVED directly: blob identities at the release commit (helper `bd4de691` = qb.diff base = driver-fix.diff target; spec `5974e99b` unchanged from the 201 release; manifest `b88019f4` unchanged UNQUALIFIED); the 75ba1110→ada4be69 diff touches only `packaging/clang-bolt-helper.py` and `packaging/llvm.spec`; READY diffs are the single status line (identical in both rounds); QB diffs are the same two hunks as round 200 (project inference + UNQUALIFIED acceptance), unchanged between 201 and 202.

## 1. Scope of the diff (75ba1110 → ada4be69)

OBSERVED. Only the listed items changed:
- helper: row-status must equal document status; document status governs selection; build-directory reuse receipt check; wrapper/env-aware compiler detection; per-segment classification then driver-based gate (replacing the 201 hand-written option table); non-default compile-target coverage via batched `ninja -t commands -s`; provider-archive member/symbol/section audit; RPM_BUILD_ROOT message labels; driver-gate implementation (202).
- spec: only the `build` → `%{llvm_build_subdir}` substitution (which expands to `build` in every non-configured case, verified against the matrix) — no other line changed.
- commit message wording only, otherwise. compiler-rt/openmp CMakeLists, the manifest, the converter and the binary assets are untouched since 75ba1110 (converter still +113 from baseline).

## 2. Driver-based gate (focus item 2)

OBSERVED (code) + OBSERVED-via-evidence (behavior): sound and fail-closed.

- Same binary/arguments: the gate extracts the driver word, post-driver arguments, per-edge working directory (progressive `cd` segments) and wrapper-prefixed env assignments (`env`, `ccache`, `sccache`, `cmake -E env`, `cmake -E __run_co_compile`) from the actual Ninja line, and runs that same clang with `-###` (helper at ada4be69: `compiler_invocation`, `clang_dry_run`, `clang_pgo_job`). `CCC_OVERRIDE_OPTIONS`/`FORCE_CLANG_DIAGNOSTICS_CRASH` and `-cc1`/`--config`/`--driver-mode=`/reproducer/serialize-diagnostics/probe-prefix tokens in the original args are rejected.
- Driver errors, zero `-cc1`/assembler/link jobs, and multiple `-cc1` jobs all reject; `^clang version ` output required; every compile-rule edge that produced no cc1 compile job is rejected at the end ("Ninja C/C++ compile requires exactly one -cc1 compiler job").
- Exactly one profile-use: main compiles must have `options == ['-fprofile-instr-use='+expected]` at driver level AND cc1 `paths == [-fprofile-instrument-use-path=<expected>]` with exactly one kind, and cc1's emitted profile args must equal that pair. Operand-consumed tokens (e.g. after `-MT`, `-fdebug-compilation-dir`) are excluded via the unknown-option-marker reprobe (`clang_option_occurrences`), with strict diagnostic-consistency checks; both Codex counterexample classes are covered (the 13-option table in 202 and the 201 fixtures: `-x c++ source.S`, `-include config.S`, `-MT`, `cmake -E env`).
- Runtimes: runtime/assembler edges must have no driver options, no cc1 profile args and no link profile paths; in-tree-clang runtime targets not yet built at configure time are probed with the configured bootstrap compiler (`planned_runtime_drivers`) — main compiles never take this path. LTO link profile paths must match the selected profile (`LINK_PROFILE_PATHS` allow-list); links allow at most the documented duplicate pair.
- Budget/parallelism/cancellation: one shared 120 s deadline covers graph extraction and all probes; ≤4 workers bounded by CPU affinity; per-call timeout = remaining budget; per-edge deadline checks; `TimeoutExpired` and driver errors become violations, not passes. Historical G4 replay: 22.96 s for 21,983 records (6,448 unique driver commands), 0 violations.
- No pass-without-check path: all compiler invocations are probed; ambiguous shell constructs are rejected; response files must be expanded (unexpanded `@file` rejects).

One design note, non-blocking: driver probes use `subprocess.run` directly (with timeout that kills and reaps), not the supervised `call()` used for ninja/readelf. A cancellation during probing takes effect only after the in-flight probe finishes (~ms each; worst case bounded by the shared deadline). Fail-closed; acceptable. See follow-up list.

## 3. The other 201 fixes (focus item 3)

OBSERVED, with test coverage:

- **Build-directory reuse**: PGO builds use `build-pgo`; re-prepare with a changed profdata digest is rejected even after cleanup removed the expanded files (receipt `state.json` is retained and checked); a configured build without a receipt is rejected ("no input identity"); same-profdata re-prepare passes. Tested (test_final_fixes).
- **Provider-archive symbols**: exact member inventory plus undefined-symbol audit — undefined names must be in the external allow-list or be defined inside the archive; only the one approved (member, section) instrumentation section allowed; NEEDED ban retained. I falsified the symbol-line regex against real readelf column layouts (Num/Value/Size/Type/Bind/Vis/Ndx/Name): the committed regex captures (Bind, Ndx, Name) correctly (helper at release:737; confirmed both UND and defined lines classify correctly). Note: the `task201/release-fixes.diff` text I first read renders this line ambiguously — I confirmed against the committed blob `868b10d1`/`bd4de691` that the shipped regex is correct. Tests: injected `__llvm_profile_unexpected_dependency` and `extra_dependency` both rejected (test_final_fixes.txt PROVIDER_UNDEFINED_REJECT).
- **Row-vs-document status**: row status must equal document status at parse time; selection uses the document status; both mismatch directions rejected including the QB layer's UNQUALIFIED-doc+READY-row counterexample.
- **RPM_BUILD_ROOT labels**: actual/expected assignment fixed (helper at ada4be69, `pgo_buildroot`).

## 4. No-macro (Batch 1) path (focus item 4)

OBSERVED. Unchanged by these rounds: the spec blob is identical between the 201 and 202 releases and equals the round-200 behavior — Sources 1202–1206, all pgo helper invocations, the retry argument and the post hooks remain under `%if %{llvm_pgo_configured}`; `%llvm_build_subdir` expands to `build` when not configured. Matrix evidence (202): 576/576 expansions per commit, 144 no-macro combos identical to Batch 1 after the documented one-line notice/blank-line normalization, 384 ARM combos consistent, 48 invalid-macro cases rejected before CMake.

## 5. Error paths, cleanup, subprocess handling (focus item 5)

OBSERVED. No regressions found: cancellation codes still propagate through the spec (`|| exit $?`); traps plus `clean_pgo_outputs` cleanup retained; ninja/readelf still go through the supervised `pgo_tool`/`call()` path with output caps; driver probes are timeout-bounded and reaped; deadline overruns fail loudly. Legacy suites all pass (393/393, 42/42, 3/3, 5/5, 8/8 201 fixtures, 8/8 driver fixtures).

## New findings

None at Major/Minor level. One Nit (follow-up): driver probes run outside the supervised `call()` discipline — a cancellation is only honored between probes. Bounded and fail-closed; consider documenting the bound or routing probes through the same entry point.

## Follow-up list (non-blocking, cumulative)

1. Driver probes bypass the supervised child-lifecycle entry (bounded by the shared 120 s deadline; cancellation honored between probes only).
2. Carried from round 200: cmake flag uses the logical `$PWD` spelling while the state stores the resolved path (fail-closed if the build path contains a symlink).
3. Carried from round 200: invalid `%llvm_pgo_project` is rejected only on x86_64; ARM ignores an invalid value (add a guard when ARM PGO arrives).
4. Carried: `PGO_MATCH UNKNOWN method-not-qualified` — the match-quality methodology remains a precondition for applying the READY commit.
5. The archived `task201/release-fixes.diff` should be regenerated from the committed blobs before anyone else reviews against it (see §3 note).

## Verdict

**Ready to upload.** QB package builds and the benchmark/qualification run remain outstanding by plan before READY is applied.
