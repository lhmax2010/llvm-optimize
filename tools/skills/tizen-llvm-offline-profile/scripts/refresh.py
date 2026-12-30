#!/usr/bin/env python3
"""Refresh independent Tizen LLVM PGO/BOLT profile pairs."""

import argparse
import configparser
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

import check_helper_argv
import build_jobs
from build_cleanup import remove_tree
import manifest
from libstdcxx_headers import header_identity
import pgo_pair
import profile_flags
import qualification_export
from refresh_native import gbs_argv, inspect_runtime, native_probe, scoped


GIB = 2**30
DISK_BUILD, DISK_STOP = 336_578_967_135, 42_949_672_960
HEAVY = {'instrumented-build', 'pgo-build'}
SHORT = {'bolt-tools-relink', 'bolt-match', 'write-manifest'}
CHECKPOINT_EVIDENCE = {
    'instrumented-build': 'g1-static-counters.json',
    'ir-train': 'g2-static-counters.json',
    'pgo-build': 'g4-handoff.json',
}
G1_FLAGS_RECEIPT = 'g1-g4-compile-flags.json'
BOLT_TRAIN = 'bolt-instrument-train-merge'
STAGES = pgo_pair.STAGES
GIT, SYSTEMD, CTL = '/usr/bin/git', '/usr/bin/systemd-run', '/usr/bin/systemctl'
REGEN_KEYS = ('llvm_version', 'source_tree', 'recipe_sha256', 'build_conf_sha256',
              'snapshot', 'compiler_flags', 'training_sha256', 'toolchain_identity')
PACKAGE_NS = '{http://linux.duke.edu/metadata/common}'
TOOLCHAIN_PACKAGES = {'clang', 'llvm', 'gcc', 'gcc-c++', 'binutils', 'lld', 'libstdc++-devel'}


def admission(stage, available, disk, page=4096, *, memory_ceiling_gib=20):
    if stage in HEAVY:
        reserve, maximum, floor, required = 8, memory_ceiling_gib, 10, DISK_BUILD
    elif stage == BOLT_TRAIN:
        reserve, maximum, floor, required = 2, memory_ceiling_gib, 16, DISK_STOP
    elif stage in SHORT:
        reserve, maximum, floor, required = 4, memory_ceiling_gib, 8, DISK_STOP
    else:
        reserve, maximum, floor, required = 4, 6, 1, DISK_STOP
    cap = max(0, min(available - reserve * GIB, maximum * GIB)) // page * page
    jobs = (4 if cap >= 14 * GIB else 2) if stage in HEAVY else 2 if stage in SHORT else 1
    return {'admitted': cap >= floor * GIB and disk >= required, 'memory_max': cap,
            'memory_floor': floor * GIB, 'memory_available': available, 'disk_available': disk,
            'disk_required': required, 'jobs': jobs, 'thinlto_jobs': jobs, 'link_jobs': 1}


WAIT_SECONDS = 600


def report_wait(stage, settings, retry_memory):
    reasons = []
    if settings['memory_max'] < settings['memory_floor']:
        reasons.append(f"MemoryMax {settings['memory_max']} below {settings['memory_floor']} bytes")
    if settings['disk_available'] < settings['disk_required']:
        reasons.append(f"free disk {settings['disk_available']} below {settings['disk_required']} bytes")
    if retry_memory and settings['memory_available'] <= retry_memory:
        reasons.append(f'MemAvailable must exceed {retry_memory} bytes after the OOM')
    next_check = datetime.now(timezone.utc) + timedelta(seconds=WAIT_SECONDS)
    print(f'WAIT {stage}: {"; ".join(reasons)}. Next check: {next_check.isoformat(timespec="seconds")}',
          file=sys.stderr, flush=True)


def changes(before, after, failed):
    missing = sorted({key for key in REGEN_KEYS if key not in before or key not in after})
    reasons = [f'changed:{key}' for key in REGEN_KEYS if before.get(key) != after.get(key)]
    return [*map(lambda key: f'unrecorded:{key}', missing), *reasons, *[f'failed:{name}' for name in failed]]


def training_identity(rows, extra):
    """Hash the portable effective training plans for both compiler modes."""
    plans = []
    for row in rows:
        command = [*row['compiler_args'], '-c', row['file'], '-o', '{object}']
        plans.append({
            'name': row['name'], 'target': row['target'], 'sha256': row['sha256'],
            'bytes': row['bytes'],
            'ir': [*command, *extra.get('ir', [])],
            'bolt': [*command, *extra.get('bolt', [])],
        })
    return hashlib.sha256(json.dumps(plans, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def snapshot_toolchain(directory, project, snapshot):
    identity = {'snapshot': snapshot, 'source': 'pinned-snapshot'}
    receipt = directory / 'snapshot.json'
    primary = directory / 'primary.xml.gz'
    if not receipt.is_file():
        return identity
    doc = pgo_pair.read(receipt)
    if (doc['project'], doc['snapshot']) != (project, snapshot):
        raise ValueError('Toolchain metadata belongs to a different project or snapshot')
    record = doc.get('primary', {})
    algorithm = next((key for key in ('sha512', 'sha256', 'sha1') if key in record), None)
    if not algorithm:
        return identity
    identity['primary_lock'] = {algorithm: record[algorithm]}
    if not primary.is_file():
        return identity
    with primary.open('rb') as stream:
        if hashlib.file_digest(stream, algorithm).hexdigest() != record[algorithm]:
            raise ValueError('Toolchain primary metadata does not match the pinned snapshot')
    packages = []
    with gzip.open(primary, 'rb') as stream:
        for package in ET.parse(stream).getroot().findall(PACKAGE_NS + 'package'):
            name = package.findtext(PACKAGE_NS + 'name')
            arch = package.findtext(PACKAGE_NS + 'arch')
            if name in TOOLCHAIN_PACKAGES and arch == 'x86_64':
                version = package.find(PACKAGE_NS + 'version')
                packages.append((name, version.attrib['epoch'], version.attrib['ver'], version.attrib['rel']))
    names = {row[0] for row in packages}
    cxx = [r for r in packages if r[0] == 'libstdc++-devel']
    if cxx:
        if len(cxx) != 1:
            raise ValueError('Ambiguous libstdc++-devel.x86_64 in pinned metadata')
        name, _, version, release = cxx[0]
        identity['libstdc++-devel'] = {
            'nvr': f'{name}-{version}-{release}',
            **header_identity(directory/'sysroots/x86_64'),
        }
    if 'binutils' in names and names.intersection({'clang', 'gcc'}):
        identity.pop('primary_lock', None)
        identity.update(source='snapshot-rpm-evr',
                        packages=[list(row) for row in sorted(set(packages))])
    return identity


def git(repo, *args):
    argv = [GIT, '-C', str(repo), *map(str, args)]
    for attempt in range(12):
        result = subprocess.run(argv, text=True, capture_output=True)
        if result.returncode == 0:
            return result.stdout.strip()
        if 'index.lock' not in result.stderr or attempt == 11:
            raise RuntimeError(result.stderr.strip() or f'Git {args[0]} returned {result.returncode}')
        time.sleep(5)


def git_identity(repo, expected):
    for key, value in zip(('user.name', 'user.email'), expected, strict=True):
        if git(repo, 'config', '--local', '--get', key) != value or git(repo, 'config', '--get', key) != value:
            raise RuntimeError(f'Incorrect repository Git identity: {key}')
    for variable in ('GIT_AUTHOR_IDENT', 'GIT_COMMITTER_IDENT'):
        if not git(repo, 'var', variable).startswith(f'{expected[0]} <{expected[1]}> '):
            raise RuntimeError(f'Effective {variable} differs from the repository identity')


def require_ascii(packaging):
    result = check_helper_argv.scan_packaging_ascii(packaging)
    if result['hits']:
        raise RuntimeError(f"Non-ASCII packaging text: {result['hits']}")
    return result


def verify_sysroots(rows):
    for row in rows:
        roots = [Path(arg.split('=', 1)[1]) for arg in row['compiler_args'] if arg.startswith('--sysroot=')]
        if len(roots) != 1 or not any(
            any(root.glob(pattern)) for root in roots
            for pattern in ('usr/include/c++/*/algorithm', 'usr/include/c++/algorithm',
                            'usr/*/include/c++/*/algorithm', 'usr/lib/gcc/*/*/include/c++/algorithm',
                            'usr/lib64/gcc/*/*/include/c++/algorithm')
        ):
            raise RuntimeError(f"Training sysroot lacks libstdc++ headers for {row['target']}: {roots}")


def product_gate_receipt(log, *, payload=False):
    markers = ('PGO_NINJA_CHECK', 'PGO_NINJA_TIMING', 'PGO_RUNTIME_CHECK')
    records = {name: [] for name in markers}
    for line in log.read_text(errors='replace').splitlines():
        line = re.sub(r'^\[\s*\d+s\]\s*', '', line).strip()
        marker, _, body = line.partition(' ')
        if marker in records:
            records[marker].append(json.loads(body))
    checks = records['PGO_NINJA_CHECK']
    timing = records['PGO_NINJA_TIMING']
    # Older recorded gates lack an explicit budget and used 120 seconds.
    budget = timing[0].get('budget_seconds', 120) if len(timing) == 1 else None
    if (len(checks) != 1 or len(timing) != 1 or checks[0].get('violation_count') != 0
            or not checks[0].get('profile_use') or not checks[0].get('runtime_compile')
            or budget not in (120, 300) or not 0 <= timing[0].get('seconds', budget+1) <= budget):
        raise RuntimeError(f'Product Clang driver gate evidence is incomplete or failed: {log}')
    if payload:
        runtime = records['PGO_RUNTIME_CHECK']
        if (len(runtime) != 1 or runtime[0].get('status') != 'PASS'
                or not sum(runtime[0].get(k, 0) for k in ('archives', 'objects', 'executables', 'shared_libraries'))):
            raise RuntimeError(f'Product runtime audit evidence is incomplete or failed: {log}')
    return records


class RefreshPipeline(pgo_pair.Pipeline):
    """Use the existing gate and checkpoint implementation inside one capped worker."""

    def __init__(self, config, output, training, contract, workspace):
        super().__init__({**config, 'refresh_contract': contract}, output, training)
        self.contract, self.workspace = contract, workspace
        self.current_stage = None
        self.approved = None
        self.stop_disk = DISK_STOP

    def admit(self, selected=(), available=None):
        actual = self.cgroup_memory_max()
        if self.approved is None or not self.approved['memory_floor'] <= actual <= self.approved['memory_max']:
            raise RuntimeError('Worker cgroup MemoryMax differs from the approved allocation')
        self.set_parallelism({key: self.approved[key] for key in ('jobs', 'thinlto_jobs', 'link_jobs')})
        self.end = time.monotonic() + self.resources['max_seconds']
        return True

    def watchdog(self):
        if time.monotonic() >= self.end:
            raise RuntimeError('Stage time limit reached')
        measured = self.measure()
        if min(measured['disk'].values()) < DISK_STOP:
            self.status['watchdog'] = measured
            raise RuntimeError('Stage crossed the disk stop line')

    def native_settings(self, name):
        native = self.contract.get('native', {})
        settings = native.get(name)
        if settings and name == 'instrumented-build':
            return {**settings, 'preview_defines': native['pgo-build']['defines']}
        return settings

    def custom(self, name):
        settings = self.native_settings(name)
        if not settings:
            return super().custom(name)
        configured = self.command_config.get(name, [])
        actions = super().custom(name) if configured else []
        if any(action['argv'][0] == settings['gbs'] for action in actions):
            return actions
        values = {'revision': '<checkout-HEAD>', 'checkout': settings['checkout'], 'root': settings['root']}
        return [*actions, self.action(gbs_argv(settings, values, 'build', int(self.paths['jobs'])),
                                     cwd=settings['checkout'])]

    def plan(self):
        plan = super().plan()
        # The selected recipe emits the product checks inside the GBS build root.
        plan['pgo-build'] = self.custom('pgo-build')
        return plan

    def stage(self, name, attempt):
        self.current_stage = name
        if name == 'ir-train':
            verify_sysroots(self.rows)
            first = self.train('ir')[0]
            scratch = attempt / 'smoke'
            scratch.mkdir()
            argv = first['argv'][:]
            argv[argv.index('-o') + 1] = str(scratch / 'smoke.o')
            receipt = {**first, 'argv': argv, 'cwd': str(scratch),
                       'extra_env': {'LLVM_PROFILE_FILE': str(scratch / '%m-%p.profraw')}}
            self.run_ir_training(attempt, 'single-input-smoke', receipt, 0, self.rows[0]['name'])
            raw = list(scratch.glob('*.profraw'))
            if len(raw) != 1 or not raw[0].stat().st_size:
                raise RuntimeError('Single training input did not emit a nonempty profraw')
        if name == 'pgo-build':
            if Path(self.paths['pgo_root']).exists():
                raise RuntimeError('PGO build root already exists')
            for index, action in enumerate(self.custom(name)):
                build_log = self.run(attempt, f'build-{index}', action)
            build_log = self.native_log(name, build_log)
            report = attempt / 'product-pgo-gates.json'
            pgo_pair.save(report, product_gate_receipt(build_log, payload=True))
            compiler = scoped(self.workspace, str(Path(self.paths['pgo_build']) / 'bin' /
                                                 ('clang-' + self.cfg['llvm_version'].split('.')[0])))
            handoff = attempt / CHECKPOINT_EVIDENCE[name]
            pgo_pair.save(handoff, {
                'compiler': {'path': str(compiler), **manifest.file_identity(compiler)},
                'log': {'path': str(build_log), **manifest.file_identity(build_log)},
            })
            outputs = [report, handoff, compiler, build_log]
        else:
            outputs = super().stage(name, attempt)
        if name in HEAVY and not (attempt / 'preflight-rpm.log').is_file():
            raise RuntimeError('No native tar-mode build-root sentinel verified')
        if name in HEAVY:
            log = self.native_log(name, attempt / f'build-{len(self.custom(name))-1}.txt')
            counts = tuple(self.approved[k] for k in ('jobs','thinlto_jobs','link_jobs'))
            build_jobs.require_rpm_log(log, counts)
        if name == 'instrumented-build':
            warnings = pgo_pair.static_counter_warnings(log)
            audit = attempt / CHECKPOINT_EVIDENCE[name]
            pgo_pair.save(audit, {'count': len(warnings), 'warnings': warnings,
                                  'log': {'path': str(log), **manifest.file_identity(log)}})
            outputs.append(audit)
            compiler = scoped(self.workspace, self.tools['instrumented_clang'])
            build = compiler.parent.parent
            preview = build / profile_flags.PREVIEW
            if not preview.is_file():
                raise RuntimeError('G4 preview compilation graph is missing. ' + profile_flags.RECOVERY)
            with gzip.open(preview, 'rt', encoding='utf-8') as stream:
                expected = json.load(stream)
            result = profile_flags.compare(profile_flags.ninja_rows(build), expected['rows'],
                                           pgo_pair.pgo_runtime_target)
            config = self.contract.get('build_conf')
            if config:
                missing = profile_flags.missing_project_options(
                    scoped(self.workspace, config).read_text(), expected['rpm_optflags'])
                result['missing_snapshot_options'] = missing
                if missing:
                    result['status'] = 'FAIL'
            flags_receipt = attempt / G1_FLAGS_RECEIPT
            pgo_pair.save(flags_receipt, {**result,
                                          'rpm_optflags': expected['rpm_optflags'],
                                          'g4_rpm_defines': expected.get('rpm_defines', []),
                                          'expected_cmake': expected['expanded_cmake_argv'],
                                          'g4_preview_sha256': manifest.file_identity(preview)['sha256']})
            if result['status'] != 'PASS':
                raise RuntimeError(f'G1 and G4 compile options differ. See {flags_receipt}. '
                                   + profile_flags.RECOVERY)
            outputs.append(flags_receipt)
        if name == 'ir-train':
            logs = [attempt / 'single-input-smoke.txt',
                    *(attempt / f'ir-{index:02d}.txt' for index in range(len(self.rows)))]
            audit = attempt / CHECKPOINT_EVIDENCE[name]
            pgo_pair.save(audit, {'count': 0, 'logs': [
                {'path': str(path), **manifest.file_identity(path)} for path in logs]})
            outputs.append(audit)
        if name == 'bolt-tools-relink':
            contract = self.contract['runtime']
            deps = inspect_runtime(self.workspace, contract['root'], contract['programs'],
                                   set(contract['allowed_sonames']), attempt)
            path = attempt / 'in-root-loader.json'
            pgo_pair.save(path, deps)
            outputs.append(path)
            gate = attempt / 'product-ninja-after-reconfigure.json'
            log = self.contract.get('g5_ninja_log')
            trace = scoped(self.workspace, log) if log else attempt / 'build-0.txt'
            pgo_pair.save(gate, product_gate_receipt(trace))
            outputs.append(gate)
        return outputs

    def checkpoint(self, name):
        if not super().checkpoint(name):
            return False
        if name in CHECKPOINT_EVIDENCE:
            checkpoint = pgo_pair.read(self.root / (name + '.done.json'))
            required = {CHECKPOINT_EVIDENCE[name]}
            if name == 'instrumented-build':
                required.add(G1_FLAGS_RECEIPT)
            if not required <= {Path(row['path']).name for row in checkpoint['artifacts']}:
                raise RuntimeError(f'Checkpoint for {name} predates required artifact evidence. Use a fresh run.')
        return True

    def native_log(self, stage, default):
        log = self.contract['native'][stage].get('build_log')
        return scoped(self.workspace, log) if log else default

    def run(self, attempt, label, action):
        settings = self.native_settings(self.current_stage)
        if settings and action['argv'][0] == settings['gbs']:
            if (attempt / 'preflight-rpm.log').exists():
                raise RuntimeError('A stage may invoke only one native GBS build')
            if '<checkout-HEAD>' in action['argv']:
                revision = git(scoped(self.workspace, settings['checkout']), 'rev-parse', 'HEAD')
                action = {**action, 'argv': [
                    revision if token == '<checkout-HEAD>' else token for token in action['argv']
                ]}
            native_probe(self.workspace, settings, action['argv'], self.approved['jobs'], attempt)
        return super().run(attempt, label, action)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


class Workflow:
    def __init__(self, path, project, *, resume_state=True):
        self.path = path.resolve()
        self.site = pgo_pair.read(self.path)
        self.memory_ceiling = self.site.get('memory_ceiling_gib', 20)
        if type(self.memory_ceiling) is not int or self.memory_ceiling < 20:
            raise ValueError('memory_ceiling_gib must be an integer of at least 20')
        self.workspace = Path(self.site['workspace']).resolve(strict=True)
        self.work = scoped(self.workspace, self.site['state_directory'])
        self.project, self.contract = project, self.site['projects'][project]
        self.output = scoped(self.workspace, self.contract['output'])
        self.state = self.work / f'{project}.json'
        self.config = pgo_pair.read(Path(self.contract['pipeline_config']))
        if self.config['project'] != project or self.config['snapshot'] != self.contract['qb_snapshot']:
            raise ValueError('Project or generation/QB snapshot mismatch')
        path = (Path(__file__).resolve().parents[1] / 'references/training-set.json'
                if self.config['training'] == 'bundled' else Path(self.config['training']))
        self.training = pgo_pair.read(path)
        self.pipeline = RefreshPipeline(self.config, self.output, self.training, self.contract, self.workspace)
        self.digest = hashlib.sha256(json.dumps(self.site, sort_keys=True).encode()).hexdigest()
        self.history = {'project': project, 'snapshot': self.config['snapshot'], 'config': self.digest, 'events': []}
        if resume_state and self.state.is_file():
            self.history = pgo_pair.read(self.state)
            if self.history['config'] != self.digest:
                raise RuntimeError('Refresh configuration changed since the first recorded transition')

    def input_identity(self):
        source = scoped(self.workspace, self.pipeline.paths['llvm'])
        spec = source / 'packaging/llvm.spec'
        build_conf = scoped(self.workspace, self.contract['build_conf'])
        build = spec.read_text().partition('\n%build\n')[2]
        for marker in ('\n%install\n', '\n%check\n', '\n%files'):
            build = build.split(marker, 1)[0]
        self.pipeline.verify_inputs()
        return {
            'llvm_version': manifest.spec_version(spec),
            'source_tree': git(source, 'rev-parse', 'HEAD^{tree}'),
            'recipe_sha256': manifest.file_identity(spec)['sha256'],
            'build_conf_sha256': manifest.file_identity(build_conf)['sha256'],
            'snapshot': self.config['snapshot'],
            'compiler_flags': [line.strip() for line in build.splitlines() if line.strip()],
            'training_sha256': training_identity(self.training, self.config.get('training_extra_args', {})),
            'toolchain_identity': snapshot_toolchain(build_conf.parent, self.project, self.config['snapshot']),
        }

    def preflight(self, dry):
        mem, disk = pgo_pair.free_memory(), shutil.disk_usage(self.workspace).free
        result = {'project': self.project, 'snapshot': self.config['snapshot'], 'dry_run': dry,
                  'admission': {step: admission(step, mem, disk, os.sysconf('SC_PAGESIZE'),
                                                memory_ceiling_gib=self.memory_ceiling) for step in STAGES}}
        if dry:
            result['pending_checks'] = ['build configuration SHA256', 'local Git identity', 'packaging ASCII',
                                        'training input SHA256 and libstdc++ headers']
            return result
        conf = Path(self.contract['build_conf'])
        if manifest.file_identity(conf)['sha256'] != self.contract['build_conf_sha256']:
            raise RuntimeError('Pinned build.conf SHA256 mismatch')
        gbs_path = Path(self.pipeline.paths['gbs_config'])
        gbs_text = gbs_path.read_text()
        if self.config['snapshot'] not in gbs_text:
            raise RuntimeError('GBS configuration does not mention the pinned snapshot')
        gbs_config = configparser.ConfigParser(interpolation=None)
        gbs_config.read_string(gbs_text)
        used = gbs_config[gbs_config['general']['profile']]['buildconf']
        if Path(used).resolve(strict=True) != conf.resolve(strict=True):
            raise RuntimeError('GBS buildconf does not point at the file with the verified digest')
        native = self.contract.get('native', {})
        if native:
            g1, g4 = (native[stage] for stage in ('instrumented-build', 'pgo-build'))
            for key in ('gbs_config', 'profile', 'gbs'):
                if g1[key] != g4[key]:
                    raise RuntimeError(f'G1 and G4 native {key} differ. ' + profile_flags.RECOVERY)
            mode_macros = {'_with_clang_pgo', '_without_clang_pgo', '_with_clang_bolt', '_without_clang_bolt'}
            common = [[macro for macro in entry['defines'] if macro.split()[0] not in mode_macros]
                      for entry in (g1, g4)]
            if common[0] != common[1] or Path(g1['gbs_config']).resolve() != gbs_path.resolve():
                raise RuntimeError('G1 and G4 use different RPM macro inputs. ' + profile_flags.RECOVERY)
        source = scoped(self.workspace, self.pipeline.paths['llvm'])
        git_identity(source, self.site['identity'])
        if (git(source, 'rev-parse', 'HEAD') != self.config['source_commit']
                or git(source, 'status', '--porcelain', '--untracked-files=no')):
            raise RuntimeError('Pinned source revision or tracked working tree differs')
        if manifest.spec_version(source / 'packaging/llvm.spec') != self.config['llvm_version']:
            raise RuntimeError('Pinned recipe Version differs from the generation version')
        result['packaging'] = require_ascii(source / 'packaging')
        self.pipeline.verify_inputs()
        verify_sysroots(self.pipeline.rows)
        return result

    def plan(self):
        result = self.pipeline.dry_run(STAGES, True)
        result.pop('historical_budget', None)
        result['preflight'] = self.preflight(True)
        for stage in result['stages']:
            name = stage['stage']
            limit = result['preflight']['admission'][name]
            self.pipeline.set_parallelism({k: limit[k] for k in ('jobs', 'thinlto_jobs', 'link_jobs')})
            stage['commands'] = self.pipeline.plan()[name]
        result['native_preflight'] = {}
        for name, settings in self.contract.get('native', {}).items():
            values = {'revision': '<prepared-commit>', 'checkout': settings['checkout'], 'root': settings['root'],
                      'export': '<attempt-directory>/native-export'}
            jobs = result['preflight']['admission'][name]['jobs']
            result['native_preflight'][name] = {op: gbs_argv(settings, values, op, jobs) for op in ('export', 'build')}
        result['runtime_contract'] = self.contract.get('runtime')
        result['deadline'] = self.site.get('deadline')
        return result

    def transition(self, stage, status, **data):
        self.history['events'].append({'at': timestamp(), 'stage': stage, 'status': status, **data})
        pgo_pair.save(self.state, self.history, replace=True)
        if 'evidence' in self.site:
            self.evidence()

    def evidence(self):
        config = self.site['evidence']
        repo = scoped(self.workspace, config['repository'])
        ref = config['branch']
        if git(repo, 'branch', '--show-current') != ref or git(repo, 'diff', '--cached', '--name-only'):
            raise RuntimeError('Evidence must use a dedicated checkout without staged changes')
        target = scoped(self.workspace, str(repo / config['directory'] / self.state.name))
        if not target.is_relative_to(repo):
            raise RuntimeError('Evidence path outside the dedicated checkout')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.state, target)
        git(repo, 'add', '--', target)
        git(repo, 'commit', '-m', f'Record {self.project} offline profile status')
        for attempt in range(6):
            git(repo, 'fetch', '--no-tags', config['remote'], f'refs/heads/{ref}')
            git(repo, 'rebase', 'FETCH_HEAD')
            try:
                git(repo, 'push', config['remote'], f'HEAD:refs/heads/{ref}')
                return
            except RuntimeError as error:
                text = str(error)
                if attempt == 5 or not any(word in text for word in ('cannot lock ref', 'non-fast-forward', 'fetch first')):
                    raise

    def run_unit(self, stage, settings, attempt):
        token = hashlib.sha256(str(self.state).encode()).hexdigest()[:10]
        name = f'llvm-profile-refresh-{token}-{self.project.lower()}-{STAGES.index(stage)+1}-{attempt}.service'
        log = self.work / f'{name}.{time.time_ns()}.log'
        allocated = log.with_suffix('.json')
        pgo_pair.save(allocated, settings)
        argv = [SYSTEMD, '--user', '--wait', '--pipe', '--collect', f'--unit={name}',
                f'--property=WorkingDirectory={self.workspace}', f'--property=MemoryMax={settings["memory_max"]}',
                '--property=MemorySwapMax=0', '--property=CPUQuota=800%', '--property=Nice=10',
                '--property=CPUWeight=50', '--property=IOSchedulingClass=idle', '--property=OOMPolicy=kill',
                '--property=KillMode=control-group', sys.executable, '-B', str(Path(__file__).resolve()),
                '--config', str(self.path), '_worker', '--project', self.project, stage, str(allocated)]
        with log.open('xb') as out:
            with subprocess.Popen(argv, stdout=out, stderr=subprocess.STDOUT, env={**os.environ, 'LC_ALL': 'C'}) as p:
                while True:
                    try:
                        code = p.wait(timeout=30)
                        break
                    except subprocess.TimeoutExpired:
                        if shutil.disk_usage(self.workspace).free < DISK_STOP:
                            subprocess.run([CTL, '--user', 'stop', name], check=True)
                            return 'INTERRUPTED', log
        if not code:
            return 'PASS', log
        oom = 'Finished with result: oom-kill' in log.read_text(errors='replace').splitlines()
        return ('OOM' if oom else 'STOP'), log

    def handle_deadline(self):
        when = self.site.get('deadline')
        if not when or datetime.now(timezone.utc) < datetime.fromisoformat(when):
            return False
        return True

    def clean_retry(self, stage):
        locations = self.contract.get('retry_outputs', {})
        if stage == 'bolt-tools-relink' and stage not in locations:
            raise RuntimeError('G5 retry requires explicit paths for partial stage outputs')
        defaults = {'bolt-match': ['clang-bolt-qualified', 'bolt-match.json'],
                    'write-manifest': ['provenance.json', 'llvm-profiles.manifest',
                                 f'{self.project}-clang.profdata.xz', f'{self.project}-clang.fdata.xz']}
        paths = locations.get(stage, [str(self.output / x) for x in defaults.get(stage, [])])
        keep = self.work / f'oom-{self.project}-{stage}-{time.time_ns()}'
        keep.mkdir()
        for i, item in enumerate(paths):
            product = scoped(self.workspace, item)
            if not product.is_relative_to(self.output) or product == self.output:
                raise RuntimeError(f'Retry path is not a private stage output: {product}')
            if product.exists():
                product.rename(keep / f'{i}-{product.name}')

    def generate(self, on_wait=None):
        self.preflight(False)
        self.work.mkdir(parents=True, exist_ok=True)
        self.output.parent.mkdir(parents=True, exist_ok=True)
        lock = scoped(self.workspace, self.pipeline.resources['lock_path'])
        lock.parent.mkdir(parents=True, exist_ok=True)
        with pgo_pair.owned_lock(self.work / f'{self.project}.refresh.lock'):
            for stage in STAGES:
                if self.pipeline.checkpoint(stage):
                    continue
                prior = [row for row in self.history['events'] if row['stage'] == stage]
                if prior and prior[-1]['status'] in ('STOP', 'INTERRUPTED', 'RUNNING', 'PASS'):
                    raise RuntimeError(f'Inspect the incomplete {stage} receipt before resuming')
                attempt = 2 if any(row['status'] == 'OOM' for row in prior) else 1
                retry_memory = next((row['retry_after'] for row in reversed(prior) if row['status'] == 'OOM'), 0)
                if attempt == 2 and prior[-1]['status'] == 'OOM':
                    self.clean_retry(stage)
                waiting = False
                while True:
                    if self.handle_deadline():
                        self.transition(stage, 'DEADLINE')
                        return self.history
                    memory = pgo_pair.free_memory()
                    settings = admission(stage, memory, shutil.disk_usage(self.workspace).free,
                                         os.sysconf('SC_PAGESIZE'), memory_ceiling_gib=self.memory_ceiling)
                    if not settings['admitted'] or memory <= retry_memory:
                        if not waiting:
                            self.transition(stage, 'WAITING', allocation=settings, retry_after=retry_memory)
                            waiting = True
                        if on_wait is not None:
                            on_wait(stage, settings, retry_memory)
                        time.sleep(WAIT_SECONDS)
                        continue
                    self.transition(stage, 'RUNNING', attempt=attempt, allocation=settings)
                    status, log = self.run_unit(stage, settings, attempt)
                    if status == 'PASS' and not self.pipeline.checkpoint(stage):
                        status = 'STOP'
                    if status == 'OOM' and attempt == 1 and stage in SHORT:
                        retry_memory = max(memory, pgo_pair.free_memory())
                        self.transition(stage, 'OOM', log=str(log), retry_after=retry_memory)
                        self.clean_retry(stage)
                        attempt, waiting = 2, False
                        continue
                    self.transition(stage, status if status != 'OOM' else 'STOP', log=str(log), attempt=attempt,
                                    disk_after=shutil.disk_usage(self.workspace).free)
                    cleanup = self.contract.get('watchdog_cleanup', {}).get(stage)
                    if status == 'INTERRUPTED' and cleanup and stage in HEAVY:
                        path = scoped(self.workspace, cleanup)
                        if path.exists():
                            remove_tree(self.workspace, path)
                            self.transition(stage, 'CLEANUP', path=str(path))
                    if status != 'PASS':
                        return self.history
                    break
        return self.history

    def verify(self, dry):
        repo = scoped(self.workspace, self.contract['integration_repository'])
        pkg = repo / 'packaging'
        settings = self.site['verification']
        if dry:
            return dict(architectures=['x86_64', 'aarch64', 'armv7l'], argv_cases=8,
                        helper_tests=settings['helper_tests'], strip_replay=settings['strip_replay'],
                        profiles='package LLVM version, compressed and expanded SHA256, T/D mapping and fallback')
        git_identity(repo, self.site['identity'])
        require_ascii(pkg)
        spec, helper = pkg / 'llvm.spec', pkg / 'clang-bolt-helper.py'
        version = manifest.spec_version(spec)
        for path in pkg.rglob('*.py'):
            compile(path.read_bytes(), str(path), 'exec')
        cfg = pgo_pair.read(Path(settings['rpm_config']))
        work = self.work / f'verify-{time.time_ns()}'
        work.mkdir(parents=True)
        for arch in ('x86_64', 'aarch64', 'armv7l'):
            for project in ('T', 'D'):
                macro = ['--define', '_toolchain clang'] if project == 'T' else ['--undefine', '_toolchain']
                command = [*cfg['argv'], *cfg['base_args'], '--target', f'{arch}-tizen-linux', *macro,
                           '--define', f'_sourcedir {pkg}', '-P', str(spec)]
                data = subprocess.check_output(command, env={**os.environ, **cfg.get('env', {})})
                sources = re.findall(rb'(?mi)^Source(\d*):', data)
                if len(set(sources)) != len(sources):
                    raise RuntimeError(f'Duplicate Source macro in {project} {arch}')
                (work / f'{project}-{arch}.spec').write_bytes(data)
        doc = pgo_pair.read(pkg / 'llvm-profiles.manifest')
        for project in ('T', 'D'):
            for bolt in (False, True):
                manifest.validate(doc, pkg, project, True, bolt, llvm_version=version)
        argv_result = check_helper_argv.check(spec, helper, cfg, work / 'argv',
                                              'T-clang.profdata.xz', 'T-clang.fdata.xz',
                                              'llvm-profiles.manifest')
        if argv_result['status'] != 'PASS' or len(argv_result['matrix']) != 8:
            raise RuntimeError('Unexpected helper argv in the T/D matrix')
        expanded = subprocess.check_output(
            [*cfg['argv'], *cfg['base_args'], '--target', 'x86_64-tizen-linux',
             '--define', '_toolchain gcc', '--define', '_with_clang_pgo 1',
             '--define', f'_sourcedir {pkg}', '-P', str(spec)],
            env={**os.environ, **cfg.get('env', {})})
        if b'PGO_PROFILE_FALLBACK' not in expanded or b'pgo-prepare' in expanded:
            raise RuntimeError('An unsupported toolchain did not select the baseline build')
        (work / 'other-toolchain.spec').write_bytes(expanded)
        self.profile_rejection_fixture(doc, pkg, helper, work, version)
        for key in ('helper_tests', 'strip_replay'):
            argv = [arg.format_map({**self.pipeline.paths, 'repository': str(repo), 'work': str(work)})
                    for arg in settings[key]]
            with (work / f'{key}.log').open('xb') as out:
                subprocess.run(argv, cwd=repo, stdout=out, stderr=subprocess.STDOUT, check=True)
        return {'status': 'PASS', 'project': self.project, 'work': str(work), 'argv': '8/8'}

    def profile_rejection_fixture(self, doc, pkg, helper, work, version):
        absent = work / 'only-toolchain.json'
        pgo_pair.save(absent, {**doc, 'profiles': [row for row in doc['profiles'] if row['project'] == 'T']})
        original = pkg / 'T-clang.profdata.xz'
        for suffix in ('PGO', 'BOLT'):
            output = work / f'missing-{suffix}' / 'pgo-profiles'
            output.parent.mkdir()
            args = ['--bolt-profile', str(pkg / 'T-clang.fdata.xz')] if suffix == 'BOLT' else []
            p = subprocess.run([sys.executable, '-B', helper, 'pgo-prepare', absent, 'D', output,
                                original, '--llvm-version', version, *args], capture_output=True)
            if p.returncode == 0 or b'missing profile mapping' not in p.stderr or output.exists():
                raise RuntimeError('The product did not reject a missing selected profile')
        corrupt = work / 'corrupt' / original.name
        corrupt.parent.mkdir()
        corrupt.write_bytes(b'corrupt profile')
        out = work / 'rejected-T' / 'pgo-profiles'
        out.parent.mkdir()
        p = subprocess.run([sys.executable, '-B', helper, 'pgo-prepare', absent, 'T', out, corrupt,
                            '--llvm-version', version],
                           capture_output=True)
        if p.returncode == 0 or b'compressed profile identity mismatch' not in p.stderr or out.exists():
            raise RuntimeError('The product did not reject a corrupted profile')

        stale = work / 'stale-version.json'
        pgo_pair.save(stale, {**doc, 'llvm_version': version + '.mismatch'})
        for project in ('T', 'D'):
            output = work / f'stale-{project}' / 'pgo-profiles'
            output.parent.mkdir()
            p = subprocess.run([sys.executable, '-B', helper, 'pgo-prepare', stale, project, output,
                                pkg / f'{project}-clang.profdata.xz', '--llvm-version', version], capture_output=True)
            if p.returncode == 0 or b'Regenerate both profile pairs' not in p.stderr or output.exists():
                raise RuntimeError(f'The product did not reject a stale profile version for {project}')

    def integrate(self, dry):
        source = scoped(self.workspace, self.contract['integration_repository'])
        version = self.config['llvm_version']
        if dry:
            return {'projects': ['T', 'D'], 'llvm_version': version, 'tree': str(source), 'remote_write': False}
        git_identity(source, self.site['identity'])
        if git(source, 'status', '--porcelain'):
            raise RuntimeError('Integration requires a clean local checkout')
        pkg = source / 'packaging'
        spec = pkg / 'llvm.spec'
        if manifest.spec_version(spec) != version:
            raise RuntimeError('Integration recipe Version differs from the generation version')
        path = pkg / 'llvm-profiles.manifest'
        document = {'format': 1, 'llvm_version': version, 'profiles': []}
        assets = {}
        for project in ('T', 'D'):
            flow = self if project == self.project else Workflow(self.path, project)
            if flow.config['llvm_version'] != version:
                raise RuntimeError('T and D must be generated for the same LLVM version')
            if not all(flow.pipeline.checkpoint(stage) for stage in STAGES):
                raise RuntimeError(f'Integration requires all eight validated checkpoints for {project}')
            pair = pgo_pair.read(flow.output / path.name)
            for bolt in (False, True):
                row = manifest.validate(pair, flow.output, project, True, bolt, llvm_version=version)
                document['profiles'].append(row)
                for field in ('profdata', 'bolt_profile'):
                    if field in row:
                        name = row[field]['file']
                        assets[name] = flow.output / name
            if (len(pair['profiles']) != 2 or document['profiles'][-2]['profdata'] != document['profiles'][-1]['profdata']):
                raise RuntimeError(f'Expected one independent PGO/BOLT pair for {project}')
        spec_text = spec.read_text()
        if any(name not in spec_text for name in assets):
            raise RuntimeError('The recipe must declare the Sources for both projects')

        targets = [path, *[pkg / name for name in assets]]
        tracked = set(git(source, 'ls-files', '--', *targets).splitlines())
        new_targets = [target for target in targets if str(target.relative_to(source)) not in tracked]
        if any(target.exists() or target.is_symlink() for target in new_targets):
            raise RuntimeError('Integration would replace an untracked profile input')
        replaced = False
        try:
            with tempfile.TemporaryDirectory(prefix='.profile-update-', dir=pkg) as directory:
                staged = Path(directory)
                for name, origin in assets.items():
                    shutil.copyfile(origin, staged / name)
                pgo_pair.save(staged / path.name, document)
                replaced = True
                for target in targets:
                    (staged / target.name).replace(target)
            self.verify(False)
            git(source, 'add', '--', *targets)
            git(source, 'commit', '-m', 'Refresh the LLVM PGO and BOLT profile pairs')
        except BaseException:
            if replaced:
                if tracked:
                    git(source, 'restore', '--source=HEAD', '--staged', '--worktree', '--', *sorted(tracked))
                for target in new_targets:
                    if git(source, 'ls-files', '--', target):
                        git(source, 'restore', '--source=HEAD', '--staged', '--', target)
                    target.unlink(missing_ok=True)
            raise
        return {'status': 'PASS', 'llvm_version': version, 'revision': git(source, 'rev-parse', 'HEAD')}


def argument_parser():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--config', type=Path)
    sub = args.add_subparsers(dest='action', required=True)
    check = sub.add_parser('check')
    check.add_argument('--previous', type=Path, required=True)
    source = check.add_mutually_exclusive_group(required=True)
    source.add_argument('--current', type=Path)
    source.add_argument('--project', choices=('T', 'D'))
    check.add_argument('--write-current', type=Path)
    check.add_argument('--failed-gate', action='append', default=[])
    export = sub.add_parser('export')
    export.add_argument('--evidence', type=Path, required=True)
    export.add_argument('--output', type=Path, required=True)
    for name in ('preflight', 'generate', 'integrate', 'verify', 'report', '_worker'):
        command = sub.add_parser(name)
        command.add_argument('--project', choices=('T', 'D'), required=True)
        command.add_argument('--dry-run', action='store_true')
        if name == 'generate':
            command.add_argument('--show-wait', action='store_true')
        if name == '_worker':
            command.add_argument('stage', choices=STAGES)
            command.add_argument('allocation', type=Path)
    return args


def main():
    args = argument_parser()
    opts = args.parse_args()
    try:
        if opts.action == 'export':
            qualification_export.export(opts.evidence, opts.output, opts.config)
            return
        if opts.action == 'check':
            if opts.project:
                if not opts.config:
                    args.error('--config is required when check takes --project')
                workflow = Workflow(opts.config, opts.project, resume_state=False)
                current = workflow.input_identity()
                if opts.write_current:
                    pgo_pair.save(scoped(workflow.workspace, str(opts.write_current.resolve())),
                                  current, replace=True)
            else:
                if opts.write_current:
                    args.error('--write-current requires --project')
                current = pgo_pair.read(opts.current)
            reasons = changes(pgo_pair.read(opts.previous), current, opts.failed_gate)
            result = {'regenerate_or_requalify': bool(reasons), 'reasons': reasons}
        else:
            if not opts.config:
                args.error('--config is required for this subcommand')
            workflow = Workflow(opts.config, opts.project)
            if opts.action == 'generate':
                result = workflow.plan() if opts.dry_run else workflow.generate(report_wait if opts.show_wait else None)
            elif opts.action == 'report':
                result = workflow.history
            elif opts.action == '_worker':
                workflow.pipeline.approved = pgo_pair.read(opts.allocation)
                workflow.pipeline.execute([opts.stage], True)
                return
            else:
                result = getattr(workflow, opts.action)(opts.dry_run)
        print(json.dumps(result, indent=2))
        if opts.action == 'generate' and not opts.dry_run and not all(workflow.pipeline.checkpoint(s) for s in STAGES):
            raise SystemExit(1)
    except (OSError, RuntimeError, KeyError, ValueError, subprocess.SubprocessError) as error:
        args.exit(1, f'STOP: {error}\n')


if __name__ == '__main__':
    main()
