# GCC header precheck

Before QB, point TASK246 to the frozen task246 workspace with its report and data, alongside archive/task228 and archive/task240. A standalone skill checkout lacks these private inputs. Use Python 3.11+, bwrap, rpm2cpio and cpio. Only process a trusted local RPM whose provenance and digest have been checked.

```sh
python3 -B "$SKILL/scripts/header_precheck.py" --task246 "$TASK246" --headers "$NEW_HEADERS" --output "$WORKSPACE/header-impact.json" --log-dir "$WORKSPACE/header-logs" --threshold 0.05 --jobs 1
```

NEW_HEADERS can be the include/c++ directory containing vector, a staged root with one GCC include tree, or an x86_64 libstdc++-devel RPM. Repeat --headers to score several trees against a single R run. Jobs default to one. Select concurrency only after resource admission. Use a new output path for every run.

The panel fixes 60 LLVM translation units, the archived Clang driver, original compile commands and D profdata. The script verifies their recorded input digests, substitutes only the header bind, and compares relocation-masked native function bytes in fat ThinLTO objects. Count a normalized name once per translation unit. Report unmatched names separately. PGO mismatches count distinct names across the panel, with new and lost names relative to R.

The numerator sums D branch weights of changed common functions. Divide by the comparable weight to decide whether to recommend a refresh. Also report the fraction of the full D weight. More than 5% comparable change recommends REFRESH. A lower value still requires checking the input identities, the link and actual BOLT gates. Missing inputs, failed compilation or zero comparable weight invalidate the precheck. No stale rate can be inferred from this panel alone.
