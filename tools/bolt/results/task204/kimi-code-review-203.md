# Confirmation review: Batch 2, round 203

- Previous release: `ada4be696e5d4553d592f5cf8ecadf31b8522a81`. New release: `33cc2b12d08789448a1daba72164441654783fc9`. READY: `222a4c9d63f6af4a77e908ffe8e68d133c6ed835`. QB-only: `3b825516ec471840406114794170cd55886b5030`.
- Material read: `docs/bolt/203_gate_final.md`; `task203/{driver-fix.diff,commit-message.txt,gerrit-comment-draft.txt,ready.diff,qb.diff,review-after-cases.json,verification.txt,test_review_203.txt,packaging-ascii.json}` on `origin/bolt-v4`; the committed helper at `33cc2b12` from `archive/task203/release` (3337 lines, blob `2b76cc90`); the other two reviewers' round-202 files.
- OBSERVED directly: `ada4be69 → 33cc2b12` touches only `packaging/clang-bolt-helper.py` (322 insertions, 114 deletions); `packaging/llvm.spec` (blob `5974e99b`) and the manifest (blob `b88019f4`, UNQUALIFIED) are byte-identical to the 201/202 releases; READY diff is the single status line; QB diff is the same two hunks as round 202 (project inference + UNQUALIFIED acceptance) rebased on the new helper.

## 1. Diff scope (focus item 1)

OBSERVED. Only the helper changed. Within the helper, changes are confined to the listed items: runtime attribution and multi-output pairing in `ninja_graph`/`scan_pgo_commands`; the POSIX-literal shell lexer and planner (`ninja_shell_words`, `ninja_compiler_plan`, `openmp_touch_command`); probe process discipline (`clang_dry_run`, `inspect_pgo_commands`, `record_cancel`); the `-MD -MT` cc1-operand exemption; report capping + `violations.json`; `PGO_NINJA_TIMING`; the manifest status message wording. `record_cancel` and `peek_child_exit` are shared with Batch 1 but behavior-identical outside the PGO gate (`_PGO_SCAN_ACTIVE` is set only around the probe pool), and the legacy 393-test suite passes unchanged.

## 2. The 7 reproductions (focus item 2)

OBSERVED via `review-after-cases.json` (original Tizen clang 22.1.8, original profdata, author's rerun of the Codex appendix commands) plus code reading:

1. **Non-default zero-input edge** (`$C $F -c a.cpp -o compiler-rt/bad.o`): now enumerated by explicit per-target `ninja -t commands -s --` queries and rejected at `bad.o` — `(1,2,1)`; the un-profiled control passes `(1,2,0)`; the multi-output variant (`bad.o bad.d`) keeps every declared output and still rejects. ✓
2a. **`export CCC_OVERRIDE_OPTIONS=...`**: rejected as `unsupported shell command in Ninja compiler edge: export` — `(0,0,1)`. ✓
2b. **`cd compiler-rt && cd .. && ...`**: classified by final directory and declared output as a main compile — rejected without the flag `(0,0,1)`, passes with it `(1,0,0)`. ✓
3. **Driver error under default and ignored SIGCHLD**: both reject `(0,0,1)` with the driver's own diagnostic; the valid-link control passes with SIGCHLD ignored; the handler is restored afterwards. ✓
4a. **Cancellation during a probe**: probe group killed, `CANCELLED` propagated (`cancel_originated` re-raised past the error mapping). ✓
4b. **Probe timeout**: leader reaped, descendant exited, the later marker file never written. ✓
5. **`-MD -MT $F $F`**: accepted `(1,0,0)`; the consumed-operand-only control still rejects `(0,0,1)`. ✓

The three Claude Code items (cancellation without `PGO_NINJA_REPORT`, the `profile manifest status` message wording, `PGO_NINJA_TIMING` with seconds/affinity/workers) are all present and evidenced.

## 3. Shell handling (focus item 3)

OBSERVED. `ninja_shell_words` tokenizes only literal POSIX words (single/double quotes, backslash escapes) and marks everything else `unsafe` (escaped newlines, `$`/backquote outside single quotes, unquoted glob/brace/tilde characters, comment-leading `#`); `ninja_compiler_plan` then:
- skips lines with no compiler mention and no dynamic construct (not the gate's subject);
- with any driver present or a compile/link rule: requires every control operator to be `&&` and every segment non-empty — pipes, redirects, subshells, `;`, `||` all fail closed;
- interprets only: `cd <dir>` (existence-checked, CDPATH-rejected), explicit `VAR=value` assignments (shell prefix or after `env`), the known wrappers (`env`, `ccache`, `sccache`, `cmake -E env`, `cmake -E __run_co_compile` with an allow-listed option set), trailing `:`/`echo`/`printf`, trailing `cmake -E create_symlink`/`cmake_symlink_executable` (exact arity), and the narrowly-scoped OpenMP test-touch edge (fixed output, fixed cwd, fixed commands, gated on the audited compile producing the test binary);
- rejects `export`, unsafe words, opaque compiler-launching shells, and any other command — fail closed by default.

False-rejection risk on the real graph: OBSERVED clear — historical G4 replay, 21,983 records, 6,448 unique driver commands, 0 violations in 38.531 s (author evidence `historical-g4.txt`), within the shared 120 s budget.

## 4. Probes (focus item 4)

OBSERVED. `inspect_pgo_commands` restores default SIGCHLD in the main thread for the pool duration and restores the inherited handler afterwards; a second signal during the scan is deferred to the probe owners so group cleanup completes. `clang_dry_run` starts each probe in its own session (`start_new_session=True`), polls with `waitid(WNOWAIT)`, and on timeout or cancellation kills the whole process group before reaping the leader. A valid profiled compile passes (`uses_profile` condition unchanged from round 202). compiler-rt classification comes from an explicit component list (`compiler-rt`/`openmp`/`offload`/`runtimes`, `projects/<runtime>`, `lib*/clang/<ver>/lib`) resolved against declared and driver-reported outputs inside the build root.

## 5. Batch 1 path and regressions (focus item 5)

OBSERVED. Spec and manifest blobs unchanged; the no-macro path expands exactly as before (matrix evidence: 576/576 per commit, 144 no-macro combos identical after the documented normalization, ARM regressions pass). Error paths: cancel codes still propagate (`|| exit $?` in spec; `cancel_originated` re-raised in the gate); `violations.json` keeps the full report when stdout is capped at 50 entries; cleanup (traps, `clean_pgo_outputs`, log retention on failure) untouched. Legacy suites all pass (469 tests total, including 10 new driver regressions; `verification.txt` rc=0 end to end).

## Findings

None at blocking level under this round's stopping rule (no false failure on the real build; no pass-without-check path — every compiler invocation is probed through the real driver and must satisfy the full profile-use condition).

Non-blocking observations (known limits):
- **Nit** (ASSUMED): lines with no compiler mention and no dynamic construct are skipped entirely (e.g. a path containing the string `clang` passed to a non-compiler tool). By design — such lines cannot consume a profile.
- **Nit** (OBSERVED via code): `pgo_runtime_target` treats outputs outside the build root as non-runtime; a hypothetical runtime compile with an absolute out-of-tree output would be misclassified as a main compile and fail loudly. No such edge exists in the real graph (G4 replay).
- **Nit** (OBSERVED): my round-202 review file's SHA256 as quoted in my reply had a trailing stray character (65 hex chars); the file itself is byte-identical to the archived copy, as the author's identity check in `203_gate_final.md` records. No action needed on the review file; noted for accuracy.

## Follow-up list (carried, non-blocking)

1. `PGO_MATCH UNKNOWN method-not-qualified` — match-quality methodology remains a precondition for applying READY.
2. Logical `$PWD` vs resolved path spelling in the cmake flag vs stored state (fail-closed).
3. Invalid `%llvm_pgo_project` is rejected only on x86_64 (ARM guard when ARM PGO arrives).
4. Regenerate the archived `task201/release-fixes.diff` from committed blobs (noted in round 202).

## Verdict

**Ready to upload.** QB package builds and qualification remain outstanding by plan before READY is applied.
