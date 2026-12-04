# Refresh LLVM PGO and BOLT profiles

Use the offline refresh workflow after an LLVM version, compiler source tree, package recipe, build configuration, snapshot, ordered flag or training-input change. A failed gate also requires investigation and requalification. Compare the recorded inputs first. A helper-only diagnostic or formatting change can leave the compiler inputs unchanged. Always keep the Toolchain (T) and Base-Dev (D) profiles and build snapshots distinct.

## Prepare the workspace

Use a Linux build host with a systemd user manager, Python 3.11+, Git, GBS, Bubblewrap, the matching LLVM tools and Tizen RPM 4.14.1 for static checks. Give each project a pinned generation snapshot and use the same snapshot for its QB. Save an original `build.conf`, its SHA-256, the GBS configuration and the training corpus. Extract the target snapshot's libstdc++ development headers into each training sysroot and keep the compiler resource directory. Keep all mutable paths under a dedicated workspace. Configure `user.name` and `user.email` at repository scope and check for overrides from the environment.

Set `WORKSPACE`, `SKILL`, `REFRESH_CONFIG`, `OLD_INPUTS`, and `NEW_INPUTS` to absolute paths. Copy the skill's `config.example.json` for each project and fill in the pinned source, ordered argv, tool paths and output roots. Start the site configuration from [refresh.example.json](../../tools/skills/tizen-llvm-offline-profile/refresh.example.json). For each native build, give the driver the pinned staging checkout, build root, project name, package NVR, upstream branch/tag and ordered RPM definitions. The actual GBS action in the project's pipeline configuration must match the generated tar-mode command from the dry run. Preparation commands may stage the profdata before that action. Use separate instrumented and PGO roots, each fresh on the first run.

```sh
/usr/bin/python3 -B "$SKILL/scripts/refresh.py" check \
  --previous "$OLD_INPUTS" --current "$NEW_INPUTS"
/usr/bin/python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" \
  preflight --project T
/usr/bin/python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" \
  generate --project T --dry-run
```

The input identity JSON records `llvm_version`, `source_tree`, `recipe_sha256`, `build_conf_sha256`, `snapshot`, `compiler_flags` (an ordered array) and `training_sha256`. Supply `--failed-gate NAME` for each gate requiring requalification. Preflight checks the resources, configuration hash, project identity, packaging text and training sysroots. Dry-run prints all eight stage plans, native GBS commands and admission settings without starting the builds.

## Generate and verify both pairs

Run `generate --project T` and `generate --project D` in turn. Use the same command to resume after fixing a setup error and preserving any incomplete stage's evidence. The existing pipeline hashes every checkpoint artifact before reusing it. A product gate failure stops generation. Use `report --project T` or `report --project D` to inspect the state and first failing log. Each project writes a separate JSON status history. An optional dedicated evidence checkout can commit, fetch, rebase and push snapshots on state transitions.

| Stage | Expected output | Planning estimate |
|---|---|---|
| G1 instrumented build | Native tar export, staged source tree, controlled root preflight and instrumented Clang | About 30–65 minutes |
| G2 training | One single-input smoke receipt and 23 separate nonempty training profiles | Several minutes |
| G3 merge | Hashed `clang.profdata` | Under several minutes |
| G4 PGO build | PGO Clang, zero Ninja gate violations and passed runtime dependency audit | About 75 minutes at 4/4/1 on the measured Base-Dev build |
| G5 BOLT tools and relink | `clang-with-relocs`, tools, runtime archive and in-root loader receipts | A few minutes with a retained graph |
| G6 instrument and train | Single-threaded BOLT instrumentation, 23 samples and merged `clang.fdata` | About six minutes in the measured Base-Dev run |
| G7 BOLT match | Qualified rewritten clang and stale-count receipt at threshold 5 | A few minutes |
| G8 package the pair | Compressed assets and an `UNQUALIFIED` project manifest | A few minutes |

The estimates describe local runs with warmed snapshots and staged inputs. Admission, downloads and a cold build tree can add time. Each worker uses swap 0, CPUQuota 800%, Nice 10, CPUWeight 50 and idle I/O. Complete builds reserve 8 GiB and require at least 10 GiB in the worker, with a 20 GiB cap. Use 4/4/1 at 14 GiB and above, otherwise 2/2/1. Light stages reserve 4 GiB, cap at 6 GiB and run serially. G5/G7/G8 reserve 4 GiB and require at least 8 GiB. G6 reserves 2 GiB and requires at least 16 GiB, with one BOLT instrumentation thread. Keep at least 336,578,967,135 bytes free for complete builds. The 40 GiB disk watchdog stops the current worker. Only explicitly configured private build trees are eligible for cleanup. For a systemd-confirmed cgroup OOM in G5/G7/G8, keep the failed logs and partial outputs, wait for more available memory, and retry once. Configure the private paths that G5 may leave on interruption. An unchanged product error remains fatal.

The GBS adapter exports the prepared commit with GBS, prepopulates the tar-mode `local/sources` directory, and initializes the build root with a disposable spec that exits at `%build`. It checks the marker and exact controlled exit in the live or archived RPM log, then restores the original spec. A missing sentinel or an early preparation failure blocks the real build. G5 resolves the full loader list inside the same read-only build root and checks each SONAME against the approved Toolchain receipt. An external, unresolved or unexpected path is a failure.

## Integrate, qualify and upload

Run `integrate --project T` and `integrate --project D` from clean project integration checkouts whose recipes already declare both project Source names. Integration creates a local commit, preserving the other project's rows. It validates compressed and expanded SHA-256 and lengths, the three-architecture RPM expansion, all eight selected helper argv cases, Python compilation, helper tests, the absent-project fallback fixture and product ELF packaging replay. Point `verification.strip_replay` at the existing packaging replay runner with the qualified ELF, ordinary ELF, installed root and build directory. The product gate checks loaded ELF equivalence after stripping. Keep the standard 5% BOLT coverage limit and the helper's diagnostics.

Run `verify --project T` and `verify --project D` on the exact local candidate. Use a separate test-only commit for QB if the project needs PGO enabled or an unqualified manifest accepted. Record package and benchmark results for both projects using the pinned snapshots before promoting the whole manifest to `READY`. Review the final diff, leave the test-only commit out of the release, and upload through the authorized branch and review process. For an incomplete project, use the already reviewed fallback commit, which keeps normal options when that project has no row and rejects corrupt or inconsistent rows. An optional ISO-8601 `deadline` stops new work at the next admission check. The driver can record a reviewed fallback locally, or publish it if `fallback.publish` is explicitly enabled and the remote head still equals the approved parent. Never treat the presence of a fallback result as successful PGO qualification.

The refresh driver has been exercised with dry runs and fixtures. Verify site-specific command paths and adapters before the first authorized full run.
