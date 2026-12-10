# Profile manifest and Source files

`llvm-profiles.manifest` format 1 contains `llvm_version`, a document `status` and `profiles` rows keyed by `project`, `pgo`, and `bolt`. A project has a PGO-only row and a PGO+BOLT row. Both reference that project's profdata and only the combined row references its fdata. Each asset records the compressed name, byte length and SHA256, and the uncompressed byte length and SHA256. A row declaring its own status must agree with the document status.

Ship `T-clang.profdata.xz`, `T-clang.fdata.xz`, `D-clang.profdata.xz`, and `D-clang.fdata.xz` as separate Sources. Preserve the established Source numbering on the target baseline. Retain per-project build identity, pinned snapshot, ordered training arguments, tool versions and hashes, BOLT input identity, and gate receipts as provenance. A profile pair belongs to the project and compiler that generated it.

The generator emits `UNQUALIFIED`. The production reader accepts `READY`; the QB-only reader can also accept `UNQUALIFIED`. Duplicate mappings, missing selected rows, placeholders and digest or length mismatches are errors in both modes. The unsupported-toolchain fallback occurs before any profile is read.

Use the generated pairs together with the [qualification checks](qualification.md). Change the document status and any explicit row status only after qualification. Squash that promotion into the release commit when preparing a patch set.
