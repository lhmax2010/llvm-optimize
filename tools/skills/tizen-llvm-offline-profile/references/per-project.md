# Qualify Toolchain and Base-Dev inputs

The manifest keys are the project and effective PGO and BOLT switches. Use T for Tizen-Base-Toolchain and D for Tizen-Base-Dev. Each enabled PGO mode needs its own row for each supported project. A missing D row fails selection before CMake by design. PGO off continues to use the baseline packaging path. See [manifest-schema.md](manifest-schema.md).

Generate BOLT fdata separately for T and D from each project's relocated and debug-stripped PGO Clang. Record the exact source tree, compiler and BOLT input identity, project snapshot, and command order. Recheck any retained BOLT fdata with the stage 7 gate after a baseline change. If it fails, retrain for the affected project and keep the published threshold.

## Evaluate PGO profile reuse

1. Start with the qualified T IR profile and build a D PGO Clang with D's source and project configuration. Defer BOLT and keep the Ninja and runtime dependency gates active.
2. Use the same Clang diagnostic settings and counting method for the T and D build logs. Extract the mismatched function count and the corresponding function total from each `-Wprofile-instr-out-of-date` aggregate. Sum counts before dividing, and retain diagnostic lines, their compile contexts and repeat handling. Record `-Wprofile-instr-unprofiled` and any missing-data text separately. Assign a denominator only where the diagnostic provides it and distinguish the diagnostic ratio from a complete compiler matching census.
3. Reuse T only if the measured D mismatch ratio is at most 5% and exceeds the T ratio by at most one percentage point. Absence of a measurable denominator leaves the comparison unknown. If the rule cannot establish reuse, build an instrumented D Clang, train with the same ordered corpus, merge the D profile, and rebuild D PGO Clang with the new profile. Re-measure the diagnostic ratios.
4. Generate and qualify the D BOLT profile using the resulting D PGO Clang. Add D rows for each intended mode. Record whether the rows share the IR profile asset and bind every BOLT asset to its own project input.

## Historical measurement

An earlier T pair passed the BOLT match gate with N/M/S/U/Q = 19,654/164,403/0/1/600, R = 0.005088% and S/N = 0%. The later baseline refresh completed static recipe checks. No D mismatch ratio, D BOLT gate output or rebased T BOLT match measurements were obtained because the full build could not start under its disk budget and build permissions. [PGO counting method](pgo-match-method.md) describes the unresolved fleet-wide measurement.
