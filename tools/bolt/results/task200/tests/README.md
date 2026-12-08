# Default PGO selection verification

The tests use the same private Tizen RPM 4.14.1, Ninja, and CMake
tool installation as the previous review. Copy the scripts to
the scratch directory containing the product and QB worktrees
and the private verify directory. Run with the private fixture
tool directory on PATH.

The revised helper test asserts that a configured project with
no rows fails preparation while preserving an earlier receipt.
The three new shell fixtures cover the release notice, rejection
before CMake for missing rows, and QB-only selection.
