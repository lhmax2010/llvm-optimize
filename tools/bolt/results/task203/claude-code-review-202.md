# Tizen llvm Batch 2: confirmation review of rounds 201 and 202 (claude-code)

**Verdict: ready to upload.** I found no blocking or major issues. There are two minor findings and one nit, none of which blocks the upload. Before merge, the four QB builds named in the 202 report must still pass.

Scope: correctness only, read-only.

| Commit | Hash | Base |
|---|---|---|
| Previously reviewed release | `75ba111088926a9c08771d30e5888d9896299041` | |
| New release | `ada4be696e5d4553d592f5cf8ecadf31b8522a81` | `d690b3a1…` |
| READY | `3c113c1652788ce6f6d73927a350bc0a8e9a0bc8` | ada4be69 |
| QB-only test | `be219ef577ad4e18e30c196de711c601846ec3dd` | ada4be69 |

Evidence tags:
- **OBSERVED** means I ran it or read it in the code during this review.
- **ASSUMED** means I inferred it and did not run it.

Line numbers refer to ada4be69.

## What I ran

- **Exports.** `git archive` exports of all four trees into the scratchpad, plus `git diff --stat` for each layer.
  - The worktrees `archive/task202/release` (index) and `archive/task202/qb` hold the same content as ada4be69 and be219ef5. Verified with `diff -r` and `git diff --cached`.
- **Author suites, run against the exported release helper:**

  | Suite | Result |
  |---|---|
  | `test_driver_gate` | 8/8 |
  | `test_final_fixes` | 8/8 |
  | `test_pgo_review` | 30/30 |
  | `test_product_fixtures` | 4/4 |
  | `test_review_boundaries` | 8/8 |
  | `test_default_policy` | 3/3 |

  - The total is 61/61, which matches the report's 42 + 3 + 8 + 8.
  - Three tests need a git checkout. I ran those against the release worktree.
  - I did not rerun `test_archive_retry_existing`: the converter is unchanged since 75ba1110 and passed 5/5 in my round-200 run.
- **Driver probes.** 34 of my own adversarial Ninja rows, run through `scan_pgo_commands` with:
  - the real Tizen clang 22.1.8 (`archive/task198/verify/installed-fixture`);
  - the real T profdata.

  I repeated the set with `SIGCHLD` set to `SIG_IGN`, and ran one probe that cancels in the middle of the driver pool. Every probe was driver-only `-###`, so nothing was compiled.
- **rpmspec matrix.** My round-200 tool, rerun with Tizen RPM 4.14.1: baseline d690b3a1 against ada4be69.
  - 540 cases: 3 arches × 18 bcond combinations × `_toolchain` on/off × 5 macro values.
  - Each case expands `%{__spec_install_post}` through a probe subpackage.
- **Light checks.**
  - Manifest selection and status probes on all three trees.
  - Tizen `ninja --version`, which gives 1.13.1.
  - A check that `-###` with `-MJ` or `-gen-cdb-fragment-path` writes no files.

## 1. Scope of 75ba1110 → ada4be69: OK (OBSERVED)

`git diff --stat` shows two files: `packaging/clang-bolt-helper.py` (+395/−105 across both files) and `packaging/llvm.spec` (26 lines). Every hunk maps to a listed item:

| Item | Where |
|---|---|
| Row status must equal document status. Selection uses the document status. | helper `:152`, `:170` |
| Build-directory reuse | `prepare_pgo` receipt check, helper `:226-238`. A separate `build-pgo` directory, `llvm.spec:14`, `:38`, `:453`, `:458-459`, `:728`, converter paths `:898-910`, and post hooks `:1188`, `:1197`. |
| Ninja: non-default and zero-input targets | `ninja_graph`, helper `:584-637` |
| Ninja: driver dry run | `clang_dry_run`, `clang_option_occurrences`, `clang_pgo_job`, `ambiguous_compiler`, `planned_runtime_drivers` and `scan_pgo_commands`, helper `:304-575`. It also recognises `cmake -E env` and Ninja/compdb `cd` prefixes. |
| Provider audit | helper `:754-860`. The i386 exemption is removed and the x86_64 provider gets a member, symbol and section allow-list. |
| `RPM_BUILD_ROOT` labels | helper `:670` |

- Nothing else changed: there are no edits to the converter, the manifest, `compiler-rt`, `openmp` or the ARM paths.
- The commit message matches the code, including:
  - the separate PGO build directory;
  - driver dry runs on every compile edge;
  - "manifest ships unqualified";
  - "invalid values rejected even with `_without_clang_pgo`".
- **READY layer.** `3c113c16` changes one manifest line (`"status": "READY"`). No row carries its own status, so the new rule that row status must match the document needs nothing else.
- **QB layer.** `be219ef5` keeps only two things: the `_toolchain` → T/D inference (`llvm.spec` +7 lines) and UNQUALIFIED acceptance (helper `:170`).

## 2. Driver-based gate: sound (OBSERVED unless marked)

**Same driver, arguments, working directory and environment.**
- `compiler_invocation` (`:307-327`) returns the command's own compiler token, its remaining argv and any `VAR=value` prefixes. It accepts only `env`, `ccache`, `sccache`, `cmake -E env` and `cmake -E __run_co_compile … --` in front of the compiler. Anything else that still looks like a compiler call is rejected by `ambiguous_compiler`, including `sh -c`, `env -u` and `cmake -E env --unset`.
- `clang_dry_run` (`:337-345`) runs `[compiler, '-###', *args]` with:
  - the edge's working directory, after applying `cd` segments;
  - `os.environ` plus the prefix assignments;
  - `LC_ALL=C`.

  A relative compiler path resolves against that directory. A bare name resolves through the merged `PATH`.
- The gate rejects:
  - `CCC_OVERRIDE_OPTIONS`;
  - unexpanded `@rsp` arguments;
  - `-cc1`;
  - `--config`;
  - `--driver-mode=`;
  - reproducer and serialized-diagnostics side effects;
  - pre-planted marker tokens.

  The default `clang.cfg` next to the binary applies to both the gate and the real compile.

**Job requirements.**
- A main compile must produce exactly one `-cc1` frontend job (`:399`).
- That job must carry exactly one `-fprofile-instrument-use-path=` equal to the selected absolute path, plus one `-fprofile-instrument-use=`.
- No other profile or coverage option may appear in any job (`:559-560`).
- The profile option must appear exactly once on the driver command line, and the driver's own parser must classify it as an option, not as another option's operand (`clang_option_occurrences`, `:348-368`).
- Results:
  - Driver errors are rejected (`:395`).
  - Edges with no `-cc1`, assembler or linker job are rejected (`:404`).
  - Multiple `-cc1` jobs are rejected, which covers `-save-temps` and two sources.
  - A C/C++ compile-rule edge without a frontend job is rejected (`:572`).

**Probe results with the real driver.** The gate:
- passes:
  - a normal compile;
  - `ccache`;
  - `cmake -E env FOO=1`;
  - `cd sub && … ../a.cpp`;
  - compile+link with the profile;
  - a runtime compile without the profile;
  - a link carrying the approved option.
- rejects:
  - `-fno-profile-instr-use` after the approved option;
  - `-Xclang -fprofile-instrument-use-path=` with either a different path or the same path;
  - adding `-fprofile-instr-generate` or `-fprofile-sample-use`;
  - a duplicate approved option;
  - a relative spelling of the profile path;
  - a second compile without the profile in the same edge;
  - `sh -c`;
  - `env -u`;
  - a `CCC_OVERRIDE_OPTIONS=` prefix;
  - `-save-temps`;
  - two sources;
  - `-fsyntax-only` without the profile;
  - a runtime compile with the profile;
  - `.S` with the profile;
  - a link with `-fprofile-instr-generate`;
  - compile+link without the profile;
  - a missing input;
  - `clang-cl`;
  - `--driver-mode=cl`;
  - `-c` on an object input.
- The 13 operand-consuming spellings from Codex round 201 (`-fdebug-compilation-dir -fprofile-instr-use=/p` and others) are rejected, per `test_driver_gate` 8/8.

The fast path at `:419` skips the parser query only when the driver already emitted the exact path and the single profile token is the approved spelling. Every other way of supplying a profile path (`-Xclang`, other `-fprofile*` tokens) adds a second index and forces the parser query. A config file applies equally to the real compile. I found no way to reach a pass without a real `-cc1` path match.

**Runtimes, assembler and links.**
- Runtime and assembler-only invocations must have no profile options, emitted options or LTO profile paths (`:554-557`). The runtime classification by path is unchanged from 75ba1110.
- The link rule is unchanged: at most `required` or `required*2`, and LTO profile paths must equal the selected file (`:566`).

**Parallelism, time budget, cancellation and timeout.**
- At most 4 threads (`:537-538`), each running one short `-###` child.
- Identical (driver, argv, environment, working directory) keys are probed once (`:535`), then every Ninja row is checked against its result.
- The 120 s deadline is shared by graph extraction, the scan loop and every child (`timeout=remaining`). A child that times out becomes an error, and the post-pool `require` (`:540`) then raises.
- `ninja -t commands -s` exists in the Tizen ninja 1.13.1.
- The author measured 22.96 s for the G4 compdb replay: 21,983 rows and 6,448 unique drivers.
- On cancellation, the exit status is correct (`cli()` returns 128+signal), but the report is noisy; see N2.

**Pre-build inputs.**
- Ninja outputs that don't exist yet are replaced by an empty placeholder with the same suffix (`:385-388`). Inputs that are missing and not in the graph keep their real driver error.
- The fallback to the configured bootstrap clang applies only to runtime edges whose driver is the not-yet-built `bin/clang` or `bin/clang++` (`:441-463`, `:516-521`).
- A main compile never takes the fallback. With an unbuilt driver it fails with `OSError`, then is rejected.

## 3. Other round-201 fixes: correct and tested (OBSERVED)

**Build-directory reuse.**
- PGO builds use `build-pgo` and Batch 1 uses `build`. The `build-pgo` name never appears in a non-PGO expansion (matrix check).
- `prepare_pgo` (`:226-238`):
  - If a valid receipt exists, its build path and profdata SHA256 must match.
  - If no receipt exists, any configured-build marker (`build.ninja`, `CMakeCache.txt`, `CMakeFiles`, `.ninja_log`, `.ninja_deps`) forces a clean directory.
- Both `clean_pgo_outputs` and the `%install` failure trap keep `state.json`, so a profdata change is still caught after cleanup.
- `test_final_fixes` covers rejection before and after cleanup, and re-preparing with the same profdata.

**Provider archive.**
- The exemption now applies to `libclang_rt.profile-x86_64.a` only, in the exact resource directory.
- The audit reads `readelf -W -h -S -s -d` (`:885`), so symbols are present. It requires:
  - every `UND` symbol to be either in the external allow-list, or in the internal list and defined in the archive (`:854-857`);
  - an exact member set (`:858-859`);
  - no `_llvm_prf_` sections except `InstrProfilingValue.c.o:__llvm_prf_vnds`.
- The real provider passes; the reviewer's `__llvm_profile_unexpected_dependency`, an extra dependency and an instrumented member are rejected (tests).
- A large defined symbol whose size readelf prints in hex fails the symbol regex. If such a symbol is also referenced as `UND`, the audit fails closed.

**Row status against document status.** The manifest probe on all three trees gives:

| Tree | Results |
|---|---|
| Release | All four mappings rejected, with "expected READY". A READY row in an UNQUALIFIED document is rejected as a mismatch. |
| READY | All four accepted. An UNQUALIFIED row in a READY document is rejected. |
| QB | All four accepted. A READY row in an UNQUALIFIED document is rejected. |

This resolves my round-200 follow-up F2.

**`RPM_BUILD_ROOT` labels.** `:670` now prints `(actual, expected)`, which fixes my round-200 N1.

## 4. No-macro path (Batch 1): unaffected (OBSERVED)

The 540-case matrix gives the same classification as round 200:

| Arch | Result |
|---|---|
| aarch64, armv7l | 180/180 identical to d690b3a1 for every macro value, `%{__spec_install_post}` included |
| x86_64, no macro | 24 identical. 12 differ only by `echo 'PGO_PROFILE_FALLBACK: …'` (the `clang_pgo`-on cases with `llvm_speedup` at its default). |
| x86_64, T/D | Only the 12 `llvm_speedup`-default cases with `clang_pgo` on go PGO, using `build-pgo` throughout. The other 24 are identical to baseline. |
| x86_64, invalid or empty value | Configuration error before CMake: 72 cases |

The only use of `build` in the PGO expansions is a comment. No helper path is hard-coded to `build/`.

## 5. Regressions in error paths, cleanup and subprocess handling

I found no status regressions. The new subprocess path differs from `call()` in two ways; both still fail closed:

### N1 · Minor · OBSERVED · `clang-bolt-helper.py:341`

**Driver probes bypass `call()`'s SIGCHLD handling.**
- `call()` resets an inherited `SIGCHLD=SIG_IGN` (`:1263-1266`, and the comment at `:1282`). `clang_dry_run` calls `subprocess.run` directly.
- Under `SIG_IGN`, Python reads the exit status as 0. I reran all 34 probes under `SIG_IGN`:
  - Nothing that should fail passed, because a driver error emits no jobs.
  - The valid link with the approved option was falsely rejected ("could not classify"), because `clang_option_occurrences` requires `bool(status) == bool(diagnostics)`.
- If the environment ever ignores SIGCHLD, PGO builds would fail with a misleading diagnostic.
- The children are also outside the session tracking. They are short-lived `-###` runs bounded by the deadline.

**Fix:** in `verify_pgo_ninja`, on the main thread, save `SIGCHLD`, set `SIG_DFL` around `scan_pgo_commands`, and restore it in `finally`. Optionally record the original disposition, as `call()` does.

### N2 · Minor · OBSERVED · `clang-bolt-helper.py:532`, `:654`

**Cancellation inside the driver pool becomes per-edge "violations".**
- `inspect` catches the `GateError` that `check_cancel()` raises, so each pending row gets the reason `CANCELLED: …`.
- `scan_pgo_commands` returns normally, and `verify_pgo_ninja` prints one `PGO_NINJA_REPORT` JSON line with every violation and its full command.
- Probe: 40 rows gave 40 violations and 14 kB. A real cancel during a full graph would write a line of tens of MB (6,448 unique drivers, 21,983 rows), ASSUMED from about 2 kB per command.
- The exit status is still 128+signal through `cli()`, so this affects diagnostics only. The old scanner let the cancel exception propagate directly.
- The same log-size issue applies to a genuine mass failure, such as every main compile rejected for a path-spelling mismatch. That part predates this change.

**Fix:** call `check_cancel()` immediately after the pool (`:540`) before building violations. Print at most the first 50 violations plus the count, and keep the full report in the retained `ninja-*` log directory.

### N3 · Nit · OBSERVED · `clang-bolt-helper.py:171`

**Misleading status message.** The message still says "selected profile row status is …", but the value is now the document status. Reword it to "manifest status is …".

## Non-blocking follow-ups

1. **Gate timing in QB.** Record wall time and `sched_getaffinity` for both gate calls (pre-build and after the BOLT reconfiguration), and the pass counts.
   - The 22.96 s replay used 4 workers on a 20-CPU host, about 14 ms per driver call.
   - A 1-2 CPU worker would need about 45-95 s for the same 6,448 drivers before graph extraction, against 120 s (ASSUMED).
   - If the margin is tight, scale the budget by unique driver count.
2. **Gerrit comment draft.** No round-202 draft is published. The round-201 draft (`tools/bolt/results/task201/gerrit-comment-draft.txt`) still lists the round-201 counts and does not mention the driver dry run or its 8 fixtures. Refresh it before posting.
3. **Commit message layout.** There is no blank line between "…after the BOLT reconfiguration." and "Audit executable and shared ELF files…". Style only.
4. **Path spelling.** The gate compares the literal `$PWD`-based profdata path against a `resolve()`d path, which matches only when the build path has no symlinks. The author already lists this; it is unchanged and fails closed.
5. **Placeholder outputs.** Generated `-o` operands are replaced by the scratch placeholder, so driver-reported outputs point into `pgo-profiles/ninja-*`. Runtime classification therefore relies on the Ninja row's output, file and working directory. That is sufficient today; a comment would help.
6. **`-E` and `-fsyntax-only` edges** count as main compiles and need the profile. That is correct for the replayed graph, where there were 0 violations, but worth noting if new preprocessing custom commands appear.

## Verdict

**Ready to upload.** Before merge, the four QB builds named in the 202 report must still pass: T and D, each with PGO+BOLT and as a no-macro control. READY must merge before any project sets `%llvm_pgo_project`.
