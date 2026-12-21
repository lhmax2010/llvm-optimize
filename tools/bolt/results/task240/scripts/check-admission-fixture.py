"""Check the 229-based admission and retry logic without compiling."""
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import benchmark as b

cpus = [1, 2]
env = {"cpus": {cpu: {"scaling_governor": "performance"} for cpu in cpus}}
idle, noisy = {1: .10, 2: .02}, {1: .101, 2: .02}
assert b.quiet(cpus, env, env, idle, idle)
assert not b.quiet(cpus, env, env, idle, noisy)
assert not b.quiet(cpus, env, {"cpus": {1: {"scaling_governor": "powersave"}}}, idle, idle)
with TemporaryDirectory(dir=b.work) as tmp:
    evidence = Path(tmp)
    (evidence / "fixture/calibration").mkdir(parents=True)

    def save(name, data):
        (evidence / name).write_text(json.dumps(data))

    variants = ["L0", "L3"]
    hashes = {"L0": "x", "L3": "y"}
    with (patch.object(b, "evidence", evidence), patch.object(b, "receipt", save),
          patch.object(b, "sample", return_value=env),
          patch.object(b, "phase_environment", return_value=env),
          patch.object(b, "idle_window", side_effect=[(idle, []), (noisy, []), (idle, []), (idle, [])]),
          patch.object(b, "glibc_ticks", return_value={}),
          patch.object(b, "noise_wait") as wait,
          patch.object(b, "admit_benchmark", return_value="calibration/retry.json"),
          patch.object(b, "measure_batch", return_value=([{"tu": "test"}], 1.0)) as measure):
        result, calibration = b.run_controlled_round([], cpus, 0, variants, variants, hashes, "fixture", "initial")
        assert calibration == "calibration/retry.json" and wait.call_count == 1
        assert measure.call_count == 4
        assert all(value["identities"] == hashes for value in result)
        assert len(list((evidence / "fixture/calibration").glob("rejected-round-*.json"))) == 1
        again, _ = b.run_controlled_round([], cpus, 0, variants, variants, hashes, "fixture", None)
        assert again == json.loads(json.dumps(result)) and measure.call_count == 4
print("Admission fixture PASS. 10% boundary, noise rejection, retry and resume verified.")
