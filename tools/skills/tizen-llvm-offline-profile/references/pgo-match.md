# Measure IR PGO profile matching

Use this experimental measurement with ordinary IR profiles. It runs separately
from the package and release gates. A change in the weighted ratio measures the
counters associated with rejected lookups. Compiler timings and workload
benchmarks measure the effect on the resulting binary.

Compile each translation unit successfully and capture combined diagnostics
in a separate log. Use the same Clang, working directory, source path and
options as the intended build. Add these diagnostic options.

```text
-mllvm -pgo-warn-missing-function
-mllvm -no-pgo-warn-mismatch=false
-mllvm -no-pgo-warn-mismatch-comdat-weak=false
-mllvm -print-after=pgo-instr-use
-mllvm -print-module-scope
```

Supply one complete log per translation unit. Keep the list of successful
compiler invocations and the logs together so the caller can prove coverage.
A profile name is counted as absent from the build only relative to the
supplied logs. A subset of logs is useful for a targeted regression check.
Keep its denominator and scope separate from a complete build's result.

```sh
python3 -B "$SKILL/scripts/pgo_match.py" --llvm-profdata "$LLVM_PROFDATA" \
  --profdata "$PROFILE" --log "$LOG1" --log "$LOG2" --output "$REPORT"
```

For a full build, use a UTF-8 list with one log path per line. Relative paths
are resolved from the list's directory.

```sh
python3 -B "$SKILL/scripts/pgo_match.py" --llvm-profdata "$LLVM_PROFDATA" \
  --profdata "$PROFILE" --log-list "$LOG_LIST" --output "$REPORT"
```

The compiler's warnings distinguish missing names from rejected CFG hashes.
A function-entry count in the IR immediately after PGO use provides positive
evidence for a match, including a known zero count. For a mismatch, the
compiler's discarded count must agree with the indexed profile. Use the full
source filename in the local PGO name, which is the default in LLVM 22.1.8.
Use this method with the same source-prefix settings for generation and use.
The tool reports unsupported names or insufficient observations and exits 2.
A malformed input or command failure exits 1. Do not use a partial result
as an overall matching ratio.

The weight is the sum of IR counters for the function. Multiple CFG hashes
for one name contribute the largest counter sum once, following LLVM's
discarded-value calculation. The denominator uses one weight per PGO name.
When repeated definitions have different outcomes, the JSON reports each
outcome and the headline ratio counts the name once as mismatched. The
separate profile-only ratio measures weighted records without a corresponding
definition in the supplied successful compilations.

LLVM prints IR for these diagnostics. Measure output volume before a full
build and retain per-TU logs separately. Context-sensitive and sample profiles
require their own validation before using this measurement.
