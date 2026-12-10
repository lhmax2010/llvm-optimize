from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

task = Path(__file__).resolve().parent
root = task/'local/pgo-fixture'
root.mkdir(exist_ok=True)
output = task/'local/evidence/pgo-match'
output.mkdir(parents=True, exist_ok=True)
code = task/'report/tools/skills/tizen-llvm-offline-profile/scripts/pgo_match.py'
sys.path.insert(0,str(code.parent))
import pgo_match

tizen = task/'local/tizen/usr'
rt = task.parent/'keep-196/runtime/D'
clang = (rt/'ld-linux-x86-64.so.2', '--library-path', rt, '--argv0', tizen/'bin/clang++',
         tizen/'bin/clang-22', '-fintegrated-cc1', '-resource-dir', tizen/'lib64/clang/22')
profdata = (task/'local/llvm-profdata',)
diagnostic_flags = [
    '-pgo-warn-missing-function', '-no-pgo-warn-mismatch=false',
    '-no-pgo-warn-mismatch-comdat-weak=false', '-print-after=pgo-instr-use', '-print-module-scope',
]
inputs = {
    'shared.hpp': '''extern volatile int salt;
inline __attribute__((noinline)) int shared(int x) { return x + 7; }
''',
    'main.cpp': '''extern "C" int left(int);
extern "C" int right(int);
extern "C" int cold(int);
extern "C" int removed(int);
volatile int salt;
volatile int result;
int main(int argc, char**) {
    for (int i = 0; i < 1000; ++i) {
        result += left(i + argc);
        result += right(i + argc);
    }
    result += cold(argc);
    result += removed(argc);
    return 0;
}
''',
    'a/worker.cpp': '''#include "../shared.hpp"
static __attribute__((noinline)) int twin(int x) { return x + 2; }
extern "C" __attribute__((noinline)) int hot(int x) { return x + 6; }
extern "C" int left(int x) { return shared(x) + hot(x) + twin(x); }
''',
    'b/worker.cpp': '''#include "../shared.hpp"
static __attribute__((noinline)) int twin(int x) { return x + 3; }
extern "C" int right(int x) { return shared(x) + twin(x); }
''',
    'other.cpp': '''extern volatile int salt;
extern "C" int cold(int x) { return x + 8; }
extern "C" int removed(int x) { return x + 9; }
''',
}
units = tuple(name for name in inputs if name.endswith('.cpp'))
trace = []

def invoke(argv, log):
    began = monotonic()
    argv = list(map(str, argv))
    with log.open('wb') as stream:
        result = subprocess.run(argv, cwd=root, stdout=stream, stderr=subprocess.STDOUT, timeout=240)
    trace.append({'argv':argv,'seconds':round(monotonic()-began,3),'output':str(log),'rc':result.returncode})
    (output/'commands.json').write_text(json.dumps(trace,indent=2)+'\n')
    result.check_returncode()

def write(changes):
    for name,text in (inputs|changes).items():
        path = root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

def edit(name, old, new):
    assert inputs[name].count(old)==1
    return {name: inputs[name].replace(old,new)}

def text_weights(path):
    # Independent check against the TextInstrProf serialization.
    blocks = path.read_text().split('\n\n')
    totals = {}
    for block in blocks:
        lines = block.splitlines()
        if '# Counter Values:' not in lines:
            continue
        start = lines.index('# Func Hash:')
        count = int(lines[lines.index('# Num Counters:')+1])
        begin = lines.index('# Counter Values:')+1
        name = lines[start-1]
        assert name not in totals, name
        totals[name] = sum(int(value) for value in lines[begin:begin+count])
    assert totals
    return totals

def run():
    write({})
    for name,text in inputs.items():
        fixture = output/'fixture'/name
        fixture.parent.mkdir(parents=True, exist_ok=True)
        fixture.write_text(text)
    invoke([*clang,'--version'],output/'clang-version.txt')
    invoke([*profdata,'--version'],output/'profdata-version.txt')
    objects = []
    for i,name in enumerate(units):
        obj = root/f'train-{i}.o'
        invoke([*clang,'-O2',f'-fprofile-generate={root / "raw"}','-c',name,'-o',obj],root/f'train-{i}.log')
        objects.append(obj)
    invoke([*clang, f'-fprofile-generate={root / "raw"}',*objects,'-o',root/'train'],root/'link.log')
    invoke([root/'train'],root/'train.log')
    profile = root/'trained.profdata'
    invoke([*profdata,'merge',root/'raw','-o',profile],root/'merge.log')
    invoke([*profdata,'merge','--text',profile,'-o',output/'profile-counters.txt'],root/'profile-export.log')
    invoke([*profdata,'show','--all-functions','--counts',profile],output/'profile-show.txt')
    independent = text_weights(output/'profile-counters.txt')
    assert pgo_match.profile_weights((output/'profile-show.txt').read_text().splitlines()) == independent
    total = sum(independent.values())
    shared, = (name for name in independent if '6shared' in name)
    local_names = sorted(name for name in independent if 'twin' in name)
    assert len(local_names)==2
    left, = (name for name in local_names if name.startswith('a/worker.cpp;'))
    right, = (name for name in local_names if name.startswith('b/worker.cpp;'))
    case_changes = {
        'a-unchanged': ({},set(),set(),set(),False),
        'b-hot': (edit('a/worker.cpp','return x + 6;', 'return x > salt ? x + 6 : x - 6;'),
                  {'hot'},set(),set(),False),
        'c-cold': (edit('other.cpp','return x + 8;', 'return x > salt ? x + 8 : x - 8;'),
                   {'cold'},set(),set(),False),
        'd-inline': (edit('shared.hpp','return x + 7;', 'return x > salt ? x + 7 : x - 7;'),
                     {shared},set(),set(),False),
        'e-removed': ({**edit('other.cpp','extern "C" int removed(int x) { return x + 9; }',
                              'extern "C" int new_function(int x) { return x + 9; }'),
                       **edit('main.cpp','    result += removed(argc);\n','')},
                      set(),{'removed'},{'new_function'},False),
        'f-thinlto': (edit('a/worker.cpp','return x + 6;', 'return x > salt ? x + 6 : x - 6;'),
                      {'hot'},set(),set(),True),
        'g-static': (edit('a/worker.cpp','return x + 2;', 'return x > salt ? x + 2 : x - 2;'),
                     {left},set(),set(),False),
    }
    summary = {}
    for case,(patch,mismatches,absent,missing,thin) in case_changes.items():
        write(patch)
        directory = output/case
        directory.mkdir(exist_ok=True)
        for name,text in patch.items():
            path = directory/'changed'/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        log_paths=[]
        for i,name in enumerate(units):
            log = directory/f'tu-{i}.log'
            invoke([*clang,'-O2', *(['-flto=thin'] if thin else []),
                    f'-fprofile-instr-use={profile}',
                    *(arg for option in diagnostic_flags for arg in ('-mllvm', option)),
                    '-c',name,'-o',root/f'{case}-{i}.o'],log)
            log_paths.append(log)
        if thin:
            linked = root/f'{case}-program'
            invoke([*clang,'-flto=thin',f'--ld-path={task/"local/ld.lld"}',
                    *(root/f'{case}-{i}.o' for i in range(len(units))),'-o',linked],
                   directory/'thinlto-link.log')
            invoke([linked],directory/'thinlto-execution.log')
        measured = directory/'measurement.json'
        invoke([sys.executable,'-B',code,'--llvm-profdata',profdata[0],'--profdata',profile,
                '--output',measured,*(arg for log in log_paths for arg in ('--log',log))],
               directory/'measurement-command.log')
        result = json.loads(measured.read_text())
        weightsum = sum(independent[name] for name in mismatches)
        absent_sum = sum(independent[name] for name in absent)
        discarded = Counter(name for log in log_paths for line in log.read_text().splitlines()
                            if (match := pgo_match.WARNING.search(line))
                            and match['kind'].endswith('(hash mismatch)') for name in (match['name'],))
        expected = {'mismatch':sorted(mismatches),'missing':sorted(missing),
                    'absent':sorted(absent),'weight':str(Fraction(weightsum,total)),
                    'absent_weight':str(Fraction(absent_sum,total))}
        ok = result['complete'] and result['functions']['mismatch']==expected['mismatch'] and (
            result['functions']['missing']==expected['missing']
            and result['profile_only']['functions']==expected['absent']
            and result['mismatch_weight']['fraction']==expected['weight']
            and result['profile_only']['weight']['fraction']==expected['absent_weight'])
        if case=='d-inline':
            ok = ok and discarded[shared]==2 and result['counts']['mismatch']==1
        if case=='g-static':
            ok = ok and right in result['functions']['matched']
        if case=='f-thinlto':
            reference = json.loads((output/'b-hot/measurement.json').read_text())
            ok = ok and all(result[key]==reference[key] for key in ('counts','functions','mismatch_weight','profile_only'))
        summary[case] = {'pass':ok,'expected':expected,'measured':result,'diagnostic_counts':dict(discarded)}
        (output/'fixture-results.json').write_text(json.dumps(summary,indent=2)+'\n')
        print(case,'PASS' if ok else 'FAIL', json.dumps(expected),flush=True)
    return all(case['pass'] for case in summary.values())

if __name__=='__main__':
    sys.exit(not run())
