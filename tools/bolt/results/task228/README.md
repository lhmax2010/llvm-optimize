# Task 228 evidence map

- T provenance: original G1 compiler package and extracted executable hashes, the recorded G1 command-line section, changed paths compared with PS2, and the MLGO archive differences.
- T attribution: every original mismatch, its weight and CFG hashes, its observed TUs, controlled cases, and the final attribution. The full target-flag replay covers the mismatch-bearing subset of G4, not every G4 TU under a new recipe.
- D input and scope: closest available RPMs at the worker's recorded releases, original and republication checksums, worker log anchors, Clang identity, exact snapshot configuration, Ninja plans, and the independent comparison with T.
- D measurement: resource timeline, atomic per-TU result export, raw diagnostic excerpts, weighted outcome classes, negative control, and the independently checked aggregate. Large temporary objects are never evidence files.
- Only BOLT: final dependency preflight, actual build evidence if produced, and product RPM metadata. The local run uses the separately authorized same-source patchelf 2.2 substitution for the worker’s 2.1. The result is not a byte-identical replay of the worker root.

The detailed report is [228_night.md](../../../../docs/bolt/228_night.md).
