"""Configure a G4 preview and check its compiler options against G1."""

import base64
import gzip
import json
from pathlib import Path
import re
import shlex
import subprocess
import tempfile


PREVIEW = 'offline-g4-compile-commands.json.gz'
RECOVERY = ('Use the same snapshot, build configuration and RPM optimization flags for G1 and G4. '
            'Correct the staging configuration and regenerate G1 before starting training.')
OPT_LEVEL = re.compile(r'-O(?:[0-9]+|s|z|g|fast)?$')
PROFILE_ACTIONS = ('-fprofile-generate', '-fprofile-instr-generate', '-fprofile-instr-use')
DEBUG = re.compile(r'-g(?:[0-9]+|dwarf.*|gdb.*|line.*|no-.*|z.*|modules.*|codeview.*|record.*)?$')


def definition(argument):
    return argument[2:].split('=', 1)[0].split(':', 1)[0] if argument.startswith('-D') else ''


def missing_project_options(build_conf, optflags):
    """Check the explicit target options supplied by the pinned build.conf."""
    directives = re.findall(r'(?mi)^\s*Optflags:\s+x86_64[ \t]+(.+)$', build_conf)
    if len(directives) != 1:
        raise ValueError('Cannot identify the snapshot x86_64 Optflags directive. ' + RECOVERY)
    target = [flag for flag in shlex.split(directives[0]) if flag.startswith('-m')]
    actual = shlex.split(optflags)
    return [flag for flag in target if flag not in actual]


def evaluated_options(expanded, optflags, variables=None, directory=None):
    """Evaluate the flag policy from the RPM-expanded G4 scriptlet."""
    if '\n%build\n' not in expanded:
        raise ValueError('Cannot find the expanded G4 build scriptlet. ' + RECOVERY)
    section = expanded.split('\n%build\n', 1)[1].split('\n%install\n', 1)[0]
    policy = re.search(r'(?ms)^TIZEN_LLVM_RELEASE=.*?^# END TIZEN_LLVM_FIXED_FLAGS$', section)
    cmake = re.search(r'(?m)^cmake \\\n((?:[^\n]*\\\n)*[^\n]+)', section)
    if not policy or not cmake:
        raise ValueError('Cannot find the expanded G4 flag policy and configure command. ' + RECOVERY)
    # Capture the complete RPM-expanded argv without running the recipe's
    # other commands or using a profile before G3 exists.
    script = (policy[0] + '\nset -u\n'
              'capture() { printf "\\0OFFLINE_G4_ARGV\\0"; printf "%s\\0" "$@"; }\n'
              'capture \\\n' + cmake[1] + '\n')
    flags = subprocess.check_output(
        ['/bin/sh', '-e', '-c', script], cwd=directory,
        env={**(variables or {}), 'PATH': '/usr/bin:/bin', 'LC_ALL': 'C',
             'CFLAGS': optflags, 'CXXFLAGS': optflags, 'LDFLAGS': '',
             'llvm_pgo_profile_dir': '/offline-g4-profile-not-generated'})
    configure = flags.split(b'\0OFFLINE_G4_ARGV\0', 1)[1].decode().split('\0')[:-1]
    if not any(arg.startswith('-DLLVM_PROFDATA_FILE=') for arg in configure):
        raise ValueError('Expanded G4 spec does not enable profile use. ' + RECOVERY)
    return configure


def ninja_rows(directory):
    result = subprocess.check_output(['/usr/bin/ninja', '-t', 'compdb', '-x'],
                                     cwd=directory, timeout=60)
    return json.loads(result)


def preview_defines(encoded):
    if not encoded:
        raise ValueError('G4 RPM macro inputs were not passed to the G1 staging adapter. ' + RECOVERY)
    macros = json.loads(base64.b64decode(encoded, validate=True))
    if not isinstance(macros, list) or any(not isinstance(value, str) for value in macros):
        raise ValueError('Invalid G4 RPM macro inputs. ' + RECOVERY)
    return macros


def capture_preview(directory, argv, spec, optflags,
                    rpm_defines=('_with_clang_pgo 1', '_without_clang_bolt 1')):
    defines = [part for value in rpm_defines for part in ('--define', value)]
    expanded = subprocess.check_output(
        ['/usr/bin/rpmspec', '-P', '--target', 'x86_64', *defines, str(spec)], text=True)
    config = {definition(arg): arg.split('=', 1)[1] for arg in argv
              if definition(arg) and '=' in arg}
    variables = {}
    if tf_path := config.get('TENSORFLOW_AOT_PATH'):
        variables['MLGO_AOT_DIR'] = str(Path(tf_path).parent)
        variables['MLGO_RUNTIME_OBJECTS'] = config['LLVM_MLGO_EMBED_TF_XLA_RUNTIME_OBJECTS']
    expected = evaluated_options(expanded, optflags, variables, directory)
    if '-S' in expected or '-B' in expected or definition(expected[-1]):
        raise ValueError('Unrecognized staging CMake source argument. ' + RECOVERY)
    source = (directory / expected[-1]).resolve(strict=True)
    forwarded = [arg for arg in expected[:-1] if definition(arg) != 'LLVM_PROFDATA_FILE']
    # G3 does not exist yet. Configure the comparison graph without the
    # profile-use file. The comparison excludes the PGO action options.
    with tempfile.TemporaryDirectory(dir=directory.parent, prefix='offline-g4-preview-') as temp:
        subprocess.run(['/usr/bin/cmake', *forwarded, '-S', source, '-B', temp], check=True)
        receipt = {'expanded_cmake_argv': expected, 'rpm_optflags': optflags, 'rpm_defines': rpm_defines,
                   'rows': ninja_rows(temp)}
    with gzip.open(directory / PREVIEW, 'wt', encoding='utf-8') as stream:
        json.dump(receipt, stream)


def signature(command, directory):
    tokens = shlex.split(command)
    # LLVM's instrumented dylib build passes this profiling-only option as
    # two forwarded cc1 operands. Preserve all other forwarded options.
    for index in range(len(tokens) - 4, -1, -1):
        if (tokens[index:index + 3] == ['-Xclang', '-mllvm', '-Xclang']
                and tokens[index + 3].partition('=')[0] == '-vp-counters-per-site'):
            del tokens[index:index + 4]
    args = iter(tokens)
    flags, debug = [], []
    for token in args:
        if token in ('-I', '-isystem', '-iquote', '-include', '-isysroot', '-o', '-MF', '-MT', '-MQ',
                     '-resource-dir', '--driver-mode'):
            next(args)
        elif DEBUG.fullmatch(token) or token.startswith(('-fdebug-', '-fno-debug-')):
            debug.append(token)
        elif token.partition('=')[0] in PROFILE_ACTIONS:
            continue
        elif token in ('-mllvm', '-Xclang', '-D', '-U', '-target', '--target'):
            value = next(args)
            if token == '-mllvm' and value.partition('=')[0] == '-vp-counters-per-site':
                continue
            flags.extend((token, value.replace(directory, '<build-directory>')))
        elif (OPT_LEVEL.fullmatch(token) or token.startswith(('-m', '--target=', '-D', '-U', '-f'))
              and not token.startswith(('-fcolor-diagnostics', '-fno-color-diagnostics', '-fdiagnostics-',
                                        '-frecord-gcc-switches', '-fno-record-gcc-switches'))):
            flags.append(token.replace(directory, '<build-directory>'))
    return flags, debug


def compile_options(rows, runtime_target):
    result = {}
    for row in rows:
        source = Path(row['file'])
        dest = Path(row['output'])
        directory = row['directory']
        if source.suffix not in {'.c', '.cc', '.cpp', '.cxx', '.C'} or dest.suffix != '.o':
            continue
        if dest.is_absolute():
            dest = dest.relative_to(directory)
        if runtime_target(str(dest)):
            continue
        if str(dest) in result:
            raise ValueError(f'Duplicate compile target for CFG comparison: {dest}')
        flags, debug = signature(row['command'], directory)
        result[str(dest)] = {'flags': flags, 'debug': debug}
    if not result:
        raise ValueError('No main C/C++ compilation edges available for the G1/G4 check. ' + RECOVERY)
    return result


def compare(g1_rows, g4_rows, runtime_target):
    actual = compile_options(g1_rows, runtime_target)
    expected = compile_options(g4_rows, runtime_target)
    missing = sorted(expected.keys() - actual.keys())
    extra = sorted(actual.keys() - expected.keys())
    differences, debug = {}, {}
    for target in sorted(expected.keys() & actual.keys()):
        before, after = actual[target], expected[target]
        if before['flags'] != after['flags']:
            differences[target] = {'g1': before['flags'], 'g4': after['flags']}
        if before['debug'] != after['debug']:
            debug[target] = {'g1': before['debug'], 'g4': after['debug']}
    return {'status': 'FAIL' if missing or extra or differences else 'PASS',
            'g1_edges': len(actual), 'g4_edges': len(expected), 'missing_in_g1': missing,
            'extra_in_g1': extra, 'differences': differences, 'debug_only_recorded': debug}
