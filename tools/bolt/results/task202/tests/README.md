# Driver gate verification

The archived logs were run in the task checkout. Place these scripts in
the corresponding scratch directory with separate release and QB packaging
worktrees. Set TASK198_PACKAGING to the release packaging directory and
PGO_HELPER to the product helper under test. The driver cases accept
TIZEN_CLANG and TIZEN_PROFDATA overrides and report an explicit skip if
the retained Tizen driver or profile is unavailable. Put the Tizen Ninja
and CMake wrappers on PATH, and place the RPM 4.14.1 root at verify/tizen.

The saved G4 compilation database comes from the prior Toolchain build.
The replay maps retired source paths and generated inputs into a scratch
mirror. It asks the retained driver to print jobs without executing them.
