"""Distinguish explicit correctness failures from execution failures."""
GATE_EXIT=78
GATE_MARKER="TASK245_CORRECTNESS_GATE: "


class CorrectnessGate(RuntimeError):
    pass


def worker(action,*args):
    try:
        return action(*args)
    except CorrectnessGate as error:
        print(GATE_MARKER+str(error),flush=True)
        return GATE_EXIT
    except RuntimeError as error:
        if str(error)!="Repeated L0 calibration produced different object files":
            raise
        print(GATE_MARKER+str(error),flush=True)
        return GATE_EXIT


def gate_message(status,lines):
    if status!=GATE_EXIT:
        return None
    return next((line[len(GATE_MARKER):] for line in lines if line.startswith(GATE_MARKER)),None)


def product_gate_line(label,message):
    if not message.startswith("BOLT_GATE_FAILED: "):
        return False
    failure=message.removeprefix("BOLT_GATE_FAILED: ")
    if label in ("ninja-gate","ninja-gate-bolt"):
        return failure.startswith(("PGO Ninja check found ", "PGO check missed main or runtime targets",
                                   "configured profdata identity mismatch", "configured profdata path mismatch"))
    if label in ("prepare","prepare-final-pair"):
        return any(term in failure.lower() for term in
                   ("sha256 mismatch","sha mismatch","digest mismatch","size mismatch","identity mismatch"))
    return False


def diagnostic_gate(stage,reason):
    if stage=="bolt-C" and "PT_GNU_STACK" in reason:
        return "EXPECTED_FAIL"
    if stage in {f"{kind}-{label}" for label in "ACD" for kind in ("bolt","object")} or stage.startswith("diag-"):
        return "FAIL"
    return None
