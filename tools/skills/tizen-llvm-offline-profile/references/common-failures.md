# Common failures

| Symptom | Action |
| --- | --- |
| The first G2 input cannot find `algorithm` or a target C++ configuration header | Extract the matching snapshot's `libstdc++-devel` for that triple into the training sysroot. Check versioned include and target directories and rerun the single-input smoke test. Preserve its original argv and diagnostics. |
| GBS export or root setup stops early | Verify the pinned build.conf digest, upstream branch/tag and tar-mode source directory. The adapter must prepopulate `local/sources` and prove the controlled `%build` sentinel and exit before running the real recipe. |
| Unsupported loaded library or external loader paths at G5 | Recheck using the retained G4 root namespace and the matching loader. Require approved SONAMEs and verify the paths inside that root. Preserve the unedited trace. |
| Ninja flags appear correct but the gate rejects an edge | Read the driver diagnostics and response files. Confirm actual driver argv, the expected profdata path, the runtime target classification and the second gate after reconfiguration. |
| G1 and G4 compile options differ | Read `g1-g4-compile-flags.json` for the two ordered option lists and affected outputs. Verify that both GBS entries use the same pinned project configuration. Expand `%{optflags}` with the RPM and configuration used by the build root and check the snapshot x86_64 `Optflags` directive. If instrumentation breaks feature probes, check that G1 installed the bootstrap profile runtime from the same snapshot. Correct the staging configuration and regenerate G1 before training. Debug-only differences are recorded in the receipt. |
| Static value-profile counters run out during G2 | Check the failed input and its original output in the counter failure receipt. Increase `-vp-counters-per-site` for the instrumentation build, then repeat training with a fresh output directory. |
| Old profile files remain in a build directory | Use the build and profile receipts to confirm the profdata digest. Use a fresh private build directory when the profdata changes. |
| BOLT stale ratios exceed 5% | Compare the G5 ELF and tool hashes with the external provenance and G6 receipts. Match their profile assets to the manifest by SHA256 and size, then retrain as required. Keep the raw counter output and the first failure. |
| Strip moves a file offset | Inspect LOAD bytes, addresses and permissions, the entry point and remaining allocated sections using the product loaded-image gate. |
| Workers hit an archive conversion limit | Preserve the specific `ARCHIVE_MEMBER_RETRY` and memory diagnostics. Separate the per-process address-space limit from a cgroup OOM. |
| ARM acceleration fails to start | Verify the actual patchelf RPM in the ARM acceleration worker logs and the snapshot or Gerrit source of the fix. |
| The wrong author or non-English packaging appears | Use repository-local Git identity and check the effective author and committer. Scan every packaging text file for non-ASCII. Record binary asset hashes separately. |
| Gerrit opens a change as WIP | Check the current patch set with a read-only query and resolve the review state through the authorized maintainer. |
| A review bot reports style | Identify the exact line and reproduce with the matching tool. Keep formatting changes local and rerun checks for introduced diagnostics. |
| A download or tool request is filtered | Describe the exact operation and affected artifact in plain terms, record the denial, and use an approved download location or ask the maintainer for the file. |
