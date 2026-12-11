# Qualify the profile pairs

Run static checks, QB and benchmarks on the actual integration commit. Use its
version-bound manifest directly for QB and keep that tested commit for review.

1. Check RPM expansion on x86_64, aarch64 and armv7l and all eight T/D, PGO and BOLT helper argv combinations. Verify the baseline path for unsupported toolchains and rejection of stale LLVM versions, missing selections and invalid assets. Replay the post-rewrite packaging gate.
2. Run T and D QB on their generation snapshots. Preserve the [gate evidence](gates.md), source revisions, project selection, required extra inputs, all three architecture results and relevant ARM acceleration dependencies.
3. Benchmark the tested package compilers on held-out translation units. Pair runs by TU and round, use the same paths, flags, core set and inputs, record CPU time and compare objects byte-for-byte. Record the sample size, method, baseline and uncertainty.
4. Record the package and benchmark qualification in the maintainer report and in the review discussion. Use the existing Gerrit Change-Id for a new patch set. The authorized uploader verifies the commit, patch set, branch and WIP status by read-only query.
5. Include Tizen-Base validation when required for approval. Use the Gerrit patch set as the LLVM input. Record the actual D selection, gate evidence and any incomplete verification.

Use the [report template](report-template.md) for the handoff. A download-only host returns the verified local artifacts and evidence to the maintainer.

## Compile-time benchmark

Use the benchmark adapter with the held-out translation units and the same fixed launch path, arguments and CPU assignment for all variants. Use a quiet host and record the performance governor, frequency and temperatures. Preserve per-round CPU totals, paired translation-unit ratios, confidence intervals and all object comparisons. Report the paired geometric mean first. Use the median round totals as supporting evidence. Keep each tested compiler's asset identity and project snapshot with the result.

## Export the external record

Use a local JSON index with paths relative to the index file. The optional refresh configuration checks that QB used each project's generation snapshot.

```sh
python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" export \
  --evidence "$QUALIFICATION_INPUTS" --output "$QUALIFICATION_REPORT"
```

Set `manifest` to the release manifest, `release_revision` to the tested commit and `training` to the ordered training definition. Under `projects.T` and `projects.D`, set `stages.G1` through `stages.G8` to the stage receipts and `qb` to the package audit. A reference can be a file path or an object with `path` and an expected `sha256`. Supply the external G8 `provenance` or the separate match record as `generation_bolt` when G7's counts are stored outside its stage receipt. Under `benchmarks.T` and `benchmarks.D`, give the paired `multi` and `single` results and the aggregate `totals` receipt. An `official` build index can contain a `projects` map keyed by public project name, with an optional `audit` reference per entry. Omit evidence that has yet to be collected.

The exporter validates recorded asset and release identities, uses a fixed set of report fields and marks absent results as pending. It scans the rendered report before writing. Keep the original local paths and unsanitized receipts in the internal handoff.
