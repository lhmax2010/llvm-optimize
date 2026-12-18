"""Prove the L0 relink plan and published pair identity without compiling."""
import json
from pathlib import Path
from llvm_stage import command
from prepare import helper, inside, receipt, sha, source

build=source/"build-pgo"
at=f"{inside}/{build.name}"
edge=build/"preflight-link.original"
command(build,"preflight-link-edge","ninja","-t","commands","-s","bin/clang-22",output=edge)
command(build,"preflight-replay-parse","python3","-B",helper,"replay","preflight-link.original",
        f"{at}/preflight-clang-relocs",f"{at}/preflight-clang-relocs.d","preflight-replay.sh")
receipt("L0-relink-preflight.json",{"link_edge_sha256":sha(edge),
                                     "replay_sha256":sha(build/"preflight-replay.sh"),
                                     "contains_emit_relocs":"--emit-relocs" in (build/"preflight-replay.sh").read_text()})
