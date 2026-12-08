from collections import Counter
import difflib
import importlib.util
from itertools import product
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[1]
PROD = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE/'product'
OUT = HERE/'verify'/('rpm-'+PROD.name)
OUT.mkdir(parents=True, exist_ok=True)
TIZEN = HERE/'verify/tizen'
BASE = 'd690b3a182db27ea100b574c5b31c352ffc90aef'
LEGACY = WORKSPACE/'archive/task195/report-worktree/tools/skills/tizen-llvm-offline-profile/scripts/check_helper_argv.py'
MACHINE_MACROS = Path(str(WORKSPACE)+'-bolt')/'tools/bolt/results/fifth-review-20261111/rerun4/parse/toolchain-x86-debug.macros'
RPM = [str(TIZEN/'lib64/ld-linux-x86-64.so.2'), '--library-path', str(TIZEN/'usr/lib64')+':'+str(TIZEN/'lib64'),
       str(TIZEN/'usr/bin/rpmspec')]
RPM_DIR = TIZEN/'usr/lib/rpm'
ENV = {**os.environ, 'RPM_CONFIGDIR':str(RPM_DIR), 'LC_ALL':'C'}
MACROS = ':'.join(str(RPM_DIR/p) for p in (
    'macros', 'macros.d/macros.*', 'platform/%{_target}/macros', 'fileattrs/*.attr', 'tizen/macros'
))
if MACHINE_MACROS.is_file():
    MACROS += ':'+str(MACHINE_MACROS)
POST_BEGIN = 'TASK198_INSPECT_INSTALL_POST_BEGIN'
POST_END = 'TASK198_INSPECT_INSTALL_POST_END'

fixture = importlib.util.spec_from_file_location('fixture_argv', LEGACY)
check = importlib.util.module_from_spec(fixture)
fixture.loader.exec_module(check)


def run(args, cwd=OUT):
    state = subprocess.run(args, cwd=cwd, env=ENV, capture_output=True, timeout=60)
    if state.returncode:
        raise RuntimeError(f'command exited {state.returncode}: {args!r}\n{state.stderr.decode()}')
    return state.stdout.decode(), state.stderr.decode()


def probe(text):
    return text + f'\n{POST_BEGIN}\n%{{__spec_install_post}}\n{POST_END}\n'


def sliced(text):
    pre, post = text.split(POST_BEGIN, 1)
    post = post.split(POST_END, 1)[0]
    body = pre.split('\n%build\n', 1)[1]
    build, install = body.split('\n%install\n', 1)
    install = re.split(r'\n%(?:files\b|package\b|prep\b|check\b|post\b|changelog\b)', install, 1)[0]
    return {'build':build.splitlines(), 'install':install.splitlines(), 'install_post':post.splitlines()}


def expand(spec, arch, mode, switches, selector=True, source=None):
    args = RPM+['--macros', MACROS, '--target', arch+'-tizen-linux',
                '--define', '_sourcedir '+str(source or OUT/'sources'),
                '--define', '_topdir '+str(OUT/'rpm-top')]
    if mode == 'T':
        args += ['--define', '_toolchain clang']
    else:
        args += ['--undefine', '_toolchain']
    if selector is True:
        selector = mode
    if selector:
        args += ['--define', 'llvm_pgo_project '+selector]
    for macro, enabled in switches.items():
        args += ['--define', ('_with_' if enabled else '_without_')+macro+' 1']
    return run(args+['-P', str(spec)])


def choose_calls(text, project, pgo, bolt, source):
    # The shell expression returns the mode and ends with a closing parenthesis.
    # Parse the contained helper command, including paths and arguments.
    text = re.sub(r'llvm_pgo_mode=\$\((python3[^\n]+)\) \|\| exit', r'\1 || exit', text)
    parser = check.helper_parser(PROD/'packaging/clang-bolt-helper.py')
    work = OUT/'work'
    work.mkdir(exist_ok=True)
    calls = []
    for line, template, invocation, argv in check.invocations(text, source/'clang-bolt-helper.py', work):
        parsed = vars(parser.parse_args(argv))
        calls.append({'line':line, 'argv':argv, 'args':parsed})
    counts = Counter(call['argv'][0] for call in calls)
    expected = {'pgo-prepare':int(pgo), 'pgo-mode':2*int(pgo),
                'pgo-check-ninja':int(pgo)*(1+int(bolt)), 'pgo-inventory':int(pgo),
                'pgo-post':int(pgo), 'pipeline':int(bolt), 'post':int(bolt), 'unpack':int(bolt)}
    if any(counts[k] != v for k, v in expected.items()):
        raise AssertionError((project, pgo, bolt, counts, expected))
    for call in calls:
        cmd = call['argv'][0]
        parsed = call['args']
        if cmd.startswith('pgo-'):
            assert parsed['project'] == project, call
            assert parsed['manifest'] == str(source/'llvm-profiles.manifest'), call
        if cmd == 'pgo-prepare':
            assert parsed['profile'] == str(source/f'{project}-clang.profdata.xz'), call
            assert parsed['bolt_profile'] == (str(source/f'{project}-clang.fdata.xz') if bolt else None), call
        elif cmd.startswith('pgo-'):
            assert parsed['with_bolt'] is bolt, call
        elif cmd == 'pipeline' and pgo:
            assert parsed['pgo_project'] == project and parsed['pgo_manifest'] == str(source/'llvm-profiles.manifest'), call
    return calls


def main():
    version, _ = run(RPM+['--version'])
    assert '4.14.1' in version, version
    print(version.strip(), flush=True)
    current = PROD/'packaging/llvm.spec'
    baseline = OUT/'baseline.spec'
    target = OUT/'candidate.spec'
    baseline.write_text(probe(run(['/usr/bin/git', '-C', str(PROD), 'show', BASE+':packaging/llvm.spec'])[0]))
    target.write_text(probe(current.read_text()))
    names = ('llvm_speedup','hybrid_link','clang_bolt','clang_pgo')
    records, diffs, errors = [], [], []
    source = OUT/'sources'
    for arch, mode, bits in product(('x86_64','aarch64','armv7l'), 'TD', product((0,1), repeat=4)):
        flags = dict(zip(names, bits))
        case = f'{arch}-{mode}-'+''.join(str(b) for b in bits)
        observed, err = expand(target, arch, mode, flags, source=source)
        expected_on = bool(arch == 'x86_64' and bits[0] and bits[3])
        sections = sliced(observed)
        script = '\n'.join(sum(sections.values(), []))
        assert (' pgo-prepare ' in script) == expected_on, case
        assert (' pgo-post ' in script) == expected_on, case
        assert (' pgo-check-ninja ' in script) == expected_on, case
        assert ('--retry-address-space-bytes' in script) == expected_on, case
        assert (' --with-bolt' in script) == bool(expected_on and bits[2]), case
        assert ('BOLT_WORK=' in script) == bool(arch == 'x86_64' and bits[0] and bits[2]), case
        if expected_on:
            syntax = '\n'.join(sections['install'] + sections['install_post']) + '\n'
            shell = subprocess.run(['/bin/bash', '--noprofile', '--norc', '-n'], input=syntax,
                                   capture_output=True, text=True, cwd=OUT, timeout=15)
            assert shell.returncode == 0, (case, shell.stderr)
        row = {'case':case, 'flags':flags, 'effective_pgo':expected_on, 'stderr':err}
        if not expected_on:
            before, base_err = expand(baseline, arch, mode, flags, source=source)
            old = sliced(before)
            row['baseline_stderr'] = base_err
            row['compared'] = {}
            for section in old:
                left, right = old[section], sections[section]
                normalized = [[line for line in lines if line.strip()] for lines in (left,right)]
                row['compared'][section] = 'exact' if left == right else (
                    'blank-only' if normalized[0] == normalized[1] else 'DIFF')
                if left != right:
                    context = 0 if normalized[0] == normalized[1] else 2
                    diff = '\n'.join(difflib.unified_diff(left, right, f'baseline/{case}/{section}',
                                                          f'release/{case}/{section}', n=context, lineterm=''))
                    diffs.append(diff)
                    if normalized[0] != normalized[1]:
                        errors.append(case+'/'+section)
        records.append(row)
    (OUT/'matrix.json').write_text(json.dumps(records, indent=2)+'\n')
    (OUT/'off-scriptlets.diff').write_text('\n'.join(diffs)+'\n' if diffs else '')
    off = [r for r in records if not r['effective_pgo']]
    print(f'{len(records)} expanded, {len(off)} effective PGO-off, '
          f'{sum(r["case"].startswith("x86_64") for r in off)} x86_64 PGO-off, {len(errors)} substantive differences', flush=True)
    assert not errors, errors

    checks = []
    for mode, pgo, bolt in product('TD', (False,True), (False,True)):
        # Exercise quoted paths in the new enabled branch. Legacy paths must
        # retain their original expansion when PGO is off.
        source = OUT/('sources with spaces' if pgo else 'sources')
        expanded, _ = expand(target, 'x86_64', mode, dict(zip(names,(True,True,bolt,pgo))), source=source)
        sections = sliced(expanded)
        body = '\n'.join(sum(sections.values(), []))
        calls = choose_calls(body, mode, pgo, bolt, source)
        checks.append({'project':mode,'pgo':pgo,'bolt':bolt,'status':'PASS','calls':calls})
    (OUT/'argv.json').write_text(json.dumps(checks, indent=2)+'\n')
    print(f'helper argv {len(checks)}/8 PASS', flush=True)

    fallback = {}
    switches = dict(zip(names, (True,True,True,True)))
    for project in ('T','D'):
        for selector in (False, 'invalid', 'D' if project == 'T' else 'T'):
            text, _ = expand(target, 'x86_64', project, switches, selector=selector)
            script = '\n'.join(sum(sliced(text).values(), []))
            mode = f'{project}/{selector}'
            if selector is False:
                assert 'PGO_PROFILE_FALLBACK' in script and 'pgo-prepare' not in script and 'pgo-post' not in script, mode
            elif selector == 'invalid':
                assert 'Invalid llvm_pgo_project' in script and 'pgo-prepare' not in script, mode
            else:
                assert f'{selector}-clang.profdata.xz' in script and 'pgo-post' in script, mode
            fallback[mode] = 'PASS'
    (OUT/'explicit-project.json').write_text(json.dumps(fallback, indent=2)+'\n')


if __name__ == '__main__':
    main()
