# 173 · Offline profile skill refresh

**PASS for the skill update.** All 69 unit tests passed, and the case-insensitive scan of the 30 skill files returned zero matches. The workflow records build prerequisites, project selection, manifest status, payload gates and the benchmark qualification process. No new heavy stage or benchmark was started during the update.

- [Refresh checklist and failure investigation](../../tools/skills/tizen-llvm-offline-profile/SKILL.md)
- [T/D profile generation and reuse](../../tools/skills/tizen-llvm-offline-profile/references/per-project.md)
- [Manifest states and package qualification](../../tools/skills/tizen-llvm-offline-profile/references/manifest-schema.md)
- [Disk admission, runtime limits, handoff and measurements](../../tools/skills/tizen-llvm-offline-profile/references/resource-budget.md)
- [Benchmark inputs, method and invocation](../../tools/skills/tizen-llvm-offline-profile/references/qualification.md)
- [Portable benchmark runner](../../tools/skills/tizen-llvm-offline-profile/scripts/benchmark.py) and [paired analysis](../../tools/skills/tizen-llvm-offline-profile/scripts/benchmark_statistics.py)

The benchmark fixture verifies fixed command paths, input overlap rejection, balanced rotation, actual process CPU accounting, original-byte object checks and preserved primary verdicts when a secondary comparison matches. The portable analysis also reproduced the previous T V3/V1 ratios, confidence intervals and p values from the stored per-unit data at the published precision.

The T and D static matrix passed on the new baseline. The D build could not start under the weekend disk budget or the ban on elevation with the installed build entry. This run produced no new D IR/BOLT measurements or rebased T benchmarks. The skill labels its existing T measurements as historical. [Weekend report](172_weekend_d.md)

[Unit test output](../../tools/bolt/results/task172/H-tests.txt) · [Text scan](../../tools/bolt/results/task172/H-text-gate.json) · [Statistics reproduction](../../tools/bolt/results/task172/H-historical-statistics.json)
