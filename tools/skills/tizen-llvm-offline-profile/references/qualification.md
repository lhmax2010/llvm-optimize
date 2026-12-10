# Qualify the profile pairs

Run static and package checks on the actual candidate. Keep its commit, tree, Source hashes and selected rows in the record.

1. Check RPM expansion on x86_64, aarch64 and armv7l. Check all eight T/D, PGO and BOLT helper argv combinations. Verify the baseline path for unsupported toolchains and rejection of missing or invalid selected rows. Replay the post-rewrite product packaging gate on the qualified BOLT ELF.
2. Create a test-only revision whose only behavioral change is accepting `UNQUALIFIED` in the manifest status check. Run T and D QB on their generation snapshots and preserve the [gate evidence](gates.md). Check the project mapping, additional build inputs, all three architectures and actual ARM acceleration dependencies.
3. Benchmark the qualified package compilers with independently held-out translation units. Pair runs by TU and round, use the same paths, flags, core set and inputs, record CPU time as the primary metric and compare objects byte-for-byte. Record the sample size, geomean or total method, baseline and uncertainty. A pilot or dry-run does not qualify performance.
4. Update the document and explicit row statuses to `READY` after qualification, preserving all other bytes where practicable. Validate the selected T and D rows with the production policy. Combine the release and READY changes into one commit and exclude the QB-only change. Keep the existing Gerrit Change-Id when updating its patch set. The authorized uploader verifies commit, patch set, branch and WIP state by read-only query.
5. Include Tizen-Base validation when the target project gate requires it. Use the Gerrit patch set as the LLVM input. Keep its actual D selection and gate evidence. Report any project-policy rejection or other incomplete verification explicitly.

Use the [report template](report-template.md) to hand off results. A download-only host leaves the review, upload and QB submission to the maintainer.
