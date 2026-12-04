from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess


LOADER = 'ld-linux-x86-64.so.2'
LIBDIRS = (PurePosixPath('/usr/lib64'), PurePosixPath('/lib64'))
MAPPING = re.compile(r'\s*(\S+)\s+=>\s+(\/\S+)\s+\(0x[0-9a-f]+\)\s*')
PLAIN = re.compile(r'\s*(\S+)\s+\(0x[0-9a-f]+\)\s*')


def check_trace(text, root, allowed):
    """Check paths returned by the loader running inside the build root."""
    libraries = {}
    for line in text.splitlines():
        if match := MAPPING.fullmatch(line):
            label, filename = match.groups()
        elif match := PLAIN.fullmatch(line):
            label = filename = match[1]
            if label == 'linux-vdso.so.1':
                continue
            if label not in {str(directory / LOADER) for directory in LIBDIRS}:
                raise RuntimeError(f'Unexpected runtime dependency: {line}')
        else:
            raise RuntimeError(f'Unrecognized or unresolved runtime dependency: {line}')

        name = PurePosixPath(label).name
        if label != name and (name != LOADER or PurePosixPath(label).parent not in LIBDIRS):
            raise RuntimeError(f'Unexpected runtime dependency: {line}')
        approved_paths = {str(directory / name) for directory in LIBDIRS}
        if name not in allowed or filename not in approved_paths or name in libraries:
            raise RuntimeError(f'Unexpected runtime dependency: {line}')
        source = (root / filename.removeprefix('/')).resolve(strict=True)
        if not source.is_relative_to(root) or not source.is_file():
            raise RuntimeError(f'Runtime dependency escapes the build root: {line}')
        if name == LOADER and source != (root / 'usr/lib64' / LOADER).resolve(strict=True):
            raise RuntimeError(f'Runtime dependency resolves to the wrong loader: {line}')
        libraries[name] = source
    if LOADER not in libraries:
        raise RuntimeError('The loader did not identify its own runtime dependency')
    return libraries


def trace(root, program, fixture=None, library_fixture=None):
    from handoff import namespace_command

    loader = str(LIBDIRS[0] / LOADER)
    command = namespace_command(root, ())
    command = [*command[:command.index('/usr/bin/env')], '--clearenv', '--setenv', 'LC_ALL', 'C',
               loader, '--inhibit-cache', '--library-path', str(LIBDIRS[0]), '--list', str(program)]
    for source, target in ((fixture, program), (library_fixture, LIBDIRS[0])):
        if source:
            index = command.index('--chdir')
            command[index:index] = ['--ro-bind', str(source), str(target)]
    result = subprocess.run(command, text=True, capture_output=True, timeout=30)
    return {'argv': command, 'stdout': result.stdout, 'stderr': result.stderr,
            'returncode': result.returncode}


def collect(root, programs, allowed):
    traces = []
    libraries = {}
    for program in programs:
        row = trace(root, program)
        traces.append(row)
        if row['returncode']:
            raise RuntimeError(f"In-root loader failed for {program}: {row['stderr']}")
        for name, source in check_trace(row['stdout'], root, allowed).items():
            if libraries.setdefault(name, source) != source:
                raise RuntimeError(f'Inconsistent runtime dependency: {name}')
    return libraries, traces


def copy_runtime(libraries, dest, identity):
    dest.mkdir()
    receipts = []
    for name, source in sorted(libraries.items()):
        target = dest / name
        shutil.copy2(source, target)
        row = identity(target)
        if row['sha256'] != identity(source)['sha256']:
            raise RuntimeError(f'Copied runtime dependency changed: {name}')
        receipts.append(row)
    return receipts
