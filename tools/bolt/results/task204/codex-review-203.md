# Codex confirmation review — Tizen LLVM Batch 2, round 203

**One upload blocker remains.** All seven round-202 reproductions now behave as requested. A separate false rejection occurs on LLVM's own OpenMP touch-test rule when the release helper reads the full Ninja graph. I reproduced it using the emitted rule from a Tizen LLVM build and verified a narrow fix in memory. No package build was run.

Release `33cc2b12d08789448a1daba72164441654783fc9`; helper Git blob `2b76cc90de74772d651c9f6ab30bfcf1d416d66c`. Product line numbers refer to this release.

## Blocking finding

**Major · OBSERVED — a legitimate second output makes the OpenMP runtime compile fail the PGO gate.** The release CMake macro declares both `test-touch-rt/.success` and `test-touch-rt/test-touch` as outputs of one command. On Linux it instantiates that rule for `test-touch-rt`. The helper recognizes the allowed preparation, compile, execution and stamp sequence only when the row's output is the stamp. See `openmp/runtime/cmake/LibompMicroTests.cmake:88–90,110–119,125–128` and `packaging/clang-bolt-helper.py:396–413,452–477`.

Ninja's compilation database records the edge under the stamp. The supplemental target query then discovers the executable sibling. It retains all the supplemental aliases in `outputs`, but passes just the first `output` to the shell checker. For the sibling this is the executable. The helper rejects the first `cmake -E make_directory`, before it can inspect the genuine runtime compile. A single such violation fails the gate even though the stamp row passed. See `packaging/clang-bolt-helper.py:674–691,800–830,847–857`. The spec calls this gate at `packaging/llvm.spec:587,824`.

**Evidence and reproduction.** I queried the retained Tizen Ninja metadata in `tools/bolt/results/oldtext-final-20261027/build-metadata/`. Lines 60255–60256 of the decompressed `build.ninja.gz` give the emitted edge and command, including both relative outputs and their absolute aliases. G4 compilation-database record 6829 (one-based) also contains that same compile/run/stamp command under the stamp. For an end-to-end check, I copied the emitted edge and command into a temporary Ninja graph, relocated the build/source paths, used the retained Tizen clang 22.1.8, supplied empty input fixtures for driver planning, and added one valid profiled main compile. I called the release's `ninja_graph` and then `scan_pgo_commands`, passing the generated targets and the same build root to both. Ninja only queried the graph; the compiler only planned jobs. The resulting rows and counts were:

| Row | Result |
|---|---|
| Primary output `projects/openmp/runtime/src/test-touch-rt/.success` | Runtime compile accepted |
| Supplemental output `projects/openmp/runtime/src/test-touch-rt/test-touch` | `unsupported shell command in Ninja compiler edge: /usr/bin/cmake` |
| Combined scan | 1 profiled main, 1 runtime compile, **1 violation** |

This meets the stopping rule: the failing input is a real emitted LLVM rule also declared by the release source. The result of a new QB package build remains unobserved.

**Candidate fix.** Accept either exact normalized output of this one rule. Keep its cwd and command checks intact. Tested in memory against the same extracted edge:

```diff
--- a/packaging/clang-bolt-helper.py
+++ b/packaging/clang-bolt-helper.py
@@ -399,2 +399,3 @@ def openmp_touch_command(args, cwd, output, build, audited):
-    if os.path.abspath(os.path.join(build, output)) != str(
-            build/'projects/openmp/runtime/src/test-touch-rt/.success'):
+    touch_dir = build/'projects/openmp/runtime/src/test-touch-rt'
+    if Path(os.path.abspath(os.path.join(build, output))) not in (
+            touch_dir/'.success', touch_dir/'test-touch'):
```

The unchanged rule then gave **0 violations**. Adding PGO to the OpenMP compiler invocation still failed, as did appending an unsupported `export`. The scanner counts both representations of the runtime edge while deduplicating the driver probe. Add this as a regression through **both** graph extraction and scanning, preserving relative and absolute outputs. A single fabricated compdb row would miss the defect.

## Seven original reproductions

**OBSERVED.** I reran the runnable appendix from `temp/review-session/codex-review-202.md` with the new release helper and its verified blob. The commands, input files, environment, Ninja graph and driver fixtures were retained. I updated the expected results and caught the newly required cancellation exception so the remaining cases would run. Counts below are (profiled main, runtime, violations).

| Case | Observed result | Release location in `packaging/clang-bolt-helper.py` |
|---|---|---|
| 1. Non-default profiled compiler-rt edge | Three compiles, **(1, 2, 1)**. The profiled runtime edge is rejected. | 549–566, 689–698, 725–733, 800–830 |
| 2a. Preceding shell export removes profile | Real driver exited 0 with one cc1 job lacking the path. Gate **(0, 0, 1)**. | 417–445, 452–477 |
| 2b. Enter and leave compiler-rt before main compile | **(0, 0, 1)**. The unprofiled main compile is rejected. | 459–470, 689–698, 725–741 |
| 3. Inherited ignored SIGCHLD | Invalid driver command exited 1 and emitted one cc1 job. Both default and ignored dispositions gave **(0, 0, 1)**. Supplemental fixture also checked a valid link and disposition restoration. | 488–509, 602–617 |
| 4a. First signal during active probe | Probe raised the cancellation exception with signal 15. | 488–506, 700–709, 1445–1454 |
| 4b. Timeout with owned descendant | Probe timed out; the descendant did not write its marker after its original scheduled time. | 488–506, 1456–1465 |
| 5. Profile-looking dependency target plus genuine profile | Real driver exited 0 with one effective cc1 profile path. Gate **(1, 0, 0)**. | 580–598, 734–741 |

## Scope, evidence and limits

- **OBSERVED — release scope.** The product tree diff from `ada4be69` changes only `packaging/clang-bolt-helper.py`. Its hunks cover shell/graph handling, target ownership, probe lifetime and signal state, cc1 argument classification, cancellation/reporting, manifest status wording and timing. The release parent is `d690b3a1`; READY changes only one manifest status line, and the QB-only diff changes the helper and spec. The revised external drafts explain project opt-in and qualification. The statement about rejecting unsupported shell forms applies to recognized compiler-bearing rows; see the limit below.
- **OBSERVED — replay coverage.** The author's 21,983-row replay reported 6,448 distinct driver commands, 5,357 profiled main compiles, 873 runtime compiles and zero violations in 38.531 seconds. Its script reads the retained compdb and calls `scan_pgo_commands` directly. It also creates mirrored working directories. It does not run `ninja_graph` or exercise the supplemental sibling that failed above. Source: `archive/task203/replay_g4.py:14–29,40–69,75–85`; report: `docs/bolt/203_gate_final.md:51`. As a separate lightweight check I inspected the archived October graph, where 4,025 non-phony target names needed supplemental lookup. The replay duration does not establish a duration for either complete QB gate.
- **OBSERVED — shell and cleanup limits, non-blocking.** Recognized compiler-bearing rows reject unsupported operators or commands and check cwd, assignments and wrappers. The prefilter at `packaging/clang-bolt-helper.py:417–445` can skip a custom script with no visible compiler name or dynamic-command marker. **ASSUMED:** such a script could privately launch a compiler; I found no additional release compile missed this way. At lines 488–506 the helper sends SIGKILL to the probe's group while the leader is pinned and reaps its direct child. This does not promise reaping of arbitrary grandchildren or containment of descendants that change groups. The owned same-group timeout and cancellation tests passed.
- **OBSERVED — no-macro behavior and diagnostics.** I independently compared Tizen RPM 4.14.1 expansions against `d690b3a1` for x86_64, aarch64 and armv7l under both T and D toolchain configurations, with default switches and no project macro. All six comparisons matched in build, install and install-post after removing blank lines and the documented notice. The author's matrix reports 144 unset-macro comparisons. I reran all ten 203 tests; all passed, including double cancellation, bounded terminal output with the full violation file, and valid profile controls. Manifest status and gate timing are at `packaging/clang-bolt-helper.py:172,849–863`.
- **OBSERVED — qualification status.** The archived remote receipt shows the new release head and the previous QB-only test head after the test-branch push timed out. Those are the recorded heads at the time of the report. No fresh 203 QB package result was used to reach this verdict.

not ready
