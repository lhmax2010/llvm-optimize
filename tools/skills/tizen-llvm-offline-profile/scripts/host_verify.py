#!/usr/bin/env python3
"""Set up a refresh workspace, validate both projects, or generate one pair."""

import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit


EVIDENCE = 'https://github.com/lhmax2010/llvm-optimize.git'
SKILL = 'tools/skills/tizen-llvm-offline-profile'
SPARSE = (SKILL, 'tools/bench_inputs/real_tu', 'tools/bench_inputs/real_tu_aarch64', 'docs/workflow')
PROJECTS = ('T', 'D')
CHECKOUTS = ('source', 'release-source', *(f'projects/{p}/{s}-source'
              for p in PROJECTS for s in ('g1', 'g4')))
STAGES = ('instrumented-build', 'ir-train', 'merge-profdata', 'pgo-build',
          'bolt-tools-relink', 'bolt-instrument-train-merge', 'bolt-match', 'write-manifest')
TOOLS = (
    ('python3', '--version'), ('git', '--version'), ('gbs', '--version'), ('bwrap', '--version'),
    ('cmake', '--version'), ('ninja', '--version'), ('readelf', '--version'), ('rpmspec', '--version'),
    ('cpio', '--version'), ('xz', '--version'), ('sha256sum', '--version'),
    ('systemd-run', '--version'), ('systemctl', '--version'), ('stat', '--version'),
)
SETUP_STEPS = ('Host tools', 'Sparse evidence checkout', 'Training inputs and SHA256',
               'T snapshot and sysroots', 'D snapshot and sysroots', 'LLVM source and revision',
               'GBS export branch and tag', 'Repository Git identity', 'Refresh and GBS configuration')
VERIFICATION_REVISION = '67192b4ef0f409fe1853cb4f503f40ac4acebda0'
VERIFICATION_REF = 'refs/changes/11/365211/2'
NOT_RUN = 'not run'
FIRST_GATE_ERROR = re.compile(
    r'BOLT_GATE_FAILED|PGO_GATE_FAILED|fatal error:|\berror:|RuntimeError:|^STOP:|'
    r'Training ran out of static value-profile counters|'
    r'PGO_(?:NINJA|RUNTIME)_CHECK.*(?:"status"\s*:\s*"FAIL"|"violation_count"\s*:\s*[1-9])', re.I)


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def read(path):
    return json.loads(path.read_text())


def digest(path, algorithm='sha256'):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def save(path, data):
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        out.write(data)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def write_json(path, obj):
    save(path, json.dumps(obj, indent=2) + '\n')


class Host:
    def __init__(self, workspace):
        if not workspace.is_absolute() or workspace == Path(workspace.anchor) or workspace.resolve() != workspace:
            raise ValueError('Use an absolute, canonical workspace path')
        self.root = workspace
        self.root.mkdir(parents=True, exist_ok=True)
        self.reports = self.directory('reports')
        self.state = self.path('reports/verification.json')
        self.report = self.path('reports/refresh-verification.md')
        self.logs = self.directory(f'reports/logs/{time.time_ns()}')
        self.skill = self.path(f'evidence/{SKILL}')
        self.env = dict(os.environ, LC_ALL='C', GIT_TERMINAL_PROMPT='0',
                        PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1')
        for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_COMMON_DIR', 'GIT_OBJECT_DIRECTORY',
                    'GIT_ALTERNATE_OBJECT_DIRECTORIES', 'GIT_INDEX_FILE', 'PYTHONPATH', 'PYTHONPYCACHEPREFIX'):
            self.env.pop(key, None)
        self.env['TMPDIR'] = str(self.directory('tmp'))

    def path(self, value):
        path = self.root / value
        if not path.is_relative_to(self.root) or path.resolve() != path:
            raise ValueError(f'Path is outside or aliased within the workspace: {path}')
        return path

    def directory(self, value):
        path = self.path(value)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def execute(self, argv, *, cwd=None, log=None, live=False):
        argv = list(map(str, argv))
        directory = self.path(cwd) if cwd else self.root
        if log is None:
            result = subprocess.run(argv, text=True, errors='replace', cwd=directory,
                                    env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(result.stdout.strip() or f'{argv[0]} exited {result.returncode}')
            return result.stdout.strip()
        with log.open('x') as out:
            with subprocess.Popen(argv, text=True, errors='replace', cwd=directory,
                                  env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as process:
                for line in process.stdout:
                    out.write(line)
                    if live:
                        print(line, end='', flush=True)
                code = process.wait()
        if code:
            raise RuntimeError(f'{argv[0]} exited {code}: {self.first_error(log)} ({log})')
        return log.read_text(errors='replace')

    def git(self, repo, *argv):
        return self.execute(('git', '-C', repo, *argv))

    def verify_repository(self, repo):
        git_dir = Path(self.git(repo, 'rev-parse', '--absolute-git-dir'))
        if git_dir != repo / '.git' or self.path(git_dir) != git_dir:
            raise ValueError(f'Expected a private Git checkout: {repo}')

    def clone(self, repo, source, *flags, sparse, revision=None, branch=None):
        valid_destination = self.path(repo)
        if valid_destination.exists():
            self.verify_repository(repo)
            if self.git(repo, 'remote', 'get-url', 'origin') != str(source):
                raise ValueError(f'Checkout origin differs: {repo}')
            if revision and self.git(repo, 'rev-parse', 'HEAD') != revision:
                raise ValueError(f'Checkout does not use the pinned revision {revision}: {repo}')
            self.git(repo, 'diff', '--quiet', 'HEAD', '--')
            if sorted(self.git(repo, 'sparse-checkout', 'list').splitlines()) != sorted(sparse):
                raise ValueError(f'Checkout has different sparse paths: {repo}')
            return 'SKIPPED'
        self.directory(repo.parent)
        with tempfile.TemporaryDirectory(dir=repo.parent, prefix='.clone-') as directory:
            staging = Path(directory) / 'repo'
            self.execute(('git', 'clone', *flags, '--no-checkout', '--', source, staging))
            self.git(staging, 'sparse-checkout', 'set', '--cone', *sparse)
            if revision:
                try:
                    self.git(staging, 'rev-parse', '--verify', f'{revision}^{{commit}}')
                except RuntimeError:
                    ref = VERIFICATION_REF if revision == VERIFICATION_REVISION else revision
                    self.git(staging, 'fetch', '--no-tags', 'origin', ref)
                    if self.git(staging, 'rev-parse', 'FETCH_HEAD^{commit}') != revision:
                        raise ValueError(f'Fetched {ref} at the wrong revision')
                self.git(staging, 'checkout', *(['-b', branch] if branch else ['--detach']), revision)
            else:
                self.git(staging, 'checkout', 'bolt-v4')
            staging.rename(repo)
        return 'created'

    @staticmethod
    def first_error(log):
        with log.open(errors='replace') as stream:
            first = None
            for line in stream:
                line = line.rstrip()
                if line and first is None:
                    first = line
                if FIRST_GATE_ERROR.search(line):
                    return line
        return first or 'No diagnostic output'

    def tools(self):
        if platform.system() != 'Linux' or platform.machine() != 'x86_64' or sys.version_info < (3, 11):
            raise RuntimeError('Linux x86_64 and Python 3.11 or newer are required')
        with (self.logs / 'tools.txt').open('x') as out:
            for argv in TOOLS:
                version = self.execute(argv)
                if argv[0] == 'rpmspec' and not re.search(r'\b4\.14\.1\b', version):
                    raise RuntimeError(f'Tizen RPM 4.14.1 is required: {version}')
                out.write(f'{argv[0]}: {version.splitlines()[0] if version else argv[0]}\n')
            rpm2cpio = shutil.which('rpm2cpio')
            if not rpm2cpio:
                raise RuntimeError('rpm2cpio is required to extract the pinned RPMs')
            out.write(f'rpm2cpio: {rpm2cpio}\n')
            if '--style' not in self.execute(('gbs', 'build', '--help')):
                raise RuntimeError('GBS build must support --style=tar')
            self.execute(('systemctl', '--user', 'show-environment'))
            if self.execute(('stat', '-fc', '%T', '/sys/fs/cgroup')) != 'cgroup2fs':
                raise RuntimeError('cgroup v2 is required')
            out.write(f'{platform.system()} {platform.machine()} {platform.release()}\n')
        return str(self.logs / 'tools.txt')

    def evidence(self):
        repo = self.path('evidence')
        status = self.clone(repo, EVIDENCE, '--single-branch', '--branch', 'bolt-v4',
                            '--filter=blob:none', sparse=SPARSE)
        return f'{status}; commit {self.git(repo, "rev-parse", "HEAD")}'

    def helper(self, script, *args):
        return self.execute((sys.executable, '-B', self.path(self.skill / 'scripts' / script), *args))

    def training(self):
        target = self.path('training')
        existing = target.exists()
        if not existing:
            self.helper('prepare_host.py', 'training', '--output', target)
        rows = read(self.path(self.skill / 'references/training-set.json'))
        checksums = []
        for row in rows:
            file = self.path(Path(row['file'].format(inputs=target, synthetic_dir=target/'synthetic')))
            if file.stat().st_size != row['bytes'] or digest(file) != row['sha256']:
                raise ValueError(f'Training SHA256 or byte length mismatch: {file}')
            checksums.append(f'{row["sha256"]}  {file.relative_to(target)}\n')
        sums = self.path(target/'SHA256SUMS')
        if len(rows) != 23 or sums.read_text() != ''.join(checksums):
            raise ValueError('Training SHA256SUMS differs from the pinned 23-file corpus')
        return f'{"SKIPPED; " if existing else ""}23/23 files, SHA256SUMS {digest(sums)}'

    def snapshot(self, project, snapshot):
        root = self.path(f'projects/{project}')
        receipt_path = self.path(root/'snapshot.json')
        existing = receipt_path.is_file()
        if not existing:
            for name in ('repomd.xml', 'build.conf.gz', 'build.conf', 'primary.xml.gz', 'rpms',
                         'sysroots/armv7l', 'sysroots/aarch64', 'sysroots/x86_64'):
                self.path(root/name)
            self.helper('prepare_host.py', 'snapshot', '--workspace', self.root,
                        '--project', project, '--snapshot', snapshot)
        receipt = read(receipt_path)
        if (receipt['project'], receipt['snapshot']) != (project, snapshot):
            raise ValueError(f'Cached snapshot does not match {project} {snapshot}')
        records = [(receipt[k], root / name) for k, name in
                   (('build', 'build.conf.gz'), ('primary', 'primary.xml.gz'))]
        packages = receipt['packages']
        expected = {(arch, name) for arch in ('armv7l', 'aarch64') for name in
                    ('libstdc++-devel', 'libstdc++', 'libgcc', 'glibc-devel', 'glibc')} | {('x86_64', 'clang'), ('x86_64', 'libstdc++-devel')}
        if len(packages) != len(expected) or {(row['arch'], row['name']) for row in packages} != expected:
            raise ValueError(f'Incomplete cached sysroot package receipts: {root}')
        records += [(row, root / 'rpms' / Path(urlsplit(row['url']).path).name) for row in packages]
        for row, filename in records:
            algorithm = next((key for key in ('sha512', 'sha256', 'sha1') if key in row), None)
            if not algorithm or digest(self.path(filename), algorithm) != row[algorithm]:
                raise ValueError(f'Snapshot metadata or RPM digest mismatch: {filename}')
        if digest(self.path(root/'build.conf')) != receipt['build_conf_sha256']:
            raise ValueError(f'Snapshot build.conf digest mismatch: {root}')
        for arch in ('armv7l', 'aarch64'):
            tree = self.path(root/'sysroots'/arch)
            for pattern in ('algorithm', 'c++config.h'):
                if not any(p.is_file() and p.resolve().is_relative_to(tree) for p in tree.rglob(pattern)):
                    raise ValueError(f'Extracted sysroot lacks {pattern}: {tree}')
        tree = self.path(root/'sysroots/x86_64')
        headers = list(tree.glob('usr/lib*/gcc/*/*/include/c++'))
        if len(headers) != 1 or not all((headers[0]/name).is_file() and
                                       (headers[0]/name).resolve().is_relative_to(tree)
                                       for name in ('vector', 'bits/stl_vector.h')):
            raise ValueError(f'Extracted libstdc++ headers missing or ambiguous: {tree}')
        if not any(p.is_file() and p.resolve().is_relative_to(tree) for p in tree.glob('usr/lib*/clang/*/include/stddef.h')):
            raise ValueError(f'Extracted Clang resource headers are missing: {tree}')
        return f'{"SKIPPED; " if existing else ""}{snapshot}, build.conf {receipt["build_conf_sha256"]}'

    def source(self, source, revision):
        if not re.fullmatch('[0-9a-f]{40}', revision):
            raise ValueError('Provide the full lowercase 40-character LLVM commit ID')
        location = Path(source)
        if location.is_absolute():
            source = str(self.path(location))
        elif not (urlsplit(source).scheme in ('https', 'ssh') and urlsplit(source).hostname):
            raise ValueError('Use an HTTPS/SSH repository URL or an absolute repository inside the workspace')
        original = self.path('source')
        status = [self.clone(original, source, '--no-local', sparse=('packaging',), revision=revision)]
        for name in CHECKOUTS[1:]:
            status.append(self.clone(self.path(name), original, '--shared', sparse=('packaging',),
                                     revision=revision, branch='profile-refresh' if name == 'release-source' else None))
        return ', '.join(status) + f'; pinned commit {revision}'

    def export_refs(self, revision):
        spec = self.path('source/packaging/llvm.spec').read_text()
        version = re.search(r'(?m)^Version:[ \t]+([^\s%]+)[ \t]*$', spec)
        if not version:
            raise ValueError('Cannot derive the GBS tag without a literal Version field')
        tag_version = version[1].replace('~', '%7E').replace('^', '%5E')
        refs = ('refs/heads/offline-export', f'refs/tags/upstream/{tag_version}')
        changed = []
        for name in CHECKOUTS:
            repo = self.path(name)
            for ref in refs:
                try:
                    target = self.git(repo, 'rev-parse', '--verify', f'{ref}^{{commit}}')
                except RuntimeError:
                    self.git(repo, 'update-ref', ref, revision, '0' * 40)
                    changed.append(f'{name} {ref} created at {revision}')
                    target = self.git(repo, 'rev-parse', '--verify', f'{ref}^{{commit}}')
                try:
                    self.git(repo, 'merge-base', '--is-ancestor', target, revision)
                except RuntimeError as error:
                    raise ValueError(f'GBS export ref {ref} is not in the pinned history of {name}') from error
                print(f'  {name} {ref} -> {target}', flush=True)
        return '; '.join(changed) if changed else 'SKIPPED; both export refs verified in all checkouts'

    def identity(self, name, email):
        if not name.strip() or not re.fullmatch(r'[^\s<>@]+@[^\s<>@]+', email) or any(x in name for x in '<>\r\n'):
            raise ValueError('Provide a Git author name and email')
        changed = False
        for item in CHECKOUTS:
            repo = self.path(item)
            for key, value in (('user.name', name), ('user.email', email)):
                try:
                    prior = self.git(repo, 'config', '--local', '--get', key)
                except RuntimeError:
                    prior = None
                if prior not in (None, value):
                    raise ValueError(f'Existing local {key} differs: {repo}')
                if prior is None:
                    self.git(repo, 'config', '--local', key, value)
                    changed = True
            for key in ('GIT_AUTHOR_IDENT', 'GIT_COMMITTER_IDENT'):
                if not self.git(repo, 'var', key).startswith(f'{name} <{email}> '):
                    raise ValueError(f'Effective Git identity differs from configured identity: {repo}')
        return ('configured' if changed else 'SKIPPED') + f'; {name} <{email}>'

    def configure(self, opts):
        target = self.path('refresh.json')
        lock = self.path('setup.json')
        expected = {'revision': opts.llvm_revision, 'T': opts.t_snapshot, 'D': opts.d_snapshot,
                    'identity': [opts.name, opts.email]}
        if lock.exists():
            actual = read(lock)
            if (any(actual.get(k) != v for k, v in expected.items())
                    or actual['config_sha256'] != digest(target)
                    or any(digest(self.path(f'projects/{p}/pipeline.json')) != actual['pipeline_sha256'][p]
                           for p in PROJECTS)):
                raise ValueError('Setup receipt or refresh configuration differs from the pinned inputs')
            return f'SKIPPED; {target}'
        if target.exists():
            raise ValueError(f'Existing configuration has no setup receipt: {target}')
        spec = self.path('source/packaging/llvm.spec').read_text()
        release = re.search(r'(?m)^Release:[ \t]+([0-9][0-9.]*)[ \t]*$', spec)
        if not release:
            raise ValueError('The native tar export needs a literal numeric Release field')
        headers_by_project = {}
        for project in PROJECTS:
            for item in ('tmp', 'gbs.conf', 'pipeline.json'):
                self.path(f'projects/{project}/{item}')
            tree = self.path(f'projects/{project}/sysroots/x86_64')
            headers = [self.path(path.parent.parent) for path in tree.glob('usr/lib*/clang/*/include/stddef.h')
                       if path.is_file()]
            if len(headers) != 1:
                raise ValueError(f'Expected one resource directory in {tree}, found: {headers}')
            headers_by_project[project] = headers[0]
        self.helper('prepare_host.py', 'configure', '--workspace', self.root, '--name', opts.name,
                    '--email', opts.email, '--t-snapshot', opts.t_snapshot, '--d-snapshot', opts.d_snapshot)
        write_json(self.path('rpm.json'), {'argv': ['rpmspec'], 'base_args': [], 'env': {}})
        pipelines = {}
        site = read(target)
        for project in PROJECTS:
            pipeline = self.path(f'projects/{project}/pipeline.json')
            options = read(pipeline)
            for native in site['projects'][project]['native'].values():
                native['package_nvr'] = f'llvm-{options["llvm_version"]}-{release[1]}'
            options['paths']['resource_dir'] = str(headers_by_project[project])
            write_json(pipeline, options)
            pipelines[project] = digest(pipeline)
        write_json(target, site)
        write_json(lock, {**expected, 'config_sha256': digest(target), 'pipeline_sha256': pipelines})
        return str(target)

    def setup(self, opts):
        todo = (
            ('the build-host administrator', self.tools),
            ('the GitHub access administrator', self.evidence),
            ('the profile maintainer', self.training),
            ('the snapshot publisher', lambda: self.snapshot('T', opts.t_snapshot)),
            ('the snapshot publisher', lambda: self.snapshot('D', opts.d_snapshot)),
            ('the LLVM repository maintainer',
             lambda: self.source(opts.llvm_source, opts.llvm_revision)),
            ('the LLVM packaging maintainer', lambda: self.export_refs(opts.llvm_revision)),
            ('the build-host administrator', lambda: self.identity(opts.name, opts.email)),
            ('the profile maintainer', lambda: self.configure(opts)),
        )
        data = self.data['setup'] = {}
        for index, (name, (owner, action)) in enumerate(zip(SETUP_STEPS, todo, strict=True), 1):
            label = f'STEP {index}: {name}'
            try:
                detail = action()
            except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as error:
                print(f'{label} ... FAIL', flush=True)
                print(f'{error}\nContact {owner}.', flush=True)
                data[name] = {'status': 'FAIL', 'detail': str(error), 'owner': owner}
                return 1
            print(f'{label} ... PASS ({detail})', flush=True)
            data[name] = {'status': 'PASS', 'detail': detail}
        return 0

    def refresh_config(self, *, for_run=False):
        config = self.path('refresh.json')
        site = read(config)
        if Path(site['workspace']) != self.root or 'evidence' in site:
            raise ValueError('Use the local, download-only refresh configuration in this workspace')
        self.path(site['state_directory'])
        self.verify_repository(self.path('source'))
        for project in PROJECTS:
            contract = site['projects'][project]
            for field in ('output', 'pipeline_config', 'build_conf', 'integration_repository'):
                self.path(contract[field])
            pipeline = read(self.path(contract['pipeline_config']))
            for field in ('llvm', 'gbs_config', 'inputs', 'synthetic_dir',
                          'sysroot_armv7l', 'sysroot_aarch64', 'resource_dir', 'skill_scripts'):
                self.path(pipeline['paths'][field])
            if pipeline['training'] != 'bundled':
                self.path(pipeline['training'])
        if for_run:
            receipt = read(self.path('setup.json'))
            if digest(config) != receipt['config_sha256']:
                raise ValueError('The refresh configuration differs from the verified setup receipt')
            for project in PROJECTS:
                path = self.path(site['projects'][project]['pipeline_config'])
                if digest(path) != receipt['pipeline_sha256'][project]:
                    raise ValueError(f'{project} pipeline differs from the verified setup receipt')
            self.path(site['verification']['rpm_config'])
            for project in PROJECTS:
                for name in ('g1-source', 'g4-source'):
                    self.verify_repository(self.path(f'projects/{project}/{name}'))
                for name in ('g1-root', 'g4-root', 'profiles'):
                    self.path(f'projects/{project}/{name}')
        return site

    def check_inputs(self, project):
        dest = self.logs / f'{project}-current-inputs.json'
        prior = self.path(f'projects/{project}/previous-inputs.json')
        if not prior.is_file():
            prior = self.logs / f'{project}-unrecorded-inputs.json'
            write_json(prior, {})
        return ['--previous', prior, '--project', project, '--write-current', dest]

    def refresh(self, action, project, *argv, live=False):
        options = ['--project', project, *argv] if action != 'check' else list(argv)
        mode = 'dry-run' if '--dry-run' in options else action
        log = self.logs / f'{project}-{mode}.log'
        text = self.execute((sys.executable, '-u', '-B', self.path(self.skill/'scripts/refresh.py'),
                             '--config', self.path('refresh.json'), action, *options), log=log, live=live)
        return (None if live else json.loads(text)), log

    def dryrun(self):
        self.data['dryrun'] = results = {}
        label = 'configuration'
        try:
            self.refresh_config()
            for project in PROJECTS:
                results[project] = {}
                for action in ('check', 'preflight', 'generate'):
                    label = f'{project} {action}' + (' --dry-run' if action == 'generate' else '')
                    results[project][action] = {'status': 'FAIL'}
                    options = {'check': lambda: self.check_inputs(project),
                               'preflight': lambda: [], 'generate': lambda: ['--dry-run']}[action]()
                    result, log = self.refresh(action, project, *options)
                    if action == 'check' and type(result.get('regenerate_or_requalify')) is not bool:
                        raise ValueError('Input comparison returned no regeneration decision')
                    if action == 'preflight' and (result.get('dry_run') is not False or
                                                   set(result.get('admission', {})) != set(STAGES)):
                        raise ValueError('Preflight did not check every generation stage')
                    if action == 'generate' and (result.get('executes_builds') is not False or
                                                 tuple(row['stage'] for row in result['stages']) != STAGES):
                        raise ValueError('Dry-run did not return the eight-stage no-build plan')
                    results[project][action] = {'status': 'PASS', 'log': str(log)}
                    print(f'{label} ... PASS ({log})', flush=True)
        except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as error:
            results['failure'] = {'location': label, 'detail': str(error)}
            print(f'PHASE1 FAIL ({label})\n{error}', flush=True)
            return 1
        print('PHASE1 PASS', flush=True)
        return 0

    def failure(self, history, location, error):
        events = history.get('events', [])
        stopped = next((event for event in reversed(events)
                        if event['status'] in ('STOP', 'INTERRUPTED', 'DEADLINE')), None)
        if location == 'generate' and stopped:
            location = stopped['stage']
            log = stopped.get('log')
            if log:
                path = self.path(log)
                try:
                    error = self.first_error(path)
                except OSError:
                    pass
            return {'location': location, 'detail': str(error), 'log': log}
        return {'location': location, 'detail': str(error)}

    def run(self, project):
        entry = self.data.setdefault('runs', {})[project] = {}
        error = None
        location = 'preflight'
        history = {}
        try:
            site = self.refresh_config(for_run=True)
            _, log = self.refresh('preflight', project)
            entry['preflight'] = str(log)
            print(f'{project} preflight ... PASS ({log})', flush=True)
            location = 'generate'
            self.refresh('generate', project, '--show-wait', live=True)
        except (OSError, RuntimeError, ValueError, KeyError, KeyboardInterrupt, subprocess.SubprocessError) as exc:
            error = str(exc) or 'Cancelled by operator'
        finally:
            try:
                history, log = self.refresh('report', project)
                entry['history'] = history
                entry['driver_report'] = str(log)
            except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                if error is None:
                    location, error = 'report', str(exc)
        if error is None:
            done = {row['stage'] for row in history.get('events', []) if row['status'] == 'PASS'}
            if done != set(STAGES):
                location, error = 'generate', 'Driver report has incomplete stage receipts'
        if error is not None:
            entry['failure'] = self.failure(history, location, error)
            row = entry['failure']
            print(f'RUN FAIL ({project} {row["location"]})\n{row["detail"]}', flush=True)
            return 1
        entry['status'] = 'PASS'
        entry['output'] = site['projects'][project]['output']
        print(f'RUN PASS ({project}): profile generation passed. Qualification is pending.', flush=True)
        return 0

    def optional_json(self, path):
        try:
            return read(self.path(path))
        except (OSError, ValueError):
            return {}

    def receipt(self, output, stage, name=None):
        obj = self.optional_json(output / f'{stage}.done.json')
        if name and obj.get('attempt'):
            return self.optional_json(Path(obj['attempt']) / name)
        return obj

    def render(self):
        lines = ['# Offline profile refresh verification', '', f'Workspace: `{self.root}`', '',
                 f'Updated: {timestamp()}', '', '## Inputs and host checks', '']
        for name in SETUP_STEPS:
            row = self.data.get('setup', {}).get(name, {})
            detail = row.get('detail', '').replace('\n', ' ')
            owner = ' Contact ' + row['owner'] + '.' if 'owner' in row else ''
            lines.append(f'- {name}: {row.get("status", NOT_RUN)}. {detail}{owner}'.rstrip())
        for project in PROJECTS:
            source = self.data.get('dryrun', {}).get(project, {}).get('check', {}).get('log')
            identity = self.optional_json(Path(source).with_name(f'{project}-current-inputs.json')) if source else {}
            lines.extend((f'- {project} LLVM tree: {identity.get("source_tree", NOT_RUN)}',
                          f'- {project} recipe SHA256: {identity.get("recipe_sha256", NOT_RUN)}',
                          f'- {project} ordered training identity SHA256: {identity.get("training_sha256", NOT_RUN)}'))
            preflight = self.data.get('dryrun', {}).get(project, {}).get('preflight', {}).get('log')
            preflight = self.optional_json(preflight) if preflight else {}
            allocation = preflight.get('admission', {}).get('instrumented-build', {})
            lines.extend((f'- {project} packaging ASCII preflight: {preflight.get("packaging", NOT_RUN)}',
                          f'- {project} preflight free memory and disk (bytes): '
                          f'{allocation.get("memory_available", NOT_RUN)} and {allocation.get("disk_available", NOT_RUN)}'))
        for project in PROJECTS:
            label = f'projects/{project}'
            snapshot = self.optional_json(label+'/snapshot.json')
            checks = self.data.get('dryrun', {}).get(project, {})
            packages = [Path(urlsplit(item['url']).path).name for item in snapshot.get('packages', [])]
            pipeline = self.optional_json(label+'/pipeline.json')
            lines.extend((
                f'- {project} generation and QB snapshot: {snapshot.get("snapshot", NOT_RUN)}',
                f'- {project} build.conf SHA256: {snapshot.get("build_conf_sha256", NOT_RUN)} '
                f'(compressed: {snapshot.get("build", {}).get("sha256", NOT_RUN)})',
                f'- {project} sysroot packages: {", ".join(packages) or NOT_RUN}',
                f'- {project} LLVM revision: {pipeline.get("source_commit", NOT_RUN)}',
            ))
            for action in ('check', 'preflight', 'generate'):
                item = checks.get(action, {})
                wording = 'generate --dry-run' if action == 'generate' else action
                lines.append(f'- {project} {wording}: {item.get("status", NOT_RUN)} {item.get("log", "")}'.rstrip())
        lines.extend(('', '## Generation receipts', '',
                      '| Project | Stage | Status | Start / end (UTC) | Elapsed s | Wait s | MemoryMax bytes | cgroup peak / VmHWM bytes | Free disk before / after bytes | Receipt |',
                      '| --- | --- | --- | --- | ---: | ---: | ---: | --- | --- | --- |'))
        runs = self.data.get('runs', {})
        for project in PROJECTS:
            entry = runs.get(project, {})
            history = entry.get('history', {})
            events = history.get('events', [])
            for index, stage in enumerate(STAGES, 1):
                rows = [event for event in events if event['stage'] == stage]
                last = rows[-1] if rows else {}
                start = next((row for row in reversed(rows) if row['status'] == 'RUNNING'), {})
                wait = next((row for row in rows if row['status'] == 'WAITING'), {})
                allocation = start.get('allocation', wait.get('allocation', {}))
                elapsed = self.seconds(start, last) if last.get('status') not in ('RUNNING', 'WAITING') else NOT_RUN
                waiting = self.seconds(wait, start or last) if wait and (start or last != wait) else NOT_RUN
                disk = f'{allocation.get("disk_available", NOT_RUN)} / {last.get("disk_after", NOT_RUN)}'
                memory = self.cgroup_peak(last)
                peak = f'{memory} / {last.get("process_vmhwm", NOT_RUN)}'
                lines.append(f'| {project} | G{index} {stage} | {last.get("status", NOT_RUN)} | '
                             f'{start.get("at", NOT_RUN)} / {last.get("at", NOT_RUN)} | {elapsed} | {waiting} | '
                             f'{allocation.get("memory_max", NOT_RUN)} | {peak} | {disk} | {last.get("log", NOT_RUN)} |')
            report = entry.get('driver_report', NOT_RUN)
            lines.extend((f'', f'- {project} driver report: {report}'))
        lines.extend(('', '| Project | Asset | Raw bytes | Raw SHA256 | XZ bytes | XZ SHA256 |',
                      '| --- | --- | ---: | --- | ---: | --- |'))
        collected = {}
        for project in PROJECTS:
            output = self.path(f'projects/{project}/profiles')
            manifest = self.optional_json(output/'llvm-profiles.manifest')
            row = next((item for item in manifest.get('profiles', []) if item.get('bolt')), {})
            collected[project] = (output, manifest)
            for key, name in (('profdata', 'profdata'), ('bolt_profile', 'fdata')):
                asset = row.get(key, {})
                lines.append(f'| {project} | {name} | ' + ' | '.join(
                    str(asset.get(field, NOT_RUN)) for field in ('bytes', 'sha256', 'xz_bytes', 'xz_sha256')) + ' |')
        lines.extend(('', '| Project | N | M | S | U | Q | R (%) | S/N (%) | Strip result |',
                      '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |'))
        for project, (output, _) in collected.items():
            match = self.optional_json(output/'bolt-match.json')
            cells = [str(match.get(field, NOT_RUN)) for field in ('N', 'M', 'S', 'U', 'Q')]
            cells += [f'{100 * match[field]:.6f}' if field in match else NOT_RUN for field in ('R', 'S_over_N')]
            lines.append(f'| {project} | ' + ' | '.join([*cells, NOT_RUN]) + ' |')
        lines.extend(('', '| Project | Ninja gate | Seconds | Workers | Ninja calls | Budget s | Seconds remaining | Violations |',
                      '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |'))
        for project, (output, _) in collected.items():
            for stage, name, label in (('pgo-build', 'product-pgo-gates.json', 'G4 before build'),
                                       ('bolt-tools-relink', 'product-ninja-after-reconfigure.json', 'G5 reconfiguration')):
                receipt = self.receipt(output, stage, name)
                timing = next(iter(receipt.get('PGO_NINJA_TIMING', [])), {})
                check = next(iter(receipt.get('PGO_NINJA_CHECK', [])), {})
                budget = timing.get('budget_seconds', 'missing') if timing else NOT_RUN
                remaining = NOT_RUN if not timing else 'missing'
                if type(budget) is int and 'seconds' in timing:
                    remaining = f'{budget - timing["seconds"]:.3f}'
                lines.append(f'| {project} | {label} | {timing.get("seconds", NOT_RUN)} | '
                             f'{timing.get("workers", NOT_RUN)} | {timing.get("ninja_calls", NOT_RUN)} | '
                             f'{budget} | {remaining} | {check.get("violation_count", NOT_RUN)} |')
        lines += ['', '## Qualification and diagnostics', '']
        lines.append('A RUN PASS records successful profile generation. Qualification requires separate QB and benchmark evidence.')
        for project, (output, manifest) in collected.items():
            provenance = self.optional_json(output/'provenance.json')
            runtime = self.receipt(output, 'pgo-build', 'product-pgo-gates.json')
            loader = self.receipt(output, 'bolt-tools-relink', 'in-root-loader.json')
            lines.extend((
                f'- {project} manifest LLVM version: {manifest.get("llvm_version", NOT_RUN)}',
                f'- {project} training warnings: {provenance.get("instrumentation_warnings", NOT_RUN)}',
                f'- {project} runtime audit: {runtime.get("PGO_RUNTIME_CHECK", NOT_RUN)}',
                f'- {project} in-root loader: {loader or NOT_RUN}',
                f'- {project} QB, ARM patchelf, strip qualification and benchmark: not run',
            ))
        lines += ('', '### Published ARM acceleration packages', '')
        for arch in ('aarch64', 'armv7l'):
            row = self.data.get('arm_accel_phdr', {}).get(arch, {})
            lines.append(f'- {arch} clang-accel PHDR: {row.get("status", NOT_RUN)} {row.get("log", "")}'.rstrip())
        lines.append('- ARM build-root start and compile smoke: record separately.')
        failure = self.data.get('last_failure')
        lines += ['', '### First failure', '',
                  ('    ' + ('\n    '.join(f'{failure["location"]}\n{failure["detail"]}'.splitlines()))
                   if failure else 'No failure recorded for the latest invocation.'), '',
                  f'Invocation logs: `{self.logs}`', '']
        save(self.report, '\n'.join(lines))

    def cgroup_peak(self, event):
        if 'cgroup_peak' in event:
            return event['cgroup_peak']
        if not event.get('log'):
            return NOT_RUN
        try:
            with self.path(event['log']).open(errors='replace') as stream:
                for line in stream:
                    m = re.fullmatch(r'Memory peak: ([0-9]+(?:\.[0-9]+)?)([BKMGT])\s*', line)
                    if m:
                        exponent = 'BKMGT'.index(m[2])
                        result = round(float(m[1]) * 1024**exponent)
                        return str(result) if not exponent else f'~{result} ({m[1]}{m[2]})'
        except (OSError, ValueError):
            pass
        return NOT_RUN

    @staticmethod
    def seconds(start, end):
        if 'at' not in start or 'at' not in end:
            return NOT_RUN
        return int((datetime.fromisoformat(end['at']) - datetime.fromisoformat(start['at'])).total_seconds())

    def audit_accel(self, opts):
        results = {}
        for arch, elf in (('aarch64', opts.aarch64_elf), ('armv7l', opts.armv7l_elf)):
            log = self.logs / f'accel-{arch}.log'
            try:
                self.execute((sys.executable, '-B', self.path(self.skill / 'scripts/check_elf_phdr.py'),
                              self.path(elf)), log=log, live=True)
            except (OSError, RuntimeError, ValueError) as error:
                results[arch] = {'status': 'FAIL', 'detail': str(error), 'log': str(log)}
            else:
                results[arch] = {'status': 'PASS', 'log': str(log)}
        self.data['arm_accel_phdr'] = results
        print('ARM ACCEL PHDR ' + ('FAIL' if any(r['status'] == 'FAIL' for r in results.values())
                                  else 'PASS'), flush=True)
        return results

    def invoke(self, opts):
        with self.path('reports/verification.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.data = read(self.state) if self.state.exists() else {}
            self.data.pop('last_failure', None)
            try:
                if opts.command == 'setup':
                    rc = self.setup(opts)
                    failed = next(((name, row) for name, row in self.data['setup'].items()
                                   if row['status'] == 'FAIL'), None)
                    failure = {'location': failed[0], 'detail': failed[1]['detail']} if failed else None
                elif opts.command == 'dryrun':
                    rc = self.dryrun()
                    failure = self.data['dryrun'].get('failure')
                elif opts.command == 'audit-accel':
                    failed = next(((arch, row) for arch, row in self.audit_accel(opts).items()
                                   if row['status'] == 'FAIL'), None)
                    failure = {'location': f'clang-accel {failed[0]}', 'detail': failed[1]['detail']} if failed else None
                    rc = int(failure is not None)
                else:
                    rc = self.run(opts.project)
                    failure = self.data['runs'][opts.project].get('failure')
                if failure:
                    self.data['last_failure'] = failure
                return rc
            finally:
                write_json(self.state, self.data)
                self.render()
                print(f'Report: {self.report}', flush=True)


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        f'Native Server verification revision: {VERIFICATION_REVISION} ({VERIFICATION_REF}).'))
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('setup', 'dryrun', 'run', 'audit-accel'):
        command = sub.add_parser(name)
        command.add_argument('--workspace', type=Path, required=True)
        if name == 'setup':
            for field in ('llvm-source', 'llvm-revision', 't-snapshot', 'd-snapshot', 'name', 'email'):
                command.add_argument('--'+field, required=True)
        elif name == 'run':
            command.add_argument('--project', choices=PROJECTS, required=True)
        elif name == 'audit-accel':
            command.add_argument('--aarch64-elf', type=Path, required=True)
            command.add_argument('--armv7l-elf', type=Path, required=True)
    return parser


def main():
    opts = argument_parser().parse_args()
    try:
        return Host(opts.workspace).invoke(opts)
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f'{opts.command} FAIL: {error}\nContact the build-host administrator.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
