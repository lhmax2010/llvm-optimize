# Batch 2 regression fixtures

The tests use the product helper from a sparse LLVM worktree. The
review run used a private copy of Tizen RPM 4.14.1, Ninja 1.13.1 and
CMake 3.31.2 from preserved build packages. No LLVM build was run.

Copy the scripts to the task scratch directory containing the
`product` and `qb` worktrees, and keep `verify/tizen` and
`verify/bin` alongside them. Run Python with the scratch directory
on the import path and set `TMPDIR` to a private directory. The RPM
checks use the retained Tizen macro set. The historical payload
audit also uses the retained Base-Dev RPMs.
