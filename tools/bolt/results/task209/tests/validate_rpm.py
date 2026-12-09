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

HERE = Path(os.environ.get('TASK209_DIR', Path(__file__).parent)).resolve()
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


def expand(spec, arch, mode, switches, source=None):
    args = RPM+['--macros', MACROS, '--target', arch+'-tizen-linux',
                '--define', '_sourcedir '+str(source or OUT/'sources'),
                '--define', '_topdir '+str(OUT/'rpm-top')]
    if mode == 'unset':
        args += ['--undefine', '_toolchain']
    else:
        args += ['--define', '_toolchain '+mode]
    for macro, enabled in switches.items():
        if enabled is not None:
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


NOTICE = "echo 'PGO_PROFILE_FALLBACK: unsupported _toolchain value, using baseline build options'"
NAMES = ('llvm_speedup','hybrid_link','clang_bolt','clang_pgo')
ARCHES = ('x86_64','aarch64','armv7l')
MODES = {'unset':'D','clang':'T','gcc':None}


def scriptlets(sections):
    return '\n'.join(line for section in sections.values() for line in section)


def main():
    version, _ = run(RPM+['--version'])
    assert '4.14.1' in version, version
    print(version.strip(), flush=True)
    baseline = OUT/'baseline.spec'
    baseline.write_text(probe(run(['/usr/bin/git','-C',str(PROD),'show',BASE+':packaging/llvm.spec'])[0]))
    target = OUT/'candidate.spec'
    target.write_text(probe((PROD/'packaging/llvm.spec').read_text()))
    source = OUT/'sources'
    records, diffs, totals = [], [], Counter()
    switches = tuple(product((0,1),(0,1),(0,1),(0,1,None)))
    for arch, mode, bits in product(ARCHES,MODES,switches):
        flags = dict(zip(NAMES,bits))
        case = f"{arch}-{mode}-"+''.join('d' if b is None else str(b) for b in bits)
        observed, stderr = expand(target,arch,mode,flags,source)
        sections = sliced(observed)
        whole = scriptlets(sections)
        eligible = arch=='x86_64' and bool(bits[0]) and bits[3]!=0
        selected = MODES[mode] if eligible else None
        active = bool(selected)
        notice = eligible and mode=='gcc'
        bolt = arch=='x86_64' and bool(bits[0] and bits[2])
        assert whole.count(NOTICE)==int(notice),(case,'baseline notice')
        assert 'llvm_pgo_project' not in observed,(case,'removed macro')
        for token in (' pgo-prepare ', ' pgo-check-ninja ', ' pgo-post ', ' pgo-inventory ',
                      '-DLLVM_PROFDATA_FILE=', '-DTIZEN_PGO_EXCLUDE_RUNTIMES=', '--retry-address-space-bytes'):
            assert (token in whole)==active,(case,token)
        assert (' --with-bolt' in whole)==bool(active and bolt),(case,'paired BOLT')
        assert ('BOLT_WORK=' in whole)==bolt,(case,'baseline BOLT')
        assert (' unpack ' in whole)==bool(bolt and not active),(case,'baseline BOLT asset')
        if active:
            prepare, = (line for line in sections['build'] if ' pgo-prepare ' in line)
            assert f'{selected}-clang.profdata.xz' in prepare,(case,prepare)
            assert (f'{selected}-clang.fdata.xz' in prepare)==bolt,(case,prepare)
            for phase in ('build','install'):
                content=sections[phase]+(sections['install_post'] if phase=='install' else [])
                check_syntax=subprocess.run(['/usr/bin/bash','--noprofile','--norc','-n'],
                    input='\n'.join(content)+'\n',text=True,capture_output=True,timeout=15)
                assert check_syntax.returncode==0,(case,phase,check_syntax.stderr)
        row={'case':case,'toolchain':mode,'switches':flags,'selected':selected,
             'fallback_notice':notice,'stderr':stderr}
        if not active:
            old, err_base=expand(baseline,arch,mode,flags,source)
            row['baseline_stderr']=err_base
            grouped={}
            for section, left in sliced(old).items():
                right=sections[section]
                assert [line for line in left if line.strip()]==[
                    line for line in right if line.strip() and line.strip()!=NOTICE],(case,section)
                grouped[section]='exact' if left==right else (
                    'notice+blank-only' if notice and section=='build' else 'blank-only')
                if left!=right:
                    diff=difflib.unified_diff(left,right,f'baseline/{case}/{section}',
                        f'{PROD.name}/{case}/{section}',n=0,lineterm='')
                    diffs.append('\n'.join(diff))
            row['comparison']=grouped
        records.append(row)
        totals['expansions']+=1
        totals['active_'+selected if active else 'baseline']+=1
        totals['arm_baseline']+=arch!='x86_64' and not active
        totals['fallback_notices']+=notice
    (OUT/'matrix.json').write_text(json.dumps(records,indent=2)+'\n')
    (OUT/'fallback-scriptlets.diff').write_text('\n'.join(diffs)+'\n' if diffs else '')
    (OUT/'summary.json').write_text(json.dumps(dict(totals),indent=2)+'\n')
    print(f'{PROD.name}: {dict(totals)}',flush=True)

    checked=[]
    for mode, pgo, bolt in product(('clang','unset'),(False,True),(False,True)):
        source=OUT/('sources with spaces' if pgo else 'sources')
        expanded,_=expand(target,'x86_64',mode,dict(zip(NAMES,(True,True,bolt,pgo))),source)
        calls=choose_calls(scriptlets(sliced(expanded)),MODES[mode],pgo,bolt,source)
        checked.append({'toolchain':mode,'project':MODES[mode],'pgo':pgo,'bolt':bolt,
                        'result':'PASS','calls':calls})
    (OUT/'argv.json').write_text(json.dumps(checked,indent=2)+'\n')
    print(f'{PROD.name} helper argv {len(checked)}/8 PASS',flush=True)


if __name__=='__main__':
    main()
