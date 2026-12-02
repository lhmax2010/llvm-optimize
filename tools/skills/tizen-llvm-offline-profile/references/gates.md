# Match and payload gates

## BOLT

Read the complete stdout/stderr of a trusted, successful rewrite and retain actual argv. The release invocation has exactly one -stale-threshold=5 and no infer-stale option, including an explicitly false setting. The parser uses the packaging helper's counter formats and integer comparisons.

| Counter | Meaning |
|---|---|
| N | Functions with nonempty execution profile |
| M | Functions in the input binary |
| S | Invalid or possibly stale profiles |
| U | Ignored profiled objects |
| Q | Profiled functions that could not be optimized |

N must be positive, M must be at least N, and S must be at most N. The mandatory N/M line appears once. Optional S/U/Q lines appear at most once; their absence denotes zero only for an authenticated successful complete log. Q is reported separately. R is (S+U)/(N+U), and S/N is the stale-function fraction. The gate requires both 100 × (S+U) ≤ 5 × (N+U) and 100 × S ≤ 5 × N. Percentage formatting does not decide the gate.

| N | S | U | Q | Outcome |
|---:|---:|---:|---:|---|
| 100 | 5 | 0 | 0 | Pass at equality |
| 95 | 0 | 5 | 0 | Pass at equality |
| 100 | 6 | 0 | 0 | Fail |
| 95 | 0 | 6 | 0 | Fail |
| 100 | 3 | 3 | 0 | Fail on R |
| 100 | 0 | 0 | 383 | Pass and record Q |

The count function is the packaging implementation. The file-level checker additionally requires a newline-terminated log and the exact threshold argv. Keep the rewrite status and trusted tool identity in the controller's receipt. A file assembled from pasted lines cannot establish completion and tool identity.

## Runtime dependencies

Use llvm-readelf to inspect ELF sections, symbol tables and dynamic entries. Check regular archives through readelf's member enumeration and reject malformed or external thin members. Reject __llvm_prf_* sections, __llvm_profile_* symbols and libclang_rt.profile* NEEDED libraries. Check the installed executable/shared payload and each static-devel archive member after native conversion. The compiler resource archive contains the profile runtime for use as a build input. Check for that runtime in the audited executables, shared libraries and static-devel members. Inspect the corresponding unstripped build artifacts if the release strips the required symbol table. Record missing coverage rather than treating a stripped symbol table as proof about local symbols. Do not use ldd on an .a file.


## Packaging helper argument matrix

Run this gate before publishing any QB profile verification candidate. Provide
an RPM runner JSON file with `argv` for Tizen 4.14.1 rpmspec and any required
loader prefix, `base_args` for the platform macro options, and optional
`env` for RPM_CONFIGDIR. Point the checker at the exact candidate spec and
helper in their packaging directory.

~~~sh
/usr/bin/python3 -B /path/to/skill/scripts/check_helper_argv.py \
  --rpm-config /path/to/rpm-runner.json \
  --spec /path/to/packaging/llvm.spec \
  --helper /path/to/packaging/clang-bolt-helper.py \
  --profile-name T-clang.profdata.xz --bolt-profile-name T-clang.fdata.xz \
  --output /path/to/argv-receipts
~~~

The checker first scans all packaging text for non-ASCII characters and
writes `packaging-ascii.json`. Treat any hit as a preflight failure, including
messages, comments, patches and change logs. Compressed inputs are listed
separately. For a BOLT-only baseline with no clang_pgo switch, pass
`--baseline-without-pgo` to verify that both PGO requests leave its behavior
unchanged.

Supply the Source filenames declared by the candidate. The checker expands
T and D with PGO and BOLT independently enabled and disabled. It expands
the install-post macro explicitly, evaluates only the helper argument words
in Bash, and parses them with the imported helper's own argparse parser.
Build commands, redirections, helper subcommands, and command substitutions
are outside the gate's execution path. Wrapped helper calls include the
forwarded argument words for each step.

Require all eight cases and bind the receipt's spec and helper SHA-256 to the
candidate before publication. An argument check for D verifies the project
operand. Qualification of the D profile mapping remains a separate check.


## Post-rewrite packaging replay

Before publishing a BOLT-enabled QB verification candidate, run the exact
candidate helper on the qualified, unstripped BOLT output. Use its matching
ordinary compiler, installed baseline and build tools in the packaging
environment. Keep the ordinary installation untouched and put replay output
in a fresh work directory. The runner performs debug separation, the product
strip and load-equivalence check, RPATH adjustment, debuglink and CRC checks,
security checks, the small and real object checks, and the buildroot comparison.
Pass `--release` only when the intended packaging mode omits BOLT debuginfo.

~~~sh
/usr/bin/python3 -B /path/to/skill/scripts/replay_bolt_packaging.py \
  --helper /path/to/packaging/clang-bolt-helper.py \
  --rewritten /path/to/clang-bolt-qualified \
  --ordinary /path/to/build/bin/clang-22 \
  --installed-root /path/to/ordinary-install \
  --build /path/to/source/build --work /path/to/new-replay-directory
~~~

Keep `packaging-replay.json` with the profile receipt. Check the per-segment
offset report. A LOAD may move in the file while its virtual mapping,
permissions and loaded contents stay the same. The fixed ELF structure and
allocated sections are checked, including the mapping of the program header
table. Only validated file locators are excluded from the LOAD byte checks.
Both BOLT modes use the same helper and layout gate.
