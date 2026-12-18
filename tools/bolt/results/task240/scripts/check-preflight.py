"""Exercise the experiment driver's light configure, argv and timing paths."""
import json
import subprocess as sp

from benchmark import compile_one, old, sample, scratch, tizen, verified, compilers
from prepare import instrumentation_runtime, evidence, inside, receipt, sandbox, source
from training import flags_gate, ir, configure

instrumentation_runtime()
ir.mkdir(exist_ok=True)
(ir / "CMakeCache.txt").unlink(missing_ok=True)
configure(ir,"instrumented",6)
flags_gate()
scratch.mkdir(exist_ok=True)
checks={}
for suite,path in (("chromium",old/"chromium-inputs.json"),("tizen",tizen)):
    rows=json.loads(path.read_text())
    if suite=="tizen":
        rows=rows["single_inputs"]
    tu=rows[-1]
    for compiler in ("G","T3"):
        verified(compiler,compilers[compiler])
        checks[f"{suite}-{compiler}"]=compile_one(tu,1,compiler)
cfg=source/"build-pgo"
argv=[*sandbox(f"{inside}/{cfg.name}"),"ninja","-n","-j","6","clang","llvm-strip"]
nn=sp.check_output(argv,text=True)
receipt("light-preflight.json", {"ninja_clang_plan_lines":len(nn.splitlines()),"smoke":checks,"environment":sample([1,2])})
