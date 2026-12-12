"""Native GBS probing and in-root loader checks for the refresh driver."""

import base64
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess


PROBE = 'OFFLINE_PROFILE_ROOT_PREFLIGHT_OK'
LOADER = 'ld-linux-x86-64.so.2'
SYSTEM_LIB = ('/usr/lib64', '/lib64')
LOAD_ROW = re.compile(r'\s*(\S+)(?:\s+=>\s+(\S+))?\s+\(0x[0-9a-f]+\)\s*')


def scoped(workspace, value):
    path = Path(value)
    if not path.is_absolute() or path == workspace or path.resolve() != path or not path.is_relative_to(workspace):
        raise ValueError(f'Path outside or aliased within the workspace: {value}')
    return path


def command(argv, cwd, log, expected=(0,)):
    with log.open('xb') as out:
        p = subprocess.run(list(map(str, argv)), cwd=cwd, stdout=out, stderr=subprocess.STDOUT,
                           env={**os.environ, 'LC_ALL': 'C'})
    if p.returncode not in expected:
        raise RuntimeError(f'Command exited {p.returncode}: {log}')
    return p.returncode


def prepare_spec(data):
    if data.count(b'\n%build\n') != 1:
        raise ValueError('Expected a single %build scriptlet')
    return data.replace(b'\n%build\n', b'\n%build\necho ' + PROBE.encode() + b'\nexit 86\n')


def verify_probe(text, status):
    exact = re.compile(r'^(?:\[\s*\d+s\]\s+)?' + PROBE + r'\s*$', re.M)
    if (status != 1 or not exact.search(text) or 'Executing(%build)' not in text
            or not re.search(r'(?m)\+ exit 86\s*$', text)
            or re.search(r'(?m)\+ (?:/usr/bin/)?(?:cmake|ninja)(?:\s|$)', text)):
        raise RuntimeError('Build root preflight did not stop at the controlled %build sentinel')


def gbs_argv(settings, values, operation, jobs):
    gbs, config = settings['gbs'], settings['gbs_config']
    revision, checkout, root = values['revision'], values['checkout'], values['root']
    common = ['--upstream-branch', settings['upstream_branch'], '--upstream-tag', settings['upstream_tag'],
              '--no-patch-export', '--spec', 'llvm.spec']
    if operation == 'export':
        return [gbs, '-c', config, 'export', '--commit', revision, *common, '--outdir-directly',
                '-o', values['export'], checkout]
    macros = [macro.format(jobs=jobs) for macro in settings['defines']]
    if 'preview_defines' in settings:
        preview = [macro.format(jobs=jobs) for macro in settings['preview_defines']]
        encoded = base64.b64encode(json.dumps(preview).encode()).decode()
        macros.append(f'_offline_g4_preview_defines {encoded}')
    defines = [flag for macro in macros for flag in ('--define', macro)]
    return [gbs, '-c', config, 'build', '-A', 'x86_64', '-B', root, '-c', revision, *defines,
            '--threads=1', '--baselibs', '--style=tar', *common, checkout]


def native_probe(workspace, settings, actual_argv, jobs, attempt):
    source = scoped(workspace, settings['checkout'])
    root = scoped(workspace, settings['root'])
    revision = subprocess.check_output(['/usr/bin/git', '-C', source, 'rev-parse', 'HEAD'], text=True).strip()
    export = attempt / 'native-export'
    values = {'checkout': str(source), 'root': str(root), 'revision': revision, 'export': str(export)}
    if list(map(str, actual_argv)) != gbs_argv(settings, values, 'build', jobs):
        raise ValueError('Native build argv differs from the reviewed project contract')
    name = Path(settings['profile']) / settings['package_nvr']
    if name.is_absolute() or len(name.parts) != 2 or '..' in name.parts:
        raise ValueError('Invalid GBS staged-source path')
    command(gbs_argv(settings, values, 'export', jobs), source, attempt / 'gbs-export.log')
    if not (export / 'llvm.spec').is_file() or not any(p.is_file() for p in export.glob('*.tar.*')):
        raise RuntimeError('Native GBS export is missing its spec or source archive')
    if any(p.is_symlink() for p in export.rglob('*')):
        raise RuntimeError('Native GBS export contains an unexpected symbolic link')
    staged = root / 'local/sources' / name
    staged.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(export, staged, symlinks=True)

    probe = attempt / 'preflight-checkout'
    command(['/usr/bin/git', '-C', source, 'worktree', 'add', '--detach', '--no-checkout', probe, revision],
            source, attempt / 'preflight-worktree.log')
    command(['/usr/bin/git', '-C', probe, 'sparse-checkout', 'set', '--cone', 'packaging'],
            probe, attempt / 'preflight-sparse.log')
    command(['/usr/bin/git', '-C', probe, 'checkout', '--detach', revision], probe, attempt / 'preflight-checkout.log')
    spec = probe / 'packaging/llvm.spec'
    original = (staged / 'llvm.spec').read_bytes()
    spec.write_bytes(prepare_spec(spec.read_bytes()))
    command(['/usr/bin/git', '-C', probe, 'commit', '-am', 'Stop after local build root preparation'],
            probe, attempt / 'preflight-commit.log')
    probe_rev = subprocess.check_output(['/usr/bin/git', '-C', probe, 'rev-parse', 'HEAD'], text=True).strip()
    (staged / 'llvm.spec').write_bytes(prepare_spec(original))
    try:
        rc = command(gbs_argv(settings, {**values, 'checkout': str(probe), 'revision': probe_rev}, 'build', jobs),
                     probe, attempt / 'gbs-preflight.log', (0, 1))
        archived = root / 'local/repos' / name.parts[0] / 'x86_64/logs/fail' / name.parts[1] / 'log.txt'
        live = root / 'local/BUILD-ROOTS/scratch.x86_64.0/.build.log'
        log = archived if archived.is_file() else live
        verify_probe(log.read_text(errors='replace'), rc)
        shutil.copyfile(log, attempt / 'preflight-rpm.log')
        if log == archived:
            log.rename(attempt / 'preflight-original.log')
    finally:
        (staged / 'llvm.spec').write_bytes(original)


def loader_dependencies(trace, root, allow):
    result = {}
    for line in trace.splitlines():
        match = LOAD_ROW.fullmatch(line)
        if not match:
            raise RuntimeError(f'Unrecognized or unresolved loader record: {line}')
        label, path = match.groups()
        if label == 'linux-vdso.so.1' and path is None:
            continue
        path = path or label
        soname = PurePosixPath(label).name
        choices = {f'{d}/{soname}' for d in SYSTEM_LIB}
        if (soname not in allow or soname in result or path not in choices
                or (label != soname and (soname != LOADER or label not in choices))):
            raise RuntimeError(f'Unexpected runtime dependency: {line}')
        file = (root / path.lstrip('/')).resolve(strict=True)
        if not file.is_relative_to(root) or not file.is_file():
            raise RuntimeError(f'Runtime dependency escapes build root: {line}')
        if soname == LOADER and file != (root / 'usr/lib64' / LOADER).resolve(strict=True):
            raise RuntimeError(f'Unexpected ELF interpreter: {line}')
        result[soname] = file
    if LOADER not in result:
        raise RuntimeError('Loader record is missing')
    return result


def inspect_runtime(workspace, root, programs, allow, attempt):
    root = scoped(workspace, root)
    if not os.getuid():
        raise RuntimeError('Runtime inspection requires a non-root account')
    results = {}
    for count, program in enumerate(programs):
        if not PurePosixPath(program).is_absolute() or not (root / program.lstrip('/')).resolve(strict=True).is_relative_to(root):
            raise ValueError(f'Program is outside the build root: {program}')
        log = attempt / f'loader-{count}.log'
        argv = ['/usr/bin/bwrap', '--unshare-user', '--unshare-pid', '--unshare-net', '--cap-drop', 'ALL',
                '--clearenv', '--setenv', 'LC_ALL', 'C', '--ro-bind', root, '/', f'/usr/lib64/{LOADER}',
                '--inhibit-cache', '--library-path', '/usr/lib64', '--list', program]
        command(argv, attempt, log)
        results[program] = {name: str(file) for name, file in loader_dependencies(log.read_text(), root, allow).items()}
    return results
