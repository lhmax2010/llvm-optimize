# Final profile gate verification

The lightweight regressions use the existing Tizen RPM, Ninja and
CMake tools in a private verification directory. Run from the
scratch directory containing the product and verification
worktrees, with the fixture tools on PATH and a private TMPDIR.

The provider cases use the previously captured x86_64 compiler-rt
profiling archive. The historical graph probe uses a saved G4
compilation database. The real Ninja fixture creates its own graph
and explicitly requests an optional zero-input edge.
