"""Run the package payload checker against three previously produced RPMs."""
import json
import os
from pathlib import Path
import subprocess

from test_pgo_review import HERE, h

root = HERE/'verify/installed-fixture'
root.mkdir(exist_ok=True)
rpm_dir = HERE.parent/'keep-196/rpm/D-G4'
rpms = [next(rpm_dir.glob(name+'-22*.rpm')) for name in ('clang','compiler-rt','libomp','libomp-devel')]
for rpm in rpms:
    crc = h.digest(rpm)
    with subprocess.Popen(['/usr/bin/rpm2cpio', str(rpm)], stdout=subprocess.PIPE) as extraction:
        subprocess.run(['/usr/bin/cpio','--extract','--make-directories','--preserve-modification-time','--quiet',
                        '--no-absolute-filenames'], cwd=root, stdin=extraction.stdout, check=True, timeout=180)
        assert extraction.wait(timeout=10) == 0
    print('RPM_FIXTURE', rpm.name, rpm.stat().st_size, crc, flush=True)
state = {'build':str(HERE/'verify')}
os.environ['RPM_BUILD_ROOT'] = str(root)
inventory = HERE/'verify/historical-rpm-inventory.json'
inventory.write_text(json.dumps(h.pgo_payload(root), indent=2)+'\n')
result = h.pgo_runtime_dependencies(root, state, inventory)
(HERE/'verify/historical-rpm-audit.json').write_text(json.dumps(result, indent=2)+'\n')
