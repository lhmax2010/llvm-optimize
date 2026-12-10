# Qualify the profile pairs

Run static checks, QB and benchmarks on the actual integration commit. Use its
version-bound manifest directly for QB and keep that tested commit for review.

1. Check RPM expansion on x86_64, aarch64 and armv7l and all eight T/D, PGO and BOLT helper argv combinations. Verify the baseline path for unsupported toolchains and rejection of stale LLVM versions, missing selections and invalid assets. Replay the post-rewrite packaging gate.
2. Run T and D QB on their generation snapshots. Preserve the [gate evidence](gates.md), source revisions, project selection, required extra inputs, all three architecture results and relevant ARM acceleration dependencies.
3. Benchmark the tested package compilers on held-out translation units. Pair runs by TU and round, use the same paths, flags, core set and inputs, record CPU time and compare objects byte-for-byte. Record the sample size, method, baseline and uncertainty.
4. Record the package and benchmark qualification in the maintainer report and in the review discussion. Use the existing Gerrit Change-Id for a new patch set. The authorized uploader verifies the commit, patch set, branch and WIP status by read-only query.
5. Include Tizen-Base validation when required for approval. Use the Gerrit patch set as the LLVM input. Record the actual D selection, gate evidence and any incomplete verification.

Use the [report template](report-template.md) for the handoff. A download-only host returns the verified local artifacts and evidence to the maintainer.
