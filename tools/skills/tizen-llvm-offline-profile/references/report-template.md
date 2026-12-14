# Offline profile refresh report

Copy this template once per run and include one row per project and stage. Use ISO 8601 times, seconds, bytes and full SHA256 strings. Record `not run` for unavailable measurements and include the first unedited failing output.

## Inputs and host checks

- Evidence revision, LLVM revision and tree, recipe SHA256, tool versions and host identity
- T and D generation snapshots and planned QB snapshots, build.conf compressed and expanded SHA256
- Ordered training identity digest, 23-file check, target sysroot RPM versions and bootstrap toolchain identity
- Git identity, packaging ASCII scan and preflight/dry-run results
- Admission measurements, any exclusive-host limit changes and deadline

## Generation receipts

| Project | Stage | Status | Start/end with timezone | Elapsed s | Wait s | MemoryMax bytes | cgroup peak bytes | Peak process VmHWM bytes and command | Free disk before/after bytes | Log or receipt |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| T/D | G1–G8 | | | | | | | | | |

- G1 static-counter warning count and original lines
- G2 smoke and training status, number of nonempty samples and counter audit. For a warning, include the failed input index, its original warning and retained artifact hashes.
- G4 compiler and product log SHA256, runtime audit status, inspected files and archive members, archive conversion retry lines and count
- G5 input ELF, runtime archive, tools and loader identities, resolved libraries and return code
- G6 instrumentation thread count and actual peak process VmHWM

| Project | Asset | Raw bytes | Raw SHA256 | XZ bytes | XZ SHA256 |
| --- | --- | ---: | --- | ---: | --- |
| T | profdata | | | | |
| T | fdata | | | | |
| D | profdata | | | | |
| D | fdata | | | | |

| Project or QB | N | M | S | U | Q | R (%) | S/N (%) | Strip result |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| | | | | | | | | |

| Project or QB | Ninja gate | Seconds | Workers | Ninja calls | Budget s | Seconds remaining | Violations |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| | Before build / after BOLT reconfiguration | | | | | | |

## Qualification

- Static checks, manifest LLVM version, spec Version, candidate tree, selected project and verified hashes
- QB ID, source commit, snapshot, extra changes, LLVM and downstream package status by architecture
- ARM acceleration patchelf version and worker evidence
- Benchmark corpus identity, CPU results with uncertainty, object byte comparison and status
- First failure and preceding/following context. Paste the exact log lines here.

```text
[first failure or no failure observed]
```

- Any stopped or unverified item, evidence files and the handoff owner

### Published ARM acceleration packages

For aarch64 and armv7l, record the Base snapshot, consuming snapshot, clang-accel
RPM revision and SHA256, packaging-time patchelf revision, `audit-accel` result,
the compiler wrapper's version output, and the compile smoke exit status and
object machine. Record the external dependency fixes and the snapshot that
supplied each fix.
