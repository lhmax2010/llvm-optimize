# Profile manifest schema

The release manifest contains three document fields. `format` is the integer
`1`, `llvm_version` records the version that generated both profile pairs,
and `profiles` is the mapping array. The spec passes its own `Version` to
the helper. Both versions must be nonempty strings and match exactly,
including any suffix. A mismatch stops a selected PGO build before CMake and points to
the refresh workflow and the explicit PGO switch.

A mapping has `project` (`T` or `D`), `pgo` (`true`), `bolt` (a Boolean),
and `profdata`. Only a BOLT-enabled row has `bolt_profile`. Each asset gives
its `file`, expanded `bytes` and `sha256`, and compressed `xz_bytes` and
`xz_sha256`. Use both rows for each project. Their profdata identities must
agree. Ship `T-clang.profdata.xz`, `T-clang.fdata.xz`,
`D-clang.profdata.xz`, and `D-clang.fdata.xz` as separate Sources.

Unknown document, mapping, and asset fields fail validation so development
metadata cannot enter the package schema. Preserve generation details,
training warnings, gate results and qualification in the separate
`provenance.json` receipt and maintainer report. The non-PGO path skips
manifest selection and validation.

## Refresh input identity

The refresh state stores `toolchain_identity["libstdc++-devel"]` with nvr, headers_sha256 and header_count when the pinned x86_64 package is present. Each sorted relative UTF-8 path contributes its eight-byte big-endian byte length, its bytes and the binary SHA-256 of the file to the tree SHA-256. Timestamps and extraction prefixes do not affect the result. This checkpoint identity leaves the release pair manifest format unchanged.
