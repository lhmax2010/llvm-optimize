# Refresh LLVM PGO and BOLT profiles

Follow the [new-host guide](../../tools/skills/tizen-llvm-offline-profile/references/new-host.md) to stage the source, both snapshots and all 23 training inputs. Create a refresh when the pinned LLVM version, source tree, recipe, toolchain, build configuration, snapshot, ordered flags or training identity changes. Investigate and requalify a failed gate. Use independent T and D profile pairs.

## Run or resume generation

After validating the site configuration and preflight, run T and D in sequence. The driver uses a separate systemd worker for each stage and checks earlier artifact hashes before resuming. Keep the same configuration and output directories for resume. Preserve partial receipts before addressing any interrupted stage.

```sh
python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" generate --project T
python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" generate --project D
```

| Stage | Expected output | Planning estimate |
| --- | --- | --- |
| G1 instrumented build | GBS export, root sentinel, IR-instrumented clang and matching llvm-profdata | 30–65 minutes |
| G2 IR training | Smoke receipt and 23 nonempty profraw files | Several minutes |
| G3 merge | Hashed clang.profdata | Several minutes |
| G4 PGO build | PGO compiler, product driver-gate log and nonempty runtime audit | About 75 minutes in a measured Base-Dev run |
| G5 BOLT tools and relink | Post-reconfigure Ninja gate, relocatable input, tool and loader receipts | Depends on reusable G4 objects |
| G6 BOLT training and merge | Single-threaded instrumentation, 23 inputs and merged clang.fdata | About six minutes in a measured Base-Dev run |
| G7 BOLT match | Rewritten Clang and N/M/S/U/Q, R and S/N | A few minutes |
| G8 stage the pair | XZ assets, provenance and UNQUALIFIED manifest | A few minutes |

Planning estimates exclude downloads and admission waits. Preserve G4 until relink and packaging replay have completed. See [resource admission](../../tools/skills/tizen-llvm-offline-profile/references/resource-budget.md), [the build gates](../../tools/skills/tizen-llvm-offline-profile/references/gates.md) and [common failures](../../tools/skills/tizen-llvm-offline-profile/references/common-failures.md).

```sh
for project in T D; do
  python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" report --project "$project"
done
```

## Integrate and qualify

Use a clean local integration checkout with both projects' Source declarations. Each command integrates one independently generated pair while preserving the other project's rows. Review the resulting combined manifest and the selected Source identities before QA. Keep the generated manifest UNQUALIFIED until product qualification.

```sh
for project in T D; do
  python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" integrate --project "$project"
done
for project in T D; do
  python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" verify --project "$project"
done
```

Verification expands the spec for three architectures, tests the profile selection and helper argv, checks asset hashes, runs the configured helper suite and replays packaging after BOLT. Use the [qualification reference](../../tools/skills/tizen-llvm-offline-profile/references/qualification.md) for the QB-only status exception, package and tuning checks, and the combined release and READY upload. Use [project and snapshot rules](../../tools/skills/tizen-llvm-offline-profile/references/per-project.md) to pick the correct QB inputs. Keep the same Gerrit Change-Id for subsequent patch sets.

## Hand off

Record the results in the [maintainer report template](../../tools/skills/tizen-llvm-offline-profile/references/report-template.md). On a download-only host, return the report and checked artifacts locally. Authorized release maintainers handle QB and Gerrit. The driver can run in dry-run mode for planning and fixture validation. A new host's first real package run still requires its own GBS and gate evidence.
