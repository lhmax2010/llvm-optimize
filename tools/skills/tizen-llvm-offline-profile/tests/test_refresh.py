import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / 'scripts'))
import manifest
import pgo_pair
import refresh
import refresh_native


def put(path, value):
    path.write_text(json.dumps(value))
    return path


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def site(self):
        site = {'workspace': str(self.root), 'state_directory': str(self.root / 'state'),
                'identity': ['Test Maintainer', 'test@example.invalid'], 'projects': {}}
        site['verification'] = {'helper_tests': ['<fixture-helper>'], 'strip_replay': ['<fixture-elf-replay>']}
        for project in ('T', 'D'):
            cfg = pgo_pair.read(SKILL / 'config.example.json')
            cfg.update(project=project, snapshot=f'pinned-{project}-fixture')
            cfg['resources']['lock_path'] = str(self.root / f'{project}-pipeline.lock')
            contract = {'pipeline_config': str(put(self.root / f'{project}-pipeline.json', cfg)),
                        'qb_snapshot': cfg['snapshot'], 'output': str(self.root / f'{project}-output'),
                        'integration_repository': str(self.root / f'{project}-repo'), 'native': pgo_pair.read(SKILL / 'refresh.example.json')['projects'][project]['native'],
                        'runtime': {'root': str(self.root / f'{project}-root'), 'allowed_sonames': ['libc.so.6']}}
            site['projects'][project] = contract
        return put(self.root / 'refresh.json', site)

    def test_resource_boundaries(self):
        gib = refresh.GIB
        for stage, minimum in [('instrumented-build', 18), ('pgo-build', 18), ('ir-train', 5),
                               ('merge-profdata', 5), ('bolt-tools-relink', 12),
                               (refresh.BOLT_TRAIN, 18), ('bolt-match', 12), ('write-manifest', 12)]:
            with self.subTest(stage=stage):
                self.assertFalse(refresh.admission(stage, minimum*gib-1, refresh.DISK_BUILD)['admitted'])
                self.assertTrue(refresh.admission(stage, minimum*gib, refresh.DISK_BUILD)['admitted'])
        self.assertFalse(refresh.admission('pgo-build', 30*gib, refresh.DISK_BUILD-1)['admitted'])
        self.assertFalse(refresh.admission('bolt-match', 30*gib, refresh.DISK_STOP-1)['admitted'])
        self.assertEqual(refresh.admission('pgo-build', 22*gib, refresh.DISK_BUILD)['jobs'], 4)
        self.assertEqual(refresh.admission(refresh.BOLT_TRAIN, 30*gib, refresh.DISK_BUILD)['jobs'], 1)

    def test_changes_and_failed_gate(self):
        known = {key: 'same' for key in refresh.REGEN_KEYS}
        self.assertEqual(refresh.changes(known, known, []), [])
        changed = {**known, 'compiler_flags': ['-O2', '-g']}
        self.assertEqual(refresh.changes(known, changed, ['bolt-stale']),
                         ['changed:compiler_flags', 'failed:bolt-stale'])
        self.assertIn('unrecorded:recipe_sha256', refresh.changes({}, {}, []))

    def test_dry_run_both_projects_all_stages_without_commands(self):
        site = self.site()
        with patch.object(subprocess, 'Popen', side_effect=AssertionError('dry-run started a process')):
            for project in ('T', 'D'):
                workflow = refresh.Workflow(site, project)
                plan = workflow.plan()
                self.assertFalse(plan['executes_builds'])
                self.assertEqual([row['stage'] for row in plan['stages']], list(refresh.STAGES))
                self.assertIn('--thread-count=1', json.dumps(plan['stages'][5]))
                self.assertIn('-stale-threshold=5', json.dumps(plan['stages'][6]))
                self.assertEqual(workflow.integrate(True)['projects'], ['T', 'D'])
                self.assertEqual(workflow.verify(True)['argv_cases'], 8)
                self.assertEqual(workflow.history['events'], [])
        self.assertFalse((self.root / 'state').exists())

    def test_integration_requires_both_pairs_and_rolls_back_on_failed_verification(self):
        site = self.site()
        workflow = refresh.Workflow(site, 'T')
        repository = self.root / 'T-repo'
        pkg = repository / 'packaging'
        pkg.mkdir(parents=True)
        spec = pkg / 'llvm.spec'
        spec.write_text("Name: llvm\nVersion: 22.1.8\n" + "\n".join(
            f"Source{number}: {project}-clang.{kind}.xz"
            for number, (project, kind) in enumerate([
                ("T", "profdata"), ("T", "fdata"), ("D", "profdata"), ("D", "fdata")], 1202)))
        old = pkg / 'llvm-profiles.manifest'
        old.write_text('previous manifest\n')
        old_asset = pkg / 'T-clang.profdata.xz'
        old_asset.write_bytes(b'previous asset')
        refresh.git(repository, 'init', '-q')
        refresh.git(repository, 'config', '--local', 'user.name', 'Test Maintainer')
        refresh.git(repository, 'config', '--local', 'user.email', 'test@example.invalid')
        refresh.git(repository, 'add', '--', 'packaging')
        refresh.git(repository, 'commit', '-m', 'Stage package inputs')
        head = refresh.git(repository, 'rev-parse', 'HEAD')
        for project in ('T', 'D'):
            flow = refresh.Workflow(site, project)
            flow.output.mkdir()
            pg, bolt = flow.output/'clang.profdata', flow.output/'clang.fdata'
            pg.write_bytes(f'{project} profile'.encode())
            bolt.write_bytes(f'{project} bolt'.encode())
            manifest.generate(flow.output, project, '22.1.8', pg, bolt)
        d_manifest = self.root/'D-output/llvm-profiles.manifest'
        d_doc = pgo_pair.read(d_manifest)
        put(d_manifest, {**d_doc, 'llvm_version': '22.1.7'})
        with patch.object(refresh.RefreshPipeline, 'checkpoint', return_value=True):
            with self.assertRaisesRegex(ValueError, 'does not match package LLVM'):
                workflow.integrate(False)
            self.assertEqual(refresh.git(repository, 'status', '--porcelain'), '')
            put(d_manifest, d_doc)
            with patch.object(workflow, 'verify', side_effect=RuntimeError('fixture failed verification')):
                with self.assertRaisesRegex(RuntimeError, 'fixture failed verification'):
                    workflow.integrate(False)
            self.assertEqual(refresh.git(repository, 'status', '--porcelain'), '')
            self.assertEqual(refresh.git(repository, 'rev-parse', 'HEAD'), head)
            self.assertEqual(old.read_text(), 'previous manifest\n')
            self.assertEqual(old_asset.read_bytes(), b'previous asset')
            with patch.object(workflow, 'verify', return_value={'status':'PASS'}):
                result = workflow.integrate(False)
            self.assertEqual(result['status'], 'PASS')
            self.assertEqual(refresh.git(repository, 'rev-parse', 'HEAD^'), head)
            self.assertEqual(set(pgo_pair.read(old)), {'format', 'llvm_version', 'profiles'})
            for project in ('T', 'D'):
                manifest.validate(pgo_pair.read(old), pkg, project, True, True, llvm_version='22.1.8')

    def test_checkpoint_and_state_resume_rehash_artifacts(self):
        site = self.site()
        workflow = refresh.Workflow(site, 'T')
        workflow.work.mkdir()
        workflow.output.mkdir()
        step = refresh.STAGES[0]
        kept = workflow.output / 'clang'
        kept.write_bytes(b'fixture')
        audit = put(workflow.output / refresh.CHECKPOINT_EVIDENCE[step], {'count': 0})
        flags = put(workflow.output / refresh.G1_FLAGS_RECEIPT, {'status': 'PASS'})
        put(workflow.output / f'{step}.done.json', {'stage': step, 'identity': workflow.pipeline.state_digest,
            'artifacts': [{'path': str(path), **manifest.file_identity(path)} for path in (kept, audit, flags)]})
        workflow.transition(step, 'PASS')
        second = refresh.Workflow(site, 'T')
        self.assertTrue(second.pipeline.checkpoint(step))
        self.assertEqual(second.history['events'][0]['status'], 'PASS')
        kept.write_bytes(b'tampered')
        with self.assertRaisesRegex(RuntimeError, 'artifact changed'):
            second.pipeline.checkpoint(step)

    def test_complete_fixture_run_oom_retry_and_resume(self):
        site = self.site()
        workflow = refresh.Workflow(site, 'D')
        workflow.output.mkdir()
        calls = []

        def fake_unit(stage, settings, attempt):
            calls.append((stage, attempt))
            log = workflow.work / f'{stage}-{attempt}.log'
            log.write_text('deterministic offline fixture\n')
            if (stage, attempt) == ('bolt-match', 1):
                return 'OOM', log
            artifacts = [log]
            if stage in refresh.CHECKPOINT_EVIDENCE:
                artifacts.append(put(workflow.output / refresh.CHECKPOINT_EVIDENCE[stage], {'fixture': True}))
            if stage == 'instrumented-build':
                artifacts.append(put(workflow.output / refresh.G1_FLAGS_RECEIPT, {'status': 'PASS'}))
            put(workflow.output / f'{stage}.done.json', {'stage': stage, 'identity': workflow.pipeline.state_digest,
                'artifacts': [{'path': str(path), **manifest.file_identity(path)} for path in artifacts]})
            return 'PASS', log

        with patch.object(refresh.Workflow, 'preflight', return_value={}), \
                patch.object(workflow, 'run_unit', side_effect=fake_unit), \
                patch.object(refresh.shutil, 'disk_usage', return_value=SimpleNamespace(free=refresh.DISK_BUILD)), \
                patch.object(pgo_pair, 'free_memory', side_effect=range(30*refresh.GIB, 31*refresh.GIB)):
            state = workflow.generate()
        self.assertEqual([row for row in calls if row[0] == 'bolt-match'], [('bolt-match', 1), ('bolt-match', 2)])
        self.assertEqual([row['stage'] for row in state['events'] if row['status'] == 'PASS'], list(refresh.STAGES))
        second = refresh.Workflow(site, 'D')
        with patch.object(second, 'preflight', return_value={}), \
                patch.object(second, 'run_unit', side_effect=AssertionError('completed stage was repeated')):
            self.assertEqual(second.generate(), state)

    def test_preflight_sentinel_requires_actual_exit_before_compilation(self):
        spec = b'Name: llvm\n%build\nninja\n%install\n'
        self.assertIn(b'echo OFFLINE_PROFILE_ROOT_PREFLIGHT_OK\nexit 86\n', refresh_native.prepare_spec(spec))
        text = '[ 0s] Executing(%build)\n[ 0s] OFFLINE_PROFILE_ROOT_PREFLIGHT_OK\n[ 0s] + exit 86\n'
        refresh_native.verify_probe(text, 1)
        for data, rc in [(text, 0), (text + '[ 1s] + ninja\n', 1), ('file not found\n', 1)]:
            with self.assertRaises(RuntimeError):
                refresh_native.verify_probe(data, rc)

    def test_training_requires_target_sysroot_cpp_headers(self):
        sysroot = self.root / 'aarch64'
        row = {'target': 'aarch64', 'compiler_args': [f'--sysroot={sysroot}']}
        with self.assertRaisesRegex(RuntimeError, 'libstdc'):
            refresh.verify_sysroots([row])
        include = sysroot / 'usr/include/c++/14'
        include.mkdir(parents=True)
        (include / 'algorithm').touch()
        refresh.verify_sysroots([row])

    def test_loader_allows_system_alias_and_rejects_foreign_libraries(self):
        libs = self.root / 'usr/lib64'
        libs.mkdir(parents=True)
        (libs / refresh_native.LOADER).touch()
        (libs / 'libc.so.6').touch()
        (libs / 'libtinfo.so.6').touch()
        allow = {refresh_native.LOADER, 'libc.so.6'}
        trace = ('linux-vdso.so.1 (0x10)\nlibc.so.6 => /usr/lib64/libc.so.6 (0x20)\n'
                 '/lib64/ld-linux-x86-64.so.2 => /usr/lib64/ld-linux-x86-64.so.2 (0x30)\n')
        self.assertEqual(set(refresh_native.loader_dependencies(trace, self.root, allow)), allow)
        with self.assertRaisesRegex(RuntimeError, 'Unexpected runtime dependency'):
            refresh_native.loader_dependencies(trace + 'libtinfo.so.6 => /usr/lib64/libtinfo.so.6 (0x40)',
                                                self.root, allow)
        with self.assertRaisesRegex(RuntimeError, 'Unexpected runtime dependency'):
            refresh_native.loader_dependencies(trace.replace('/usr/lib64/libc.so.6', '/foreign/libc.so.6'),
                                                self.root, allow)

    def test_manifest_missing_project_and_bad_pair(self):
        pg, bolt = self.root / 'clang.profdata', self.root / 'clang.fdata'
        pg.write_bytes(b'fixture PGO')
        bolt.write_bytes(b'fixture BOLT')
        doc = manifest.generate(self.root, 'T', '22.1.8', pg, bolt)
        with self.assertRaisesRegex(ValueError, 'missing profile mapping'):
            manifest.select(doc, 'D', True, True, llvm_version='22.1.8')
        manifest.validate(doc, self.root, 'T', True, True, llvm_version='22.1.8')
        (self.root / 'T-clang.fdata.xz').write_bytes(b'corrupt')
        with self.assertRaises(ValueError):
            manifest.validate(doc, self.root, 'T', True, True, llvm_version='22.1.8')


if __name__ == '__main__':
    unittest.main()
