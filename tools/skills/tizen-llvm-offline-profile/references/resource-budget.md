# Resource policy

Use a user systemd manager with cgroup v2. Each real stage runs with a finite page-aligned MemoryMax, swap disabled, CPUQuota 800%, Nice 10, CPUWeight 50, idle I/O and cgroup-wide process cleanup. On a shared host keep the default limits.

| Stages | MemAvailable reserve | MemoryMax cap | Minimum MemoryMax | Compile / ThinLTO / link |
| --- | ---: | ---: | ---: | --- |
| G1, G4 full builds | 8 GiB | 20 GiB | 10 GiB | 4/4/1 when MemoryMax is at least 14 GiB, otherwise 2/2/1 |
| G2, G3 | 4 GiB | 6 GiB | 1 GiB | 1/1/1 |
| G5, G7, G8 | 4 GiB | 20 GiB | 8 GiB | 2/2/1 |
| G6 | 2 GiB | 20 GiB | 16 GiB | One BOLT instrumentation thread and serial training |

MemoryMax is the smaller of the cap and MemAvailable less the reserve, rounded down to the system page size. On a dedicated host with a verified larger budget, `memory_ceiling_gib` in the site configuration can raise the 20 GiB cap. The reserves, lower bounds, light-stage cap, parallelism thresholds and single-thread G6 setting stay fixed.

Admission checks free bytes on the workspace filesystem. G1 and G4 require at least 336,578,967,135 bytes. Other stages require 42,949,672,960 bytes. Resources are rechecked every 10 minutes while waiting. A configured deadline prevents starting new work after it expires. A 30-second monitor stops the current worker below 42,949,672,960 bytes. The worker also checks its configured disk paths and per-stage time limit. Only explicitly selected private heavyweight roots are eligible for watchdog cleanup.

A systemd-confirmed OOM in G5, G7 or G8 can retry once after memory increases. Preserve the first attempt's logs and partial outputs. Other product failures stop the run. Reuse checkpoints only when their project configuration and artifact SHA256 still match. Preserve G4 through G5 and keep the generation artifacts until both replay and reporting are complete.
