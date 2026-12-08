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
PROD = Path(sys.argv[1]).resolve() if __name__ == '__main__' and len(sys.argv) > 1 else HERE/'product'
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
        if enabled is None:
            continue
        args += ['--define', ('_with_' if enabled else '_without_')+macro+' 1']
    return run(args+['-P', str(spec)])


def choose_calls(text, project, pgo, bolt, source):
    parser = check.helper_parser(PROD/'packaging/clang-bolt-helper.py')
    work = OUT/'work'
    work.mkdir(exist_ok=True)
    calls = []
    for line, template, invocation, argv in check.invocations(text, source/'clang-bolt-helper.py', work):
        parsed = vars(parser.parse_args(argv))
        calls.append({'line':line, 'argv':argv, 'args':parsed})
    counts = Counter(call['argv'][0] for call in calls)
    expected = {'pgo-prepare':int(pgo),
                'pgo-check-ninja':int(pgo)*(1+int(bolt)), 'pgo-inventory':int(pgo),
                'pgo-post':int(pgo), 'pipeline':int(bolt), 'post':int(bolt), 'unpack':int(bolt and not pgo)}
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


NOTICE = "echo 'PGO_PROFILE_FALLBACK: llvm_pgo_project is not set; using baseline build options'"
INVALID = "echo 'PGO configuration error: llvm_pgo_project must be T or D' >&2"
NAMES = ('llvm_speedup','hybrid_link','clang_bolt','clang_pgo')
ARCHES = ('x86_64','aarch64','armv7l')


def bash_check(script, *, check_syntax=False):
    argv = ['/bin/bash','--noprofile','--norc','-n' if check_syntax else '-s']
    return subprocess.run(argv, input=script, capture_output=True, text=True, cwd=OUT, timeout=15)


def main():
    version, _ = run(RPM+['--version'])
    assert '4.14.1' in version, version
    print(version.strip(), flush=True)
    current = PROD/'packaging/llvm.spec'
    baseline = OUT/'baseline.spec'
    target = OUT/'candidate.spec'
    baseline.write_text(probe(run(['/usr/bin/git', '-C', str(PROD), 'show', BASE+':packaging/llvm.spec'])[0]))
    target.write_text(probe(current.read_text()))
    qb = PROD.name == 'qb'
    source = OUT/'sources'
    records, diffs, base_cache = [], [], {}
    for arch, mode, selector, bits in product(ARCHES, 'TD', (False,'T','D','invalid'),
                                               product((0,1), (0,1), (0,1), (0,1,None))):
        defined_bits = dict(zip(NAMES,bits))
        switch_id = ''.join('d' if b is None else str(b) for b in bits)
        macro_id = selector or 'unset'
        case = f'{arch}-{mode}-{macro_id}-{switch_id}'
        observed, err = expand(target,arch,mode,defined_bits,selector=selector,source=source)
        eligible = arch=='x86_64' and bool(bits[0]) and bits[3] != 0
        selected = selector if selector in ('T','D') else (mode if qb and not selector else None)
        active = bool(eligible and selected)
        invalid = arch=='x86_64' and selector=='invalid'
        notice = bool(eligible and not qb and not selector)
        bolt = arch=='x86_64' and bool(bits[0] and bits[2])
        sections = sliced(observed)
        whole = '\n'.join(sum(sections.values(), []))
        pre = '\n'.join(sections['build']).split('\ncmake ',1)[0]
        assert whole.count(NOTICE)==int(notice),(case, 'notice')
        assert (INVALID in pre)==invalid,(case, 'invalid')
        for token in (' pgo-prepare ', ' pgo-check-ninja ', ' pgo-post ', ' pgo-inventory ',
                      '-DLLVM_PROFDATA_FILE=', '-DTIZEN_PGO_EXCLUDE_RUNTIMES=', '--retry-address-space-bytes'):
            assert (token in whole)==active,(case, token)
        assert (' --with-bolt' in whole)==bool(active and bolt),(case,'with-bolt')
        assert ('BOLT_WORK=' in whole)==bolt,(case,'baseline BOLT')
        assert (' unpack ' in whole)==bool(bolt and not active),(case,'baseline BOLT asset')
        if active:
            prepare, = (line for line in sections['build'] if ' pgo-prepare ' in line)
            assert f'{selected}-clang.profdata.xz' in prepare,(case,prepare)
            assert (f'{selected}-clang.fdata.xz' in prepare)==bolt,(case,prepare)
        if invalid:
            next_line = pre[pre.index(INVALID)+len(INVALID):].splitlines()[1]
            fail = bash_check(INVALID+'\n'+next_line+'\nprintf CMAKE_REACHED\n')
            assert fail.returncode==1 and 'must be T or D' in fail.stderr and not fail.stdout, (case, fail)
        if active:
            for name in ('build','install'):
                syntax = '\n'.join(sections[name]+(sections['install_post'] if name=='install' else []))+'\n'
                check_syntax = bash_check(syntax, check_syntax=True)
                assert check_syntax.returncode==0,(case,name,check_syntax.stderr)
        row = {'case':case,'project_profile_macro':macro_id,'toolchain_fixture':mode,'switches':defined_bits,
               'effective_pgo':active,'selected':selected if active else None,'notice':notice,
               'reject_before_cmake':invalid,'stderr':err}
        if not active and not invalid:
            base_key = (arch,mode,switch_id)
            if base_key not in base_cache:
                old, err_base = expand(baseline,arch,mode,defined_bits,selector=False,source=source)
                base_cache[base_key] = sliced(old), err_base
            base_sections, row['baseline_stderr'] = base_cache[base_key]
            grouped = {}
            for part, left in base_sections.items():
                right = sections[part]
                without_notice = [line for line in right if line.strip()!=NOTICE]
                norm = [line for line in left if line.strip()]
                assert norm==[line for line in without_notice if line.strip()], (case,part,'nonbaseline scriptlet')
                grouped[part] = 'exact' if left==right else ('notice+blank-only' if notice and part=='build' else 'blank-only')
                if left!=right:
                    diff = difflib.unified_diff(left,right,f'baseline/{case}/{part}',f'{PROD.name}/{case}/{part}',
                                                n=0,lineterm='')
                    diffs.append('\n'.join(diff))
            row['comparison'] = grouped
        records.append(row)
    (OUT/'matrix.json').write_text(json.dumps(records,indent=2)+'\n')
    (OUT/'fallback-scriptlets.diff').write_text('\n'.join(diffs)+'\n' if diffs else '')
    summary = Counter()
    for row in records:
        explicit = row['switches']['clang_pgo'] is not None
        summary['explicit' if explicit else 'default']+=1
        summary['enabled']+=row['effective_pgo']
        summary['invalid']+=row['reject_before_cmake']
        summary['compared']+='comparison' in row
        summary['notices']+=row['notice']
        summary['unset_compared']+='comparison' in row and row['project_profile_macro']=='unset'
        summary['unset_explicit_compared']+='comparison' in row and row['project_profile_macro']=='unset' and explicit
        summary['arm_compared']+='comparison' in row and row['case'].startswith(('aarch64','armv7l'))
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(f'{PROD.name}: {len(records)} expansions {dict(summary)}',flush=True)

    checked = []
    for mode,pgo,bolt in product('TD',(False,True),(False,True)):
        source = OUT/('sources with spaces' if pgo else 'sources')
        selector = False if qb else mode
        expanded,_ = expand(target,'x86_64',mode,dict(zip(NAMES,(True,True,bolt,pgo))),selector=selector,source=source)
        body = '\n'.join(sum(sliced(expanded).values(), []))
        calls = choose_calls(body,mode,pgo,bolt,source)
        checked.append({'project':mode,'project_macro':selector or 'unset','pgo':pgo,'bolt':bolt,
                        'result':'PASS','calls':calls})
    (OUT/'argv.json').write_text(json.dumps(checked,indent=2)+'\n')
    print(f'{PROD.name} helper argv {len(checked)}/8 PASS', flush=True)


if __name__ == '__main__':
    main()
