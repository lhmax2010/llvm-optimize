# Refresh LLVM PGO and BOLT profiles

Follow the [new-host guide](../../tools/skills/tizen-llvm-offline-profile/references/new-host.md) to stage the source, both snapshots and all 23 training inputs. Refresh when the LLVM version, source tree, recipe, snapshot toolchain identity, build configuration, snapshot, ordered compiler flags or ordered training identity changes. The toolchain identity uses compiler and binutils RPM versions from verified snapshot primary metadata. When package versions are unavailable, the pinned snapshot ID, its primary metadata digest when recorded, and the separate build.conf digest provide the refresh locks. Investigate and requalify a failed gate. Use independent T and D profile pairs.

## Run or resume generation

After validating the site configuration and preflight, run T and D in sequence. The driver uses a separate systemd worker for each stage and checks earlier artifact hashes before resuming. Keep the same configuration and output directories for resume. Preserve partial receipts before addressing any interrupted stage.

```sh
python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" generate --project T
python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" generate --project D
```

| Stage | Expected output | Planning estimate |
| --- | --- | --- |
| G1 instrumented build | GBS export, root sentinel, IR-instrumented clang, matching llvm-profdata and a G1/G4 compile flag receipt | 30–65 minutes |
| G2 IR training | Compile ten preprocessed LLVM sources for armv7l and aarch64, plus three synthetic sources (23 runs). A separate smoke compile runs first, and its profraw stays out of G3. | Several minutes |
| G3 merge | Hashed clang.profdata | Several minutes |
| G4 PGO build | PGO compiler and product log with checkpoint hashes, driver gate and nonempty runtime audit | About 75 minutes in a measured Base-Dev run |
| G5 BOLT tools and relink | Post-reconfigure Ninja gate, relocatable input, tool and loader receipts | Depends on reusable G4 objects |
| G6 BOLT training and merge | Single-threaded instrumentation, then the same ten LLVM inputs for both targets and three synthetic inputs (23 runs) to produce clang.fdata | About six minutes in a measured Base-Dev run |
| G7 BOLT match | Rewritten Clang and N/M/S/U/Q, R and S/N | A few minutes |
| G8 stage the pair | XZ assets, version-bound manifest and separate provenance receipt | A few minutes |

Both G1 and G4 start from the same pinned project RPM optimization flags. Before
G2, compare the G1 Ninja compile options to a configure-only G4 preview derived
from the RPM-expanded spec. The G1 receipt stores differences by compile output
and records debug differences separately. Fix discrepancies and regenerate G1
before training. See the [gate details](../../tools/skills/tizen-llvm-offline-profile/references/gates.md).


Planning estimates exclude downloads and admission waits. Preserve G4 until relink and packaging replay have completed. See [resource admission](../../tools/skills/tizen-llvm-offline-profile/references/resource-budget.md), [the build gates](../../tools/skills/tizen-llvm-offline-profile/references/gates.md) and [common failures](../../tools/skills/tizen-llvm-offline-profile/references/common-failures.md).

```sh
for project in T D; do
  python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" report --project "$project"
done
```

## Integrate and qualify

Use a clean local integration checkout with both projects' Source declarations.
Generate both independent pairs for the same LLVM version, then integrate them
together. The integrating project selects the packaging replay evidence.
The spec and the workflow require nonempty versions and compare them exactly.
The version check runs before CMake and accepts literal versions such as
`22.1.8.1` and `22.1.8~rc1` when both values match.
After a version update, regenerate both pairs or explicitly disable PGO for
that build. The version failure is an intentional refresh reminder.

```sh
python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" integrate --project T
for project in T D; do
  python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" verify --project "$project"
done
```

Verification expands the spec for three architectures, tests the profile selection and helper argv, checks asset hashes, runs the configured helper suite and replays packaging after BOLT. Qualification then requires:

1. Pass the G7 BOLT match gate with `-stale-threshold=5` and both R and S/N at most 5%. Every package build using BOLT rechecks the gate.
2. Run both T and D QB builds on their matching generation snapshots and save the gate results for the integration revision.
3. Run the [compile-time benchmark protocol](../../tools/skills/tizen-llvm-offline-profile/references/qualification.md#compile-time-benchmark) using the tested packages and record object comparisons.

A successful generation is reported by `host_verify.py` as RUN PASS. Use the [qualification reference](../../tools/skills/tizen-llvm-offline-profile/references/qualification.md) to track QB and benchmark results separately. Use [project and snapshot rules](../../tools/skills/tizen-llvm-offline-profile/references/per-project.md) to pick the correct QB inputs. Keep the same Gerrit Change-Id for subsequent patch sets.

## Hand off

Record the results in the [maintainer report template](../../tools/skills/tizen-llvm-offline-profile/references/report-template.md). On a download-only host, return the report and checked artifacts locally. Authorized release maintainers handle QB and Gerrit. The driver can run in dry-run mode for planning and fixture validation. A new host's first real package run still requires its own GBS and gate evidence.

## Declare external fixes before release

List each required fix in another package in the LLVM commit message and in the
release record. Identify the change, the minimum fixed source revision, and the
per-project snapshots that contain it. Before merging, verify the actual package
and revision in the Base-Toolchain and Base-Dev snapshots and in the Base URLs of
their Unified consumers. For a packaging-time dependency, check the build
worker's installed version and the resulting artifact as well as the published
repository. For example, the ARM acceleration packages require the patchelf
[PIE program-header fix](https://review.tizen.org/gerrit/c/platform/upstream/patchelf/+/364303)
when they rewrite the interpreter of the PGO+BOLT clang. The version of patchelf
installed later in a Unified worker does not identify the tool that wrote its
clang-accel binary.

## Verify the released ARM acceleration packages

For each released Base and its Unified consumers, record the snapshot ID and
the checksum and source revision of both clang-accel RPMs. Extract
`/emul/usr/bin/clang-22` from each RPM into the verification workspace and run:

```sh
python3 -B "$WORKSPACE/host_verify.py" audit-accel --workspace "$WORKSPACE" \
  --aarch64-elf "$WORKSPACE/accel/aarch64/emul/usr/bin/clang-22" \
  --armv7l-elf "$WORKSPACE/accel/armv7l/emul/usr/bin/clang-22"
```

Both binaries must pass. The audit compares the virtual address in `PT_PHDR`
with the virtual address obtained by mapping `e_phoff` through its covering
`PT_LOAD`. The command records both results in the host report.

In an ARM build root for each target, install the published accelerator RPMs
from the verified Base snapshot. Run the same compiler wrapper used by a
downstream build. Save the complete version and compile output and verify that
the object has the target ELF machine. Use a separate output directory for each
architecture and run these commands inside its build root. Set `TARGET_TRIPLE`
to `aarch64-tizen-linux-gnu` for aarch64 or
`armv7l-tizen-linux-gnueabi` for armv7l:

```sh
clang --version
printf '%s\n' 'int f(void) { return 0; }' > accel-smoke.c
clang --target="${TARGET_TRIPLE:?}" -c accel-smoke.c -o accel-smoke.o
readelf -hW accel-smoke.o
```

Record the two checks for each architecture in the release record. Investigate
any PHDR failure, nonzero wrapper exit, or wrong object target before promoting
the Base snapshots to Unified.

## Before QB after GCC or libstdc++ changes

For each pinned snapshot, check the x86_64 libstdc++-devel NVR and extracted header digest alongside the compiler and binutils identities. Run the [60-source precheck](../../tools/skills/tizen-llvm-offline-profile/references/header-precheck.md) before QB with a candidate include directory, staged sysroot or verified local RPM.

```sh
python3 -B "$SKILL/scripts/header_precheck.py" --task246 "$TASK246" --headers "$NEW_HEADERS" --output "$WORKSPACE/header-impact.json" --log-dir "$WORKSPACE/header-logs"
```

A change above 5% of comparable D branch weight recommends refreshing the pair. Review the full-D fraction and distinct PGO mismatches as well. Identity changes still require a refresh. Keep the actual BOLT limits unchanged. On G7 failure the build log prints N, S, R, S/N and up to 200 function names from the same rewrite.

## Pending candidate (January)

Freeze the current Batch 2 release defaults, including the ordered 23 training rows and existing BOLT optimization options. Keep T and D separate. The following changes require a new release decision.

- Compare the 38-row experimental E3 workload with E6 additions weighted by QB workload, preserving independent holdouts. Use the same ordered plan for IR and BOLT. The 245 plan assigns 8, 8, 7 and 7 inputs to fluoride, grpc, coreclr and emulator-kernel respectively. The [task247 experiment](../bolt/247_candidate.md) used all 68 rows. With safe ICF, L6/E was 0.96544 on Tizen177 and 1.00268 on single-core Chromium. These are diagnostic results under powersave with performance EPP. Prioritize L6 for a performance-governor rerun and retain E as the fallback.
- Compare E's `-icf=safe` with B's `-icf=1` and the current baseline. Retain ext-tsp, cdsort, splitting, single-threaded BOLT and use-old-text. Exclude use-gnu-stack. Use the task245 evidence and the paired task247 E/L6 Chromium and Tizen measurements, including noise and binary size.
- Require both Ninja PGO checks, R and S/N at most 5%, strip load equivalence, runtime audit, one RW PT_GNU_STACK and correct PHDR mappings. Regenerate T and D on Native Server, run Base, Unified and ARM accelerator QB, compare package builds and prepare a new LLVM change. Refresh again with the new libstdc++ headers after the GCC from_range integration.
