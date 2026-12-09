#!/usr/bin/bash
set -uo pipefail

/usr/bin/python3 - <<'PY_CLEAN_206'
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

WORKSPACES = (Path('/home/linhao/Toolchain/development/llvm-optimize'), Path('/home/linhao/Toolchain/development/llvm-optimize-bolt'))
OWNER = 1000
TARGETS = (
    '/home/linhao/Toolchain/development/llvm-optimize/archive/task133-n-20261118/G1/gbs-root',
    '/home/linhao/Toolchain/development/llvm-optimize/archive/task160/run/G4/gbs-root',
    '/home/linhao/Toolchain/development/llvm-optimize/archive/task162/A-retry',
    '/home/linhao/Toolchain/development/llvm-optimize/archive/task162/A/gbs-driver',
    '/home/linhao/Toolchain/development/llvm-optimize/archive/task163/smoke/gbs-driver',
    '/home/linhao/Toolchain/development/llvm-optimize/archive/task179-2a/driver',
    '/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native',
    '/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation',
    '/home/linhao/Toolchain/development/llvm-optimize/temp/rebase-359934-20261111-r6/rehearsal',
)

def below(path, root):
    return path == root or path.is_relative_to(root)

def is_workspace_child(path):
    return any(path != root and below(path, root) for root in WORKSPACES)

def mountpoints():
    scan = subprocess.check_output(['/usr/bin/findmnt', '--json', '--list', '-o', 'TARGET'])
    return [Path(record['target']) for record in json.loads(scan)['filesystems']]

def account_paths():
    paths = set()
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit():
            continue
        try:
            if proc.stat().st_uid != OWNER:
                continue
            entries = [proc/'cwd', *(proc/'fd').iterdir()]
        except FileNotFoundError:
            continue
        for entry in entries:
            try:
                target = os.readlink(entry).removesuffix(' (deleted)')
            except (FileNotFoundError, ProcessLookupError):
                continue
            if target.startswith('/') and is_workspace_child(Path(target)):
                paths.add(Path(target))
    return paths

def tracked_in(root, path):
    if not below(path, root):
        return False
    result = subprocess.check_output(
        ['/usr/bin/git', '-c', 'safe.directory='+str(root), '-c', 'maintenance.auto=false',
         '-c', 'gc.auto=0', '-C', str(root), 'ls-files', '-z', '--', str(path)],
        env={**os.environ, 'GIT_NO_LAZY_FETCH':'1', 'GIT_OPTIONAL_LOCKS':'0'})
    return bool(result)

def scan_error(error):
    raise error

def git_storage_in(path):
    for root, dirs, files in os.walk(path, followlinks=False, onerror=scan_error):
        if '.git' in dirs or '.git' in files:
            return True
        if 'HEAD' in files and 'objects' in dirs and ('refs' in dirs or 'packed-refs' in files):
            return True
        if any(name.lower() in {'llvm_autofdo_bolt_agent', 'llvm-autofdo-bolt-agent',
                                'autofdo', 'kernel-optimization', 'kernel_optimization'} for name in dirs):
            return True
    return False

def check_git_ancestors(path):
    for p in path.parents:
        if p in WORKSPACES:
            return False
        if (p/'.git').exists() or ((p/'HEAD').is_file() and (p/'objects').is_dir()):
            return True
    return True

if os.geteuid() != 0:
    sys.exit('This script requires root.')
listed = tuple(Path(p) for p in TARGETS)
mounts = mountpoints()
for path in listed:
    for mount in mounts:
        within_workspace = is_workspace_child(mount) or mount in WORKSPACES
        if below(mount, path) or (within_workspace and below(path, mount)):
            sys.exit('Mount check failed. No paths removed. '+str(mount))
opened = account_paths()
approved = []
for path in listed:
    if not os.path.lexists(path):
        print('Absent', path, flush=True)
        continue
    try:
        actual = Path(subprocess.check_output(['/usr/bin/realpath', '-e', '--', str(path)], text=True).rstrip('\n'))
    except subprocess.CalledProcessError:
        print('Skipped unresolved path', path, flush=True)
        continue
    if actual != path or not is_workspace_child(actual):
        print('Skipped unsafe realpath', path, actual, flush=True)
        continue
    if any(below(used, actual) for used in opened):
        print('Skipped open path', actual, flush=True)
        continue
    if check_git_ancestors(actual) or any(tracked_in(root, actual) for root in WORKSPACES) or git_storage_in(actual):
        print('Skipped Git or out-of-scope data', actual, flush=True)
        continue
    approved.append(actual)
status = 0
for path in approved:
    print('Removing', path, flush=True)
    proc = subprocess.run(['/usr/bin/rm', '-rf', '--one-file-system', '--', str(path)])
    if proc.returncode:
        status = proc.returncode
sys.exit(status)
PY_CLEAN_206
status=$?
/usr/bin/df -h /home
exit "$status"
