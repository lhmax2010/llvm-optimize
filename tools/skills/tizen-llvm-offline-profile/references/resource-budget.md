# Historical measurements and host policy

The timing and cgroup memory data below are historical measurements from a pinned x86_64 Tizen Toolchain setup. IR instrumentation built the compiler and runtime, followed by 23 sequential ARMv7/AArch64 training compiles. The later PGO/BOLT stages used a matching toolchain and an instrumented rewrite of the resulting PGO compiler. Earlier and later runs used different artifacts; the estimates cannot be summed into a guaranteed full pipeline duration. cgroup memory includes cache. This is not a per-process RSS measurement.

| Activity | Seconds | Peak cgroup bytes | Measurement scope |
|---|---:|---:|---|
| Instrumented Clang build | 4068.547 | 7227248640 | Configure plus compiler/profile runtime build |
| IR training | 201.930 | 1481818112 | 23 compiles |
| IR merge | 3.278 | 1824751616 | 23 raw profiles |
| PGO normal compile | 6176 | 21703991296 | Build log compile interval only |
| PGO ordinary install | 328 | 11565408256 | Build log install interval |
| BOLT tools | 418 | UNKNOWN | Build log tool build and checks |
| Relink and strip-debug | UNKNOWN | UNKNOWN | No isolated measurement |
| BOLT instrumentation | 77.954 | 17074352128 | Same-input instrumented rewrite |
| BOLT training | 379.427 | 3890348032 | 23 compiles |
| BOLT merge | 3.396 | 1585553408 | 23 fdata inputs |
| BOLT match rewrite | 44.984 | 8712601600 | Separate successful rewrite |
| Compression and final packaging | UNKNOWN | UNKNOWN | Full paired run pending |

Historical profile sizes were 746,313,472 B for 23 profraw files and 52,528,216 B for merged profdata. The 23 BOLT fdata files totaled 3,006,326,841 B. Historical root coexistence at sampled stage boundaries was 91,275,411,456 B. This boundary observation cannot identify the continuous filesystem peak. The 125.626 GiB planning lower bound includes earlier root estimates, known external profile/work files and a 30 GiB free-space reserve. It is not a guaranteed capacity limit.

Example tiers in the config are conservative planning inputs, not historical measurements. The normal tier uses a 24 GiB service cap with six jobs; reduced uses 22 GiB with two jobs. Verify the toolchain fits the cap and account for every mount. Use the approved values rather than treating these examples as deployment policy. Defer at most once, for 30 minutes or less, then report STOP when admission still fails. Use a unique lock path agreed with the host owner.

Run the wrapper on an approved host with a qualified configuration. For example, for the illustrative normal tier:

~~~sh
/usr/bin/systemd-run --user --wait --pipe --collect \
  -p MemoryMax=24G -p MemorySwapMax=0 -p CPUQuota=400% -p Nice=19 \
  -p IOSchedulingClass=idle \
  /usr/bin/python3 -B /path/to/skill/scripts/pgo_pair.py \
  --config /path/to/normal-profile-config.json --output /path/to/jobs/profile-pair
~~~

Capture the service exit, cgroup memory peak/events, disk samples, elapsed time and final controller summary. A reduced-tier retry requires a separate approved attempt with matching job limits and cgroup settings. Stop cleanly on a host resource breach, OOM, deadline, ambiguous state or lost lock. Keep the outputs and logs for diagnosis.

## One-shot stage admission

For a heavy stage, set the service MemoryMax to the smaller of MemAvailable minus 4 GiB and 24 GiB. Round down to a memory page. Full package builds require 10 GiB, building BOLT tools and relinking requires 15 GiB, and BOLT instrumentation with training and merge requires 18 GiB. The instrumented compiler build keeps its historical floor of 8.08 GiB. The measured light stages keep a floor and cap of 120% of their respective historical peaks, rounded up to a memory page. Manifest compression has a 1 GiB planning floor and a 24 GiB cap.

| Admitted build MemoryMax | Ninja and compile pool | ThinLTO workers per link | Concurrent LLVM links |
|---|---:|---:|---:|
| At least 20 GiB | 6 | 6 | 1 |
| At least 14 GiB and below 20 GiB | 4 | 4 | 1 |
| At least 10 GiB and below 14 GiB | 2 | 2 | 1 |

The instrumented compiler stage uses two jobs when admitted below 10 GiB. BOLT instrumentation retains its one-thread setting even if its cgroup limit increases. At 19 GiB MemAvailable, a heavy stage has a 15 GiB cgroup limit. The compiler build, package build and BOLT tools can be planned at four jobs. The instrumentation stage needs at least 22 GiB MemAvailable before disk admission. Admission sets a ceiling, and a lower cap has not been validated by a full run.

Use the existing disk admission budgets and the 15 GiB disk and 3 GiB memory running stop lines. Retain the actual observations and enforced settings in the summary. Keep old checkpoints and their configuration bytes together when resuming. A dynamic-admission configuration archived with the former 6 GiB watchdog value is accepted without editing its checkpoint identity and runs with the current 3 GiB limit.

## Full package disk budget and handoff

A measured full package attempt reached 164,904,394,752 B of BUILD data and 55,836,639,232 B of BUILDROOT data. Planning with 1,909,688,048 B for retained RPMs gives P = 222,650,722,030 B. Require ceil(1.15 x P) + 15 GiB free on the build filesystem before that class of build, plus any space explicitly reserved by the host owner. Without additional reservation the integer threshold is 272,154,457,695 B. Check the actual filesystem rather than summing free space on unrelated mounts.

After a stage, inventory and hash all downstream inputs and shipping artifacts before pruning its temporary files. Keep the PGO build root in place through the tools and relink stage so the recorded Ninja graph and objects keep their paths. Clean it after the relink executable, its runtime, BOLT tools, required libraries and receipts are recoverable. Check device, mounts and open files before removal. If a running watchdog stops a stage, preserve its error and retained outputs, independently verify safe cleanup, then apply normal admission again to independent stages.

For BOLT instrumentation prefer at least 22 GiB MemAvailable, reserving 4 GiB and capping the child at 24 GiB. An explicitly planned fallback can start at 19.5 GiB MemAvailable with a 3.5 GiB reserve and at least 16 GiB MemoryMax. Disable cgroup swap, use `--thread-count=1`, and run training sequentially. Retain memory.events and memory.stat if the fallback reports an OOM kill. Keep the failed verdict and skip dependent stages.

## Observed T stages on the earlier baseline

| Stage | Elapsed seconds | cgroup peak bytes | Scope |
|---|---:|---:|---|
| Instrumented build | 3707.223 | 8672698368 | Compiler produced before the cleanup error |
| IR training | 239.723 | 1778184192 | 23 inputs |
| IR merge | 13.129 | 2189705216 | Verified merged profile |
| PGO package build | 7963.344 | 23250112512 | RPMs retained before an in-place handoff was implemented |
| BOLT tools and relink | 32.873 | 3860570112 | Recovery reused verified outputs, so this is recovery cost only |
| BOLT instrumentation, training, and merge | 370.086 | 16909234176 | Preferred memory tier with 23 inputs |
| BOLT match | 155.387 | 8742191104 | Verified full stage |
| Compression and manifest | 50.021 | 141516800 | Verified full stage |

The baseline refresh has no new D or T heavy-stage measurements. Its disk and build-permission checks prevented the full builds from starting.
