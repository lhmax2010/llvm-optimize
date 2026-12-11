# Task 227 evidence

The primary measurement includes only profile-use C/C++ object outputs reachable from the initial G4 Ninja default target, `all`. The G4 scope JSON also contains a cross-check against the recorded object builds in both the reference QB and the first official build after merge. Optional graph edges are preserved separately and excluded from the metric.

- `T-graph.json`, `T-plan.json.gz`, `T-cmake-argv.json`: compiler identity and ordered command comparison, independent Ninja plan, and CMake configuration.
- `T-root-evidence.json`: RPM payload inputs from the pinned snapshot, with expected metadata checksums.
- `T-summary.json`, `T-per-tu.jsonl.gz`, `T-outcomes.json.gz`: official-target aggregate, per-command coverage and timing, and the function names in each deduplicated class.
- `T-warning-excerpts.jsonl.gz`: compiler diagnostic text, with TU indices for joining to the plan. This includes the per-function mismatch and missing diagnostics, not all of the original IR.
- `T-profile-weights.json.gz`, `validation.json`: deduplicated input weights and a separate check of exact scope, arithmetic and negative-control attribution.
- `T-negative.json`: original and changed source identities, exact source insertion, diagnostic, and changes to the weighted mismatch union.
- `T-resources.jsonl`, `T-worker-settings.json` and `T-admission.log.gz`: admission, sampled task cgroup, and worker settings.
- `base-dev-1255391-rpms.json`, `base-dev-rpm-headers.tsv`, `benchmark-baseline.json`, `benchmark-corpus.json`: Base-Dev benchmark inputs and comparison choices. The actual RPMs are retained locally, not committed here.
- `official-builds.json`, `official-summary.json`: timestamped read-only check of eight public project indexes and source and gate evidence for the two formal builds that had appeared.

`measurement-recipe.tar.gz` contains the task-local Toolchain driver, scope audit,
postprocessing, negative-control and cleanup scripts for review. It assumes the
same task directory layout, pinned public snapshot metadata, recorded QB logs,
and preserved raw profile described in the report. It is evidence, not a
product packaging tool.
