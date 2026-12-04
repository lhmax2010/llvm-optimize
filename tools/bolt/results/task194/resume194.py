import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

A = Path(__file__).resolve().parent
W = A.parents[1]
OLD = W / 'archive/task193'
T_RUN = W / 'archive/task160/run'
sys.path[:0] = [str(OLD), str(T_RUN / 'orchestration')]

import common193 as common
import profile193 as profile
import report193 as evidence
from handoff import BUILD, g4_scratch
from runtime194 import LOADER, check_trace, collect, copy_runtime, trace

REPORT = A / 'report-worktree'
E = REPORT / 'tools/bolt/results/task194'
DOC = REPORT / 'docs/bolt/194_g5d_fix.md'
RUN = A / 'run'
OLD_E = OLD / 'report-worktree/tools/bolt/results/task193'
EXPECTED_HEAD = 'df59b817e0fccc98cecfd6f630070d02240b61a2'
STAGES = ('G5-D', 'G6-D', 'G7-D', 'G8-D')
OOM_RETRY_STAGES = frozenset(('G5-D', 'G7-D', 'G8-D'))
GIB = 2**30
RELINK = Path('/home/abuild/133n-bolt/clang-with-relocs')
OVERLAY = Path('/home/abuild/133n-bolt/link.original')
PROGRAMS = (RELINK, Path('/') / BUILD / 'bin/llvm-bolt', Path('/') / BUILD / 'bin/merge-fdata')
PY, read, save, identity, now = common.PY, common.read, common.save, common.identity, common.now


def allocation(stage, available, page):
    cap = max(0, min(available - 4 * GIB, 20 * GIB)) // page * page
    minimum = (16 if stage == 'G6-D' else 8) * GIB
    return {'memory_max': cap, 'minimum': minimum, 'jobs': 2, 'thinlto_jobs': 2, 'link_jobs': 1}


def sample(stage):
    data = common.sample(stage)
    data.update(allocation(stage, data['available_memory'], os.sysconf('SC_PAGESIZE')))
    return data


def render():
    body = DOC.read_text().split('<!-- dynamic -->', 1)[0]
    initial = body.split('<!-- summary -->', 1)[0]
    details = body.split('<!-- /summary -->', 1)[1]
    pushed = E / 'D-push.json'
    if pushed.exists():
        head = read(pushed)['head']
        summary = f'**D 成对 profile 已完成并快进推送。** 候选 head `{head}`。'
    else:
        states = [read(E / f'{stage}-state.json') for stage in STAGES if (E / f'{stage}-state.json').exists()]
        if states:
            last = states[-1]
            summary = f'**{last["stage"]} {last["status"]}。** 当前候选仍为仅 T 行的回退 `{EXPECTED_HEAD}`。'
        else:
            summary = f'**本地运行时依赖检查已验证。** 当前候选为仅 T 行的回退 `{EXPECTED_HEAD}`。'
    summary += (' Base-Dev QB 分支 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2`，'
                '快照 `tizen-base-dev_20261127.025007`。')
    if not pushed.exists():
        summary += ' 当前 head 的 Base-Dev 使用批次 1 配置。'
    table = ['<!-- dynamic -->', '## 阶段状态', '',
             '| 阶段 | 状态 | PST 时间 | MemAvailable（B） | MemoryMax（B） | 可用磁盘（B） | 耗时（秒） |',
             '|---|---|---|---:|---:|---:|---:|']
    for stage in STAGES:
        path = E / f'{stage}-state.json'
        if not path.is_file():
            continue
        row = read(path)
        s = row.get('sample', {})
        table.append(f"| {stage} | {row['status']} | {row['time']} | {s.get('available_memory', '—')} | "
                     f"{s.get('memory_max', '—')} | {s.get('disk', '—')} | {row.get('seconds', '—')} |")
    for stage in STAGES:
        path = E / f'{stage}-state.json'
        if path.is_file() and (err := read(path).get('first_error')):
            table.extend(['', f'{stage} 首错。', '', '~~~text', err, '~~~'])
    for filename, caption in (('G5-D-handoff.json', 'G5 产物与运行时库'), ('G6-D-fdata.json', 'G6 合并收据'),
                              ('G7-D-stale.json', 'G7 过期门禁'), ('D-push.json', 'D profile 与远端核对')):
        if (E / filename).is_file():
            table.extend(['', f'[{caption}](../../tools/bolt/results/task194/{filename})'])
    if (E / 'G7-D-stale.json').exists():
        c = read(E / 'G7-D-stale.json')['counts']
        table.extend(['', f"BOLT stale 门禁 `-stale-threshold=5`，R={c['R']:.6%}，S/N={c['S_over_N']:.6%}。"])
    DOC.write_text(initial + '<!-- summary -->\n' + summary + '\n<!-- /summary -->' + details +
                   '\n'.join(table) + '\n')


evidence.A, evidence.E, evidence.REPORT, evidence.DOC = A, E, REPORT, DOC
evidence.PRIVATE = 'refs/task194/bolt-v4'
evidence.render = render


def update(stage, status, **kwargs):
    row = {'stage': stage, 'status': status, 'time': now(), **kwargs}
    try:
        evidence.publish(f'Record {stage} {status.lower()} for the Base-Dev resume', row)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f'Evidence push deferred for {stage} {status}: {exc}', flush=True)


def original_artifacts():
    meta = read(OLD / 'run/G5/tool-artifacts.json')
    meta.append(read(OLD / 'run/G5/relink-artifacts.json'))
    for row in meta:
        path = Path(row['path'])
        if not path.is_relative_to(OLD / 'run') or identity(path) != row:
            raise RuntimeError(f'193 handoff receipt mismatch: {path}')
    return meta


def section_text(path):
    import hashlib
    output = subprocess.check_output(['/usr/bin/readelf', '-SW', path], text=True)
    offset, length = re.search(r'\]\s+\.text\s+\S+\s+\S+\s+(\S+)\s+(\S+)', output).groups()
    length = int(length, 16)
    h = hashlib.sha256()
    with path.open('rb') as f:
        f.seek(int(offset, 16))
        remaining = length
        while remaining:
            block = f.read(min(remaining, 1_048_576))
            assert block
            h.update(block)
            remaining -= len(block)
    return {'bytes': length, 'sha256': h.hexdigest()}


def check_g4(root, scratch):
    record = read(OLD_E / 'G4-D-packages.json')
    assert read(OLD_E / 'G4-D-state.json')['status'] == 'PASS'
    assert record['gates']['PGO_NINJA_CHECK']['violation_count'] == 0
    assert record['gates']['PGO_RUNTIME_CHECK']['status'] == 'PASS'
    package = next(r for r in record['rpms'] if Path(r['path']).name == 'clang-22.1.8-1.x86_64.rpm')
    assert identity(Path(package['path'])) == package, '193 G4 RPM receipt mismatch'
    assert identity(Path(record['log']['path'])) == record['log'], '193 G4 success log receipt mismatch'
    clang = root / BUILD / 'bin/clang-22'
    extracted = scratch / 'rpm-clang-22'
    with extracted.open('wb') as out:
        with subprocess.Popen(['/usr/bin/rpm2cpio', package['path']], stdout=subprocess.PIPE) as proc:
            result = subprocess.run(['/usr/bin/cpio', '-i', '--quiet', '--to-stdout', './usr/bin/clang-22'],
                                    stdin=proc.stdout, stdout=out)
            if result.returncode or proc.wait():
                raise RuntimeError('Could not extract clang-22 from the verified 193 G4 RPM')
    assert clang.is_file() and (root / BUILD / 'build.ninja').is_file()
    section = section_text(clang)
    assert section == section_text(extracted), 'G4 retained clang and the verified RPM have different .text'
    handoff = original_artifacts()
    inputs = (root / RELINK.relative_to('/'), *(root / (Path('/') / BUILD / 'bin' / name).relative_to('/')
               for name in ('llvm-bolt', 'merge-fdata')))
    for p in inputs:
        check = next(x for x in handoff if Path(x['path']).name == p.name)
        assert p.resolve(strict=True).is_relative_to(root)
        actual = identity(p)
        assert actual['bytes'] == check['bytes'] and actual['sha256'] == check['sha256']
    save(E / 'G4-D-reuse.json', {'root': str(root), 'clang_rpm': package, 'package_clang': identity(extracted),
          'build_clang': identity(clang), 'matching_text': section, 'ninja': identity(root / BUILD / 'build.ninja'),
          'relink_and_tools': handoff, 'gates': record['gates']})


def expect_rejected(action, expected):
    try:
        action()
    except RuntimeError as error:
        if expected not in str(error):
            raise
        return str(error)
    raise RuntimeError(f'Negative fixture unexpectedly passed: {expected}')


def diagnose():
    scratch = A / 'verify'
    scratch.mkdir(exist_ok=True)
    root = g4_scratch(OLD / 'run')
    check_g4(root, scratch)
    t_receipt_path = T_RUN / 'G5/runtime-artifacts.json'
    t_receipt = read(t_receipt_path)
    for row in t_receipt:
        assert identity(Path(row['path'])) == row
    historical = {Path(row['path']).name: row for row in t_receipt}
    allowed = set(historical)
    t_lib = T_RUN / 'G-config/bolt-runtime-libs'
    t = trace(root, OVERLAY, T_RUN / 'G-profiles/clang-with-relocs', t_lib)
    positive_root = scratch / 't-receipt-root'
    positive_lib = positive_root / 'usr/lib64'
    positive_lib.mkdir(parents=True, exist_ok=True)
    for name in historical:
        link = positive_lib / name
        if not link.exists():
            os.link(t_lib / name, link)
    assert t['returncode'] == 0 and set(check_trace(t['stdout'], positive_root, allowed)) == allowed

    host = subprocess.run([root / 'usr/lib64' / LOADER, '--library-path', root / 'usr/lib64', '--list',
                           OLD / 'run/G-profiles/clang-with-relocs'], capture_output=True, text=True,
                          env={'LC_ALL': 'C'}, check=True, timeout=30)
    assert f'/lib64/{LOADER} => {root}/usr/lib64/{LOADER}' in host.stdout
    libs, traces = collect(root, PROGRAMS, allowed)
    assert set(libs) == allowed
    comparison = {name: {'T': historical[name], 'D': identity(p)} for name, p in sorted(libs.items())}
    for row in comparison.values():
        row['same_sha256'] = row['T']['sha256'] == row['D']['sha256']

    asm, obj, elf = (scratch / name for name in ('negative.s', 'negative.o', 'negative-elf'))
    asm.write_text('.globl _start\n.text\n_start:\n  mov $60,%eax\n  xor %edi,%edi\n  syscall\n')
    subprocess.run(['/usr/bin/as', '-o', obj, asm], check=True)
    subprocess.run(['/usr/bin/ld', '--dynamic-linker', f'/lib64/{LOADER}', '--no-as-needed',
                    '-o', elf, obj, root / 'usr/lib64/libtinfo.so.6'], check=True)
    dynamic = subprocess.check_output(['/usr/bin/readelf', '-dW', elf], text=True)
    assert 'Shared library: [libtinfo.so.6]' in dynamic
    negative = trace(root, OVERLAY, elf)
    assert negative['returncode'] == 0 and 'libtinfo.so.6 => ' in negative['stdout']
    negative['rejection'] = expect_rejected(lambda: check_trace(negative['stdout'], root, allowed), 'libtinfo.so.6')

    escape_root = scratch / 'escape-root'
    escape_lib = escape_root / 'usr/lib64'
    escape_lib.mkdir(parents=True, exist_ok=True)
    symlink = escape_lib / 'libz.so.1'
    if not symlink.is_symlink():
        symlink.symlink_to(t_lib / 'libz.so.1')
    rejected_escape = expect_rejected(lambda: check_trace(
        'libz.so.1 => /usr/lib64/libz.so.1 (0x1)\n', escape_root, allowed), 'escapes the build root')
    rejected_external = expect_rejected(lambda: check_trace(
        f'libz.so.1 => {t_lib}/libz.so.1 (0x1)\n', root, allowed), 'Unexpected runtime dependency')
    save(E / 'runtime-comparison.json', {'old_D_trace': {'argv': list(map(str, host.args)), 'stdout': host.stdout},
        't_receipt': identity(t_receipt_path), 'T_positive_trace': t, 'D_namespace_traces': traces,
        'libraries': comparison, 'negative_NEEDED': dynamic, 'negative': negative,
        'escape_rejection': rejected_escape, 'external_rejection': rejected_external})
    for file in ('runtime194.py', 'resume194.py'):
        shutil.copyfile(A / file, E / file)


def g5():
    root = g4_scratch(OLD / 'run')
    assert identity(root / BUILD / 'bin/clang-22') == read(E / 'G4-D-reuse.json')['build_clang']
    captured = read(E / 'runtime-comparison.json')
    libraries, traces = collect(root, PROGRAMS, set(captured['libraries']))
    for name, path in libraries.items():
        assert identity(path) == captured['libraries'][name]['D']
    config, output = RUN / 'G-config', RUN / 'G-profiles'
    tools = config / 'bolt-artifacts'
    tools.mkdir(parents=True)
    output.mkdir()
    artifacts = {}
    for row in original_artifacts():
        path = Path(row['path'])
        dest = (output if path.name == 'clang-with-relocs' else tools) / path.name
        os.link(path, dest)
        artifacts[path.name] = identity(dest)
        assert artifacts[path.name]['sha256'] == row['sha256']
    private_libraries = config / 'bolt-runtime-libs'
    runtime = copy_runtime(libraries, private_libraries, identity)
    private_traces = []
    for program in PROGRAMS:
        row = trace(root, program, library_fixture=private_libraries)
        if row['returncode']:
            raise RuntimeError(f"Copied runtime failed for {program}: {row['stderr']}")
        check_trace(row['stdout'], root, set(libraries))
        private_traces.append(row)
    save(E / 'G5-D-handoff.json', {'binary': artifacts.pop('clang-with-relocs'),
         'tools': list(artifacts.values()), 'runtime': runtime, 'traces': traces,
         'private_runtime_traces': private_traces, 'reused_193_relink': True})


def integrate():
    intent_path = E / 'D-push-intent.json'
    head = common.remote_head()
    if head != EXPECTED_HEAD:
        if not intent_path.is_file() or read(intent_path)['head'] != head:
            raise RuntimeError(f'Candidate head changed from {EXPECTED_HEAD} to {head}')
        save(E / 'D-push.json', {**read(intent_path), 'time': now(), 'verified_after_retry': True})
        return
    original_push = profile.ff_push
    original_verify = profile.verify

    def push(source, previous, revision, log):
        if previous != EXPECTED_HEAD:
            raise RuntimeError(f'Expected {EXPECTED_HEAD} as the immediate parent, got {previous}')
        pair = read(profile.RUN / 'paired/llvm-profiles.manifest')
        save(intent_path, {'head': revision, 'parent': previous, 'branch': common.BRANCH,
                          'manifest_status': pair['status'], 'D_profiles': pair['profiles'],
                          'matching': read(E / 'G7-D-stale.json')['counts']})
        original_push(source, previous, revision, log)

    def verify(source, document, scratch, receipts):
        original_verify(source, document, scratch, receipts)
        import manifest

        original = json.loads(common.git(source, 'show', EXPECTED_HEAD + ':packaging/llvm-profiles.manifest'))
        assert [item for item in document['profiles'] if item['project'] == 'T'] == original['profiles']
        decisions = {}
        for project in ('T', 'D'):
            for bolt in (False, True):
                selection = manifest.validate(document, source / 'packaging', project, True, bolt,
                                              allow_unqualified=True)
                decisions[f'{project}:PGO+BOLT={bolt}'] = selection
        save(receipts / 'project-selection.json', {'T_rows_unchanged': True, 'selected': decisions})

    profile.ff_push, profile.verify = push, verify
    profile.stage_action('G8-D', 1)


def worker(stage, jobs, attempt):
    if stage == 'G5-D':
        g5()
        return
    profile.A, profile.RUN, profile.E = A, RUN, E
    profile.G, profile.CONFIG = RUN / 'G-profiles', RUN / 'G-config'
    if stage == 'G8-D':
        profile.RUN = RUN / f'G8-D-attempt-{attempt}'
        profile.RUN.mkdir()
        integrate()
    else:
        profile.stage_action(stage, jobs)


def admission(stage, attempt, after_oom):
    waiting = False
    with (RUN / f'{stage}-samples.jsonl').open('a') as log:
        while True:
            s = sample(stage)
            print(json.dumps(s), file=log, flush=True)
            grown = after_oom is None or s['available_memory'] > after_oom
            if grown and s['memory_max'] >= s['minimum'] and s['disk'] >= s['disk_required']:
                return s
            if not waiting:
                update(stage, 'WAITING', sample=s, attempt=attempt, after_oom_available=after_oom)
                waiting = True
            time.sleep(600)


def first_error(stage, worker_log):
    output = RUN / 'G-profiles'
    relevant = {'G6-D': [output / 'bolt-instrument.log',
                        *sorted(output.glob('bolt-training-*/compile.log')), output / 'bolt-merge.log'],
                'G7-D': [output / 'bolt-match.log']}
    pattern = re.compile(r'(?i)BOLT[-_ ]ERROR|fatal error|(?:^|\s)error:|^(?:AssertionError|RuntimeError|ValueError):')
    for path in [*relevant.get(stage, []), worker_log]:
        if path.is_file():
            with path.open(errors='replace') as stream:
                for line in stream:
                    if pattern.search(line):
                        return line.strip()
    return '\n'.join(worker_log.read_text(errors='replace').splitlines()[-12:])


def oom_result(path):
    with path.open(errors='replace') as stream:
        return next((line.strip() for line in stream if line.strip() == 'Finished with result: oom-kill'), None)


def run_stage(stage, attempt=1, after_oom=None):
    allocation = admission(stage, attempt, after_oom)
    suffix = '-retry' if attempt == 2 else ''
    unit = f'llvm-opt-task194-{stage.lower()}{suffix}.service'
    command = ['/usr/bin/systemd-run', '--user', '--wait', '--collect', '--pipe', f'--unit={unit}',
               f'--property=WorkingDirectory={A}', f'--property=MemoryMax={allocation["memory_max"]}',
               '--property=MemorySwapMax=0', '--property=CPUQuota=800%', '--property=Nice=10',
               '--property=CPUWeight=50', '--property=IOSchedulingClass=idle', '--property=KillMode=control-group',
               '--property=OOMPolicy=kill',
               PY, '-uB', str(Path(__file__).resolve()), 'worker', stage, str(allocation['jobs']), str(attempt)]
    update(stage, 'RUNNING', sample=allocation, unit=unit, attempt=attempt)
    start = time.monotonic()
    log = RUN / f'{stage}{suffix}.service.log'
    hit = None
    with log.open('xb') as out:
        proc = subprocess.Popen(command, cwd=A, stdout=out, stderr=subprocess.STDOUT,
                                env={**os.environ, 'LC_ALL': 'C'})
        while True:
            try:
                rc = proc.wait(timeout=30)
                break
            except subprocess.TimeoutExpired:
                s = sample(stage)
                if s['disk'] < common.DISK_WATCHDOG and not hit:
                    hit = s
                    subprocess.run(['/usr/bin/systemctl', '--user', 'stop', unit], check=True)
    row = {'sample': allocation, 'unit': unit, 'log': identity(log), 'returncode': rc,
           'seconds': round(time.monotonic() - start, 3), 'watchdog': hit, 'attempt': attempt}
    if hit:
        status = 'INTERRUPTED'
        row['first_error'] = f"Disk watchdog: {hit['disk']} B < {common.DISK_WATCHDOG} B"
    elif rc and (oom := oom_result(log)):
        row['first_error'] = oom
        row['oom_sample'] = sample(stage)
        status = 'OOM' if stage in OOM_RETRY_STAGES and attempt == 1 else 'STOP'
    elif rc:
        status = 'STOP'
        row['first_error'] = first_error(stage, log)
    else:
        status = 'PASS'
    update(stage, status, **row)
    return status, row


def preserve_oom_outputs(stage):
    # Keep original evidence and free the usual output names for the sole retry.
    archive = RUN / 'oom-attempts' / stage
    archive.mkdir(parents=True)
    outputs = {
        'G5-D': (RUN / 'G-config', RUN / 'G-profiles'),
        'G7-D': (RUN / 'G-profiles/clang-bolt-qualified', RUN / 'G-profiles/bolt-match.log',
                 E / 'G7-D-stale.json'),
        'G8-D': (),  # Each attempt has its own worktree and output directory.
    }
    for path in outputs[stage]:
        if path.exists():
            path.rename(archive / path.name)


def main():
    RUN.mkdir(exist_ok=True)
    for stage in STAGES:
        if (state := E / f'{stage}-state.json').is_file() and read(state)['status'] == 'PASS':
            continue
        try:
            status, row = run_stage(stage)
            if status == 'OOM':
                save(E / f'{stage}-first-oom.json', row)
                preserve_oom_outputs(stage)
                threshold = max(row['sample']['available_memory'], row['oom_sample']['available_memory'])
                status, _ = run_stage(stage, attempt=2, after_oom=threshold)
            if status != 'PASS':
                return
        except Exception as error:
            update(stage, 'STOP', first_error=str(error))
            raise


if __name__ == '__main__':
    if sys.argv[1] == 'diagnose':
        diagnose()
    elif sys.argv[1] == 'worker':
        worker(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    else:
        main()
