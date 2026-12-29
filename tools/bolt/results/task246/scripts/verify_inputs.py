"""Exercise library version binding and verify replay include selection."""
import re
import subprocess as sp
from acquire import OUT, DATA, write_json
from probe import TEST, admit, compiler, command
from replay import launcher

def main():
    choices={}
    for group in ("R","S2"):
        admit()
        run=sp.run([*launcher(group),"/usr/bin/clang++","-std=c++23","-v","-H",
                    "-dM","-E","-x","c++","-include","vector","-include","version","/dev/null"],
                    text=True,capture_output=True,check=True)
        choices[group]={"include_search_and_vector":[line for line in run.stderr.splitlines()
                            if "include/c++" in line and ("vector" in line or line.startswith(" "))][:16],
                        "feature_macros":[line for line in run.stdout.splitlines()
                             if re.match(r"#define (__cpp_lib_allocate_at_least|__cpp_lib_associative_heterogeneous_erasure)\b",line)]}
    if choices["R"]["feature_macros"] or not choices["S2"]["feature_macros"]:
        raise ValueError("G4 include bindings do not distinguish both verified RPM trees")
    write_json("replay-include-selection.json",choices)
    (TEST/"version-ref.cpp").write_text(
        'extern "C" void versioned_string_export();\n'
        'asm(".symver versioned_string_export,_ZNSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEE14_M_create_plusEmm@GLIBCXX_3.4.34");\n'
        'void (*volatile address)() = &versioned_string_export;\n'
        'int main() { return address == nullptr; }\n')
    admit()
    link=compiler("S2",["-std=gnu++23","version-ref.cpp","-o","version-ref.elf"])
    if link["rc"]:
        raise ValueError(link["stderr"])
    results={group:command(group,["/test/version-ref.elf"]) for group in ("S2","R")}
    write_json("explicit-version-dependency.json",{"source":(TEST/"version-ref.cpp").read_text(),
              "runs":results,"interpretation":"Explicit reference to a new exported versioned symbol; no function is called."})
    if results["S2"]["rc"]!=0 or results["R"]["rc"]==0 or "GLIBCXX_3.4.34" not in results["R"]["stderr"]:
        raise ValueError("Runtime symbol version control did not behave as expected")

if __name__=="__main__":
    main()
