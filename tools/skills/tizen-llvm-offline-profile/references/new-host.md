# Set up a new Linux refresh host

## Quick path

```sh
mkdir -p -- "$WORKSPACE" && (test -s "$WORKSPACE/host_verify.py" || (curl -fsSL https://raw.githubusercontent.com/lhmax2010/llvm-optimize/bolt-v4/tools/skills/tizen-llvm-offline-profile/scripts/host_verify.py -o "$WORKSPACE/host_verify.py.part" && mv -- "$WORKSPACE/host_verify.py.part" "$WORKSPACE/host_verify.py")) && python3 -B "$WORKSPACE/host_verify.py" setup --workspace "$WORKSPACE" --llvm-source "$LLVM_SOURCE" --llvm-revision "$LLVM_REVISION" --t-snapshot "$T_SNAPSHOT" --d-snapshot "$D_SNAPSHOT" --name "$MAINTAINER_NAME" --email "$MAINTAINER_EMAIL"
python3 -B "$WORKSPACE/host_verify.py" dryrun --workspace "$WORKSPACE"
python3 -B "$WORKSPACE/host_verify.py" run --workspace "$WORKSPACE" --project "$PROJECT"
```

The maintainer supplies the literal values for `WORKSPACE` (absolute canonical path), `LLVM_SOURCE` (authorized HTTPS or SSH URL, or an absolute local checkout inside that workspace), `LLVM_REVISION` (full commit ID), `T_SNAPSHOT`, `D_SNAPSHOT`, `MAINTAINER_NAME`, `MAINTAINER_EMAIL`, and `PROJECT` (`T` or `D`). Use the three commands in order and stop after the first nonzero exit. For a host verification handoff, the maintainer sends just the first two commands. The third command is the production generation run for the project the maintainer names.

For the ClineSR or Native Server verification, set `LLVM_REVISION=67192b4ef0f409fe1853cb4f503f40ac4acebda0`
from Gerrit `refs/changes/11/365211/2`. The launcher fetches that ref when the pinned commit
is missing and verifies its commit ID. Run setup and dryrun, then paste the report.

Return the printed path and contents of `reports/refresh-verification.md`. The report contains the first failure and points to logs. The bootstrap requires `curl` and Python, and the setup step checks the remaining tooling. The fixed export rule uses an existing local branch or tag in the pinned source history. Setup creates missing `offline-export` and `upstream/<version>` refs at the pinned revision in the private checkouts. It prints the target of each ref. The local tag escapes Git revision operators
as `%7E` for `~` and `%5E` for `^`. The package and manifest keep the literal version. The branch and tag names are for the native source archive export. Setup fails on a conflicting ref.

The same setup command verifies and reuses completed local steps. Phase 1 checks identity, inputs and the eight-stage plan for both projects. Resource shortages appear in the preflight log. The real run prints the reason whenever a stage waits for resources and uses the driver's ten-minute recheck interval.

## Manual reference

The rest of this page explains the individual operations used by the workflow.

## Check host tools

Use a Linux x86_64 build host with a user systemd manager, cgroup v2, Python 3.11 or later, Git, GBS with tar-mode support, Bubblewrap, CMake, Ninja, GNU binutils, RPM including `rpm2cpio`, CPIO, XZ and matching LLVM tools. The static verifier requires Tizen RPM 4.14.1. Keep the LLVM tools and loader matched to the pinned source and build root. The GBS account needs the site's normal build permission and an authorized writable workspace.

```sh
python3 --version
git --version
gbs --version
gbs build --help
bwrap --version
cmake --version
ninja --version
readelf --version
rpmspec --version
rpm2cpio --help
cpio --version
xz --version
systemctl --user show-environment >/dev/null
test "$(stat -fc %T /sys/fs/cgroup)" = cgroup2fs
```

## Download the workflow and workload

Choose an absolute writable workspace. A Native Server session needs access to fetch the GitHub branch. This checkout supplies the skill and all 23 training inputs, independently of the LLVM recipe checkout.

```sh
export WORKSPACE="$HOME/llvm-profile-refresh"
mkdir -p "$WORKSPACE"
git clone --single-branch --branch bolt-v4 --filter=blob:none --sparse \
  https://github.com/lhmax2010/llvm-optimize.git "$WORKSPACE/evidence"
git -C "$WORKSPACE/evidence" sparse-checkout set \
  tools/skills/tizen-llvm-offline-profile \
  tools/bench_inputs/real_tu tools/bench_inputs/real_tu_aarch64 docs/workflow
export SKILL="$WORKSPACE/evidence/tools/skills/tizen-llvm-offline-profile"
python3 -B "$SKILL/scripts/prepare_host.py" training --output "$WORKSPACE/training"
(cd "$WORKSPACE/training" && sha256sum -c SHA256SUMS)
git -C "$WORKSPACE/evidence" rev-parse HEAD
```

The training command generates A, B and C with the fixed recipe, copies the 18 tracked translation units and decompresses the remaining two. It compares all 23 staged files with the byte lengths and SHA256 in [training-set.json](training-set.json). The [corpus reference](training-set.md) gives the exact repository paths and target mapping. Preserve the project notices and pin the downloaded evidence commit in the report.

## Pin snapshots and build tools

Use the same snapshot IDs here and in each project's QB. The values below are the previously tested inputs. Choose later IDs when deliberately changing the generation and QB inputs together.

```sh
export T_SNAPSHOT=tizen-base-toolchain_20261127.122133
export D_SNAPSHOT=tizen-base-dev_20261127.025007
python3 -B "$SKILL/scripts/prepare_host.py" snapshot \
  --workspace "$WORKSPACE" --project T --snapshot "$T_SNAPSHOT"
python3 -B "$SKILL/scripts/prepare_host.py" snapshot \
  --workspace "$WORKSPACE" --project D --snapshot "$D_SNAPSHOT"
sha256sum "$WORKSPACE/projects/T/build.conf" "$WORKSPACE/projects/D/build.conf"
```

On a host without access to the snapshot repository, have a maintainer run this preparation on a permitted host and copy the project directories with their verified receipts.

The snapshot command reads `repos/standard/packages/repodata/repomd.xml`, downloads the `build` and `primary` metadata locations and checks their digests. It unpacks the original `build.conf` and uses the corresponding primary metadata to select and checksum the training RPMs. The target sysroots receive `libstdc++-devel`, `libstdc++`, `libgcc`, `glibc-devel` and `glibc`. The x86_64 Clang RPM supplies its resource headers. Store the checksummed RPMs and the configuration locally before disconnecting. Use `--metadata-only` when the snapshot sysroots have already been prepared by your build service.

Inspect the target-specific `algorithm` and `bits/c++config.h` files. In some snapshots the installation is under `usr/lib64/gcc`. If a newer snapshot relocates resource headers, set `resource_dir` in that project's pipeline file to the exact directory extracted from its Clang RPM.

```sh
for project in T D; do
  find "$WORKSPACE/projects/$project/sysroots" \
    \( -name algorithm -o -name c++config.h -o -name stddef.h \) -print
done
```

## Lay out source and the site adapters

Set `LLVM_SOURCE` to the local or authorized LLVM repository supplied for the refresh. Set `LLVM_REVISION` to the full product recipe revision. Use a separate LLVM checkout for the release integration, two build staging checkouts per project, and separate output and GBS roots. The example assumes the `offline-export` branch and the `upstream/<version>` tag required by your GBS tar export are already available in the supplied repository. Use the real export refs in the generated configuration if they differ. If the export branch is only present as a remote-tracking ref in a staging clone, create a local branch with the same name at that ref.

```sh
export LLVM_SOURCE="$WORKSPACE/provisioned/llvm-recipe"
export LLVM_REVISION=67192b4ef0f409fe1853cb4f503f40ac4acebda0
export LLVM_REF=refs/changes/11/365211/2
git -C "$LLVM_SOURCE" fetch --no-tags origin "$LLVM_REF"
test "$(git -C "$LLVM_SOURCE" rev-parse FETCH_HEAD)" = "$LLVM_REVISION"
export MAINTAINER_NAME="Release Maintainer"
export MAINTAINER_EMAIL="maintainer@example.invalid"
git clone --no-checkout "$LLVM_SOURCE" "$WORKSPACE/source"
git -C "$WORKSPACE/source" checkout --detach "$LLVM_REVISION"
git clone --no-checkout "$LLVM_SOURCE" "$WORKSPACE/release-source"
git -C "$WORKSPACE/release-source" checkout -b profile-refresh "$LLVM_REVISION"
for project in T D; do
  git clone --no-checkout "$LLVM_SOURCE" "$WORKSPACE/projects/$project/g1-source"
  git -C "$WORKSPACE/projects/$project/g1-source" checkout --detach "$LLVM_REVISION"
  git clone --no-checkout "$LLVM_SOURCE" "$WORKSPACE/projects/$project/g4-source"
  git -C "$WORKSPACE/projects/$project/g4-source" checkout --detach "$LLVM_REVISION"
done
for repo in "$WORKSPACE/source" "$WORKSPACE/release-source" \
    "$WORKSPACE/projects/"{T,D}/{g1-source,g4-source}; do
  git -C "$repo" config --local user.name "$MAINTAINER_NAME"
  git -C "$repo" config --local user.email "$MAINTAINER_EMAIL"
  git -C "$repo" var GIT_AUTHOR_IDENT
  git -C "$repo" var GIT_COMMITTER_IDENT
done
```

The example uses the local G1 staging recipe to enable IR instrumentation. It retains the compiler, matching loader, runtime and llvm-profdata, with profile use and BOLT disabled. The staging recipes install the scheduling CMake adapter in both full build roots, and the driver checks the resulting compile, ThinLTO and link values in the RPM logs. For G4 the example stages the G3 profile in the private G4 checkout, writes a private PGO-only mapping for that project at the recipe’s LLVM version. BOLT stays off during G4. Keep the G4 inputs private. They are separate from the release integration checkout.

The [native G5 adapter](../scripts/g5_native.py) uses a private writable GBS root and the pinned CMake cache. It records the original link edge, restores the checked profdata for the second product Ninja scan, and sets the requested job counts when enabling BOLT. It then builds the tools and instrumentation runtime, relinks with relocations, applies the G5 ThinLTO scheduling count, strips debug sections, and stages the ordinary Clang RPM payload for replay. The loader checker runs through a read-only bind of the same root. Review all command paths in the dry-run before production use.

If the local build service retains GBS trees in a namespace with different permissions, substitute its approved in-root launcher in the two G5 command arrays. Keep the actual post-reconfiguration product-gate log and all G5 outputs. Set `g5_ninja_log` when that log is captured separately. Set the native stage's `build_log` to the retained RPM log when GBS does not relay all build output.

## Render and verify configuration

The configuration command reads the pinned source revision, verifies the two build.conf hashes against the receipts and generates separate GBS profiles and pipeline JSON files. The [site example](../refresh.example.json) and [pipeline example](../config.example.json) show the complete structure. The example paths are placeholders. Locate the actual scratch root, tool locations, GBS tar NVR, G5 installed payload, upstream refs and helper verification commands before a real run. Use the observed RPM build paths from your build service.

```sh
export REFRESH_CONFIG="$WORKSPACE/refresh.json"
python3 -B "$SKILL/scripts/prepare_host.py" configure \
  --workspace "$WORKSPACE" --name "$MAINTAINER_NAME" --email "$MAINTAINER_EMAIL" \
  --t-snapshot "$T_SNAPSHOT" --d-snapshot "$D_SNAPSHOT"
printf '{"argv":["%s"],"base_args":[],"env":{}}\n' "$(command -v rpmspec)" > "$WORKSPACE/rpm.json"
```

If Tizen RPM is staged in its own root, put its loader and rpmspec path in `rpm.json`'s argv, and supply the matching `RPM_CONFIGDIR` and macro arguments there. Use RPM 4.14.1 with the real snapshot macros for qualification. Initial configuration is local. Leave the optional evidence remote unset on a download-only host.

Provide a JSON array of actual ordered compiler flags for each pinned recipe as `compiler-flags.json` under its project directory. Use the same representation as the previous release's input receipt. This comparison works with the previous receipt at `previous-inputs.json`. On the first refresh, create that baseline receipt after generation and qualification.

```sh
for project in T D; do
  export PROJECT_DIR="$WORKSPACE/projects/$project"
  python3 - <<'PY'
import hashlib, json, os, subprocess
from pathlib import Path

workspace = Path(os.environ["WORKSPACE"])
project = Path(os.environ["PROJECT_DIR"])
source = workspace / "source"
pipeline = json.loads((project / "pipeline.json").read_text())
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
identity = {
    "llvm_version": pipeline["llvm_version"],
    "source_tree": subprocess.check_output(
        ["git", "-C", source, "rev-parse", "HEAD^{tree}"], text=True).strip(),
    "recipe_sha256": sha(source / "packaging/llvm.spec"),
    "build_conf_sha256": sha(project / "build.conf"),
    "snapshot": pipeline["snapshot"],
    "compiler_flags": json.loads((project / "compiler-flags.json").read_text()),
    "training_sha256": sha(workspace / "training/SHA256SUMS"),
}
(project / "current-inputs.json").write_text(json.dumps(identity, indent=2) + "\n")
PY
  previous="$PROJECT_DIR/previous-inputs.json"
  if ! test -f "$previous"; then
    previous="$PROJECT_DIR/unrecorded-inputs.json"
    printf '{}\n' > "$previous"
  fi
  python3 -B "$SKILL/scripts/refresh.py" check \
    --previous "$previous" --current "$PROJECT_DIR/current-inputs.json"
  python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" preflight --project "$project"
  python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" generate --project "$project" --dry-run
done
```

The real preflight validates the pinned source, Git identity, ASCII packaging, configuration digest, target headers and all training hashes. It prints admission for all stages. The dry-run lists argv, GBS commands, their working paths and the resource allocations. It starts no GBS processes.

After the preflight, review the generated commands, confirm both GBS roots are fresh and the native G5 runner can access the retained G4 root, then run the authorized generation sequentially:

```sh
python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" generate --project T
python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" generate --project D
```

Continue with the [maintainer workflow](../../../../docs/workflow/llvm-pgo-bolt-refresh.md) and return the [report template](report-template.md). Preserve the host's receipts even when a stage is skipped or fails.
