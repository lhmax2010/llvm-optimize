# Tizen llvm Batch 2: confirmation review of round 203 (claude-code)

**Verdict: ready to upload.** I found no blocking finding under this round's stopping rule. One minor budget risk on a code path the replay does not cover should be confirmed by the QB timing line. As before, merge waits for the four QB builds, and READY must merge before any project sets `%llvm_pgo_project`.

Scope: correctness only, read-only.

| Commit | Hash | Base |
|---|---|---|
| Release | `33cc2b12d08789448a1daba72164441654783fc9` | `d690b3a1…`; previous release `ada4be69…` |
| READY | `222a4c9d63f6af4a77e908ffe8e68d133c6ed835` | 33cc2b12 |
| QB-only test | `3b825516ec471840406114794170cd55886b5030` | 33cc2b12 |

Evidence tags:
- **OBSERVED** means I ran it or read it in the code during this review.
- **ASSUMED** means I inferred it and did not run it.

Line numbers refer to `packaging/clang-bolt-helper.py` at 33cc2b12.

## What I ran

- **Exports.** `git archive` exports of the three trees.
  - `archive/task203/release` (index) and `archive/task203/qb` hold the same content as 33cc2b12 and 3b825516.
- **Author suites, run against the 33cc2b12 helper:**

  | Suite | Result |
  |---|---|
  | `test_review_203` | 10/10 |
  | `test_driver_gate` | 8/8 |
  | `test_final_fixes` | 8/8 |
  | `test_pgo_review` | 30/30 |
  | `test_product_fixtures` | 4/4 |
  | `test_review_boundaries` | 8/8 |
  | `test_default_policy` | 3/3 |
  | Legacy helper suite, with the author's environment (`BOLT_LAYOUT_*`, `BOLT_REPLAY_SCRIPTS`, fixture `PATH`) | 393/393 |

  - Without those environment variables, 7 legacy tests error on a missing `BOLT_LAYOUT_FIXTURE` variable and a non-git path. That is my setup, not the helper.
  - I did not rerun `test_archive_retry_existing` because the converter is unchanged.
- **Codex's 7 reproductions.** I reran the appendix of `codex-review-202.md` against 33cc2b12, with the same driver, profile and arguments. The script prints each result instead of asserting the old values; the controls were added.
- **My round-202 driver probes.** All 34 cases, rerun against 33cc2b12.
- **30 new shell-form probes**, also with the real Tizen clang 22.1.8 and real T profdata. All probes were `-###` only.
- **Graph-query measurements.**
  - `ninja_graph` on a small CMake project (Tizen cmake and ninja wrappers): 1 executable, 40 zero-input custom targets, and 10 three-output custom commands.
  - `ninja -t commands -s` load time on a 17.7 MB synthetic manifest built from the retained G4 compdb.
- **Comparisons.** Diffs of the commit messages and a read of the Gerrit comment draft.

## 1. Scope of ada4be69 → 33cc2b12: OK (OBSERVED)

`git diff --stat` shows only `packaging/clang-bolt-helper.py` (+322/−114). `llvm.spec`, the manifest and the converter are byte-identical to ada4be69. Every hunk maps to a listed item:

| Item | Where |
|---|---|
| Codex 1: supplemental rows keep their targets and rule, and multi-output edges keep every output | `:787-829` |
| Codex 1: placeholders only for inputs the driver reported missing, never for `-o` | `:552-567` |
| Codex 2: literal shell parsing with an allow-list | `ninja_shell_words` `:310`, `compiler_invocation` `:355`, `ninja_compiler_plan` `:417`, OpenMP touch-test exception `:396` |
| Codex 2: runtime ownership from declared and driver-reported outputs relative to the build tree | `pgo_runtime_target` `:284`, `:690`, `:725` |
| Codex 3: diagnostics are required to be empty in addition to exit status | `:566` |
| Codex 3: SIGCHLD reset to default during the probe pool | `inspect_pgo_commands` `:602` |
| Codex 4: probes in their own session, with process-group kill and reap | `:488-510` |
| Codex 4: cancellation propagates | `:707`, `:715` |
| Codex 4: second signal during the scan | `record_cancel` `:1416` |
| Codex 5: an `-MT` operand in cc1 is not counted as a profile control | `:585` |
| Claude N2: report capped at 50 violations, full list saved to `violations.json` | `:848-855` |
| Claude N3: message now says "profile manifest status" | `:172` |
| Claude follow-up 1: `PGO_NINJA_TIMING` line | `:862` |

- READY changes one manifest line. QB keeps only the `_toolchain` mapping and UNQUALIFIED acceptance, as in rounds 201 and 202.
- The commit message matches the code. The Gerrit draft states:
  - how to enable PGO;
  - that READY must merge before the macro is set;
  - the invalid-value-with-`_without_clang_pgo` behaviour;
  - that ARM does not use PGO;
  - 469 = 393 + 42 + 3 + 5 + 8 + 8 + 10.

## 2. Codex's 7 reproductions: all now as expected (OBSERVED)

Each tuple is (main compiles using the profile, runtime compiles, violations).

| # | Case | 33cc2b12 result |
|---|---|---|
| 1 | Non-default zero-input edge compiling `compiler-rt/bad.o` with the profile | (1, 2, 1), violation at `compiler-rt/bad.o`. The control without the profile gives (1, 2, 0). |
| 2a | `export CCC_OVERRIDE_OPTIONS=… && clang $F …` | (0, 0, 1): unsupported shell command |
| 2b | `cd compiler-rt && cd .. && clang -c a.cpp -o main.o` | (0, 0, 1). The control with the profile gives (1, 0, 0). |
| 3 | `-stdlib=invalid $F` (cc1 is printed, exit 1) | Rejected (0, 0, 1) under both default and ignored SIGCHLD. A valid link under ignored SIGCHLD passes (0 violations). The caller's `SIG_IGN` is restored afterwards. |
| 4a | First signal while a probe is in flight | Raises `GateError: CANCELLED: cancelled by signal 15` after 0.04 s |
| 4b | Direct-child timeout while a forked descendant is still pending | `TimeoutExpired`; the descendant's marker was never written |
| 5 | `-MD -MT $F $F -c …` | (1, 0, 0). The control with only the `-MT` operand gives (0, 0, 1). |

**Correction to my round-202 review.** I wrote that a driver error emits no jobs, and that the gate was therefore fail-closed under `SIG_IGN`. Codex case 3 shows clang can print a `-cc1` job and still exit 1. Round 203 closes that gap by requiring `not diagnostics` (`:566`), so it no longer depends on the exit status.

## 3. Shell handling: allow-list behaviour holds (OBSERVED)

**Accepted:**
- leading `VAR=value`;
- quoted sources;
- `-DX='"a b"'`;
- `"-DX=\$Y"`;
- `cd sub && …`;
- `env -- FOO=1 clang`;
- `ccache`;
- `cmake -E env`;
- `cmake -E __run_co_compile --tidy= --source= --`;
- CMake's `: && clang … && :` link form, including the trailing `cmake -E cmake_symlink_executable`;
- trailing `&& echo`.

**Rejected, failing closed:**
- `$VAR`;
- backticks;
- globs;
- `~`;
- `2>/dev/null`;
- `;`, `||` and `|`;
- `( … )`;
- an embedded newline;
- `echo` before the compiler;
- `cd -`;
- `env -u`;
- `env CCC_OVERRIDE_OPTIONS=…`;
- `ccache FOO=1 clang`;
- `eval`;
- `sh -c "$CC …"`;
- `__run_co_compile --launcher=`;
- an unprofiled `clang -c` inside a custom command.

**On the real LLVM graph:**
- The author's 203 replay of the retained Toolchain G4 compdb reports 21,983 rows, 6,448 unique drivers, 5,357 profiled main compiles, 873 runtime compiles and 0 violations, in 38.531 s. I read this in `tools/bolt/results/task203/historical-g4.txt`. I did not rerun it, because the replay writes into the author's `verify/graph-mirror`.
- The compdb replay does not cover two inputs, which only QB will exercise (ASSUMED):
  - the supplemental `ninja -t commands -s` rows for zero-input and secondary outputs;
  - the second gate call, after the BOLT reconfiguration adds `bolt` to the projects.

  A custom command there that names a compiler path and uses `-o` without being a compile is now rejected (`:442`). One example is `python3 gen.py --clang /usr/bin/clang -o out.inc`, which my probe rejected. That would be a false failure, but I have no evidence that such a command exists in the LLVM graph.

## 4. Probe process handling: correct (OBSERVED)

- **SIGCHLD.** `inspect_pgo_commands` sets `SIG_DFL` on the main thread before starting workers. It restores the previous disposition only after `pool.shutdown(wait=True, cancel_futures=True)`, so every probe has been reaped first (`:602-618`).
- **Each probe** (`:488-510`):
  - runs in its own session;
  - is watched with `waitid(WEXITED|WNOHANG|WNOWAIT)`, so the zombie leader keeps the group ID valid;
  - then gets `killpg(SIGKILL)` and is reaped.

  This applies on success, timeout and cancellation. A descendant that calls `setsid` itself would escape; that is a known limit.
- **Cancellation.**
  - The probe raises `GateError` with `cancel_originated`, and `inspect` re-raises it (`:707`).
  - `scan_pgo_commands` and `verify_pgo_ninja` call `check_cancel()` after the pool and before printing (`:715`, `:849-852`).
  - A second signal during the scan is ignored (`:1416`). Workers notice the first signal within one 10 ms poll, so cleanup is not delayed.
- **Accepted compiles.** A valid profiled compile is accepted (my `good`, `cmake-env-ok`, `ccache` and `cd-then-compile` probes, and Codex 5).
- **Runtime classification.** It now uses the explicit build-tree layout: `compiler-rt`, `openmp`, `offload` and `runtimes` at the top level or under `projects/`, plus `lib*/clang/<ver>/lib`, plus `clang_rt.` names. It applies to declared and driver-reported outputs, no longer the working directory or `file`. Runtime compiles stay at 873 in the replay.

## 5. No-macro path and regressions: unaffected (OBSERVED)

- `llvm.spec` is unchanged since ada4be69. My round-202 540-case rpmspec matrix therefore still applies:
  - aarch64 and armv7l: 180/180 identical to Batch 1;
  - x86_64 without the macro: identical except the one fallback echo.
- The helper changes are confined to PGO-only functions. The one shared change, in `record_cancel`, applies only while `_PGO_SCAN_ACTIVE` is set.
- `kill_session`, `peek_child_exit`, `reap_child` and `call` are byte-identical to ada4be69.
- No removed function (`ninja_segments`, `ambiguous_compiler`) has a remaining caller.
- The legacy BOLT suite passes 393/393.

## Findings

No blocking, major or moderate findings.

### M1 · Minor · mechanism OBSERVED, impact on the LLVM graph ASSUMED · `clang-bolt-helper.py:787-829`

**Supplemental graph queries can multiply `ninja` runs.**
- Every zero-input CMake custom target has two outputs, `CMakeFiles/x` and `${cmake_ninja_workdir}CMakeFiles/x`. Both are absent from compdb, so both land in the same supplemental batch.
- Ninja prints the shared command once, so the count check at `:808` fails and the batch is bisected until each pair is separated. Multi-output custom commands behave the same way.
- On my small project (40 zero-input targets plus 10 three-output commands), `ninja_graph` ran **241 `ninja` invocations in 4.67 s**.
- On an LLVM-sized manifest each invocation costs about 0.05 s to load (synthetic 17.7 MB `build.ninja`) plus roughly 20 ms of `call()` overhead.
- The cost therefore grows with the number of such edges in the real graph, which I could not count without a configured LLVM tree. It shares the 120 s budget with the roughly 40 s driver scan (4 workers; QB x86_64 runs `ninja -j 6`, per the retained QB 1246202 log).
- This can only cause a false failure (timeout), never a false pass. The replay does not exercise it.

**Fix:** before batching, drop absolute targets whose path relative to the build directory is already queued or already in compdb. Also add the `ninja` invocation count to `PGO_NINJA_TIMING`, and check both gate calls in the first QB log.

## Known limits (constructed, non-blocking)

1. The `-MT` exception (`:585`) covers only a literal `-fprofile-instr-use=` operand after `-MT` in cc1. `-MQ` and other operand spellings still cause a false rejection, which is fail-closed.
2. The probe wait loop polls every 10 ms (`peek_child_exit`, `:1445-1454`). This most likely explains the replay going from 22.96 s to 38.53 s. A 1 ms-then-backoff poll would recover most of that margin.
3. Descendants that leave the probe's session (`setsid`) are not killed. That is acceptable for `clang -###`.

## Verdict

**Ready to upload.** Merge after the four QB builds pass, with `PGO_NINJA_TIMING` recorded for both gate calls, and after READY merges before any project sets `%llvm_pgo_project`.
