# Qualify compiler throughput and output identity

## Inputs and variants

Build a held-out corpus of preprocessed C and C++ translation units using comparable distribution flags. Record the package, repository-relative source, byte count, SHA-256, language, size band and ordered compiler flags. Compare package and source identities and the input bytes with the training register. Verify aliases and generated copies by provenance when their filenames differ. Training inputs can overstate the performance improvement.

Use the same source and build settings for all feasible variants. Label every artifact with its exact build origin and verify compiler and loader SHA-256 before timing.

| Variant | Features |
|---|---|
| V0 | Baseline with the optimization master switch off |
| V1 | BOLT only |
| V2 | PGO only |
| V3 | PGO plus BOLT |

A project-specific comparison can use a subset and name its object identity reference in the configuration. Identify any locally generated compiler separately from a package compiler and establish their identities independently.

## Controlled run

Use the performance governor and one logical CPU per physical performance core. On a mixed system, identify performance and efficiency cores through the kernel CPU lists or verified maximum-frequency tiers and reserve one performance core for coordination. Record the settings that actually apply and keep the same worker-to-core assignments throughout. Run each compiler through the same fixed paths for the loader, executable, libraries, working directory and object output. Record load, temperature, frequency and competing build process names when readable.

Run one warmup per variant with the full inputs and exclude it from timing summaries. Rotate the variant order after each formal round. For the multi-core check, use 177 inputs and 10 formal rounds. For the single-core check, select the 30 inputs with the highest median V0 CPU time, pin to one performance core and run five formal rounds. Use the same subset and core for every single-core variant. A sample with wall time more than 1.5 times CPU time and a gap over one second is repeated once at round end. Keep both attempts and the original controlled timing in the primary summary.

The primary measure is user plus system CPU time. For each pair, divide candidate time by reference time within the same round and translation unit, take each unit's median ratio across rounds, and use the geometric mean across units. Form the 95% bootstrap interval by resampling units and report the two-sided Wilcoxon signed-rank p value with zero differences excluded and tied ranks averaged. Report coverage plus size and language groups. Also report per-variant median and IQR of CPU totals and batch wall time, and maximum RSS. Ratios below one favor the numerator.

Compare every original object with the reference variant byte for byte. Unverified, failed or different objects fail qualification. A secondary comparison after removing `.GCC.command.line` is diagnostic evidence and leaves the failure in place.

## Run the scripts

Save one JSON configuration with these fields. Use absolute paths for input files, private roots, tools and variant files. Use identical relative paths in all private roots.

| Field | Shape |
|---|---|
| tools | Absolute executable paths under keys `taskset`, `timeout`, and optionally `objcopy` |
| variants | Map from labels such as V0 to objects containing `root`, `clang`, `loader`, `library_path` (array), `sha256`, `loader_sha256` |
| inputs | Array of `id`, `package`, `source`, `path`, `bytes`, `sha256`, `language` (c or c++), `size_band`, `flags` (including -O2) |
| baseline | Optional reference variant, default V0 |
| training | Array of `id`, `package`, `source`, and `sha256` for training units |

Use accounting at microsecond precision. Each run writes a manifest, warmup receipt, formal round receipts and an object-qualification verdict. The analysis writes Markdown, JSON and an optional single-core configuration ranked by the reference variant.

~~~sh
python3 -B /path/to/skill/scripts/benchmark.py \
  --config /path/to/held-out.json --output /path/to/multi-run \
  --cpus 2,4,6,8,10,12,14 --rounds 10
python3 -B /path/to/skill/scripts/benchmark_statistics.py \
  --run /path/to/multi-run --output /path/to/multi-analysis --top-count 30
python3 -B /path/to/skill/scripts/benchmark.py \
  --config /path/to/multi-analysis/slow-inputs.json --output /path/to/single-run \
  --cpus 2 --rounds 5
python3 -B /path/to/skill/scripts/benchmark_statistics.py \
  --run /path/to/single-run --output /path/to/single-analysis --pair V3/V1
~~~

## Historical measurement

On a previous T compiler comparison, the controlled V3/V1 paired CPU ratios were 0.9637 (95% CI 0.9611–0.9663, Wilcoxon p = 2.805e-44) for 177 multi-core inputs and 0.9610 (0.9571–0.9643, p = 1.863e-9) for the 30-input single-core subset. The four variants produced identical original object bytes. These measurements apply to that corpus, compiler set and hardware. The later baseline refresh produced no new D or T qualification measurements.
