"""Publish the revised report once the active task 240 controller exits."""
import subprocess
import time

from prepare import work

while subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                      "llvm-opt-task240-weekend.service"]).returncode == 0:
    time.sleep(30)
subprocess.run(["/usr/bin/python3", "-u", "weekend.py", "--report-only"], cwd=work, check=True)
