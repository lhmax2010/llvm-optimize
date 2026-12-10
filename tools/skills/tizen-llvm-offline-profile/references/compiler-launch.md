# Private Clang and build-root tools

Use the dynamic loader and library paths from the build root that produced each compiler. Record the loader, libraries and executable SHA256. The [pipeline example](../config.example.json) has separate loader entries for the instrumented compiler, the PGO build's BOLT tools, and BOLT's instrumented Clang. Keep these paths local to the relevant tool. Use `-fintegrated-cc1` during training so a separate cc1 process does not bypass the selected loader.

Check `clang --version` and compile one recorded input before running all 23 entries. The training smoke step in the refresh driver requires an object and one fresh nonempty profraw. Use the snapshot's target C++ headers and the matching Clang resource directory. Keep library paths and ordered compiler arguments in the receipt.

G5 retains the G4 Ninja graph, objects and original link edge. Use the matching build-root environment when reconfiguring and relinking. Verify the resulting ELF has the expected relocations and that debug sections have been removed by the recorded strip-debug step. Resolve dependencies in the same build-root namespace, with the allowlist and root-containment check.
