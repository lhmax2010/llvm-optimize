import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import host_verify
import refresh


class HostVerifyTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name).resolve()
        self.host = host_verify.Host(self.workspace)
        self.setup_args = ['--llvm-source', str(self.workspace/'upstream'),
                           '--llvm-revision', 'a'*40, '--t-snapshot', 'tizen-base-toolchain_20261127.122133',
                           '--d-snapshot', 'tizen-base-dev_20261127.025007',
                           '--name', 'Test', '--email', 'test@example.invalid']

    def invoke(self, command, *args):
        opts = host_verify.argument_parser().parse_args(
            [command, '--workspace', str(self.workspace), *args])
        terminal = io.StringIO()
        with contextlib.redirect_stdout(terminal):
            code = self.host.invoke(opts)
        self.assertIn(f'Report: {self.host.report}', terminal.getvalue())
        return code, terminal.getvalue(), self.host.report.read_text()

    def stub_setup(self, keep=None):
        for step in ('tools', 'evidence', 'training', 'snapshot', 'source', 'export_refs', 'identity', 'configure'):
            if step != keep:
                self.enterContext(patch.object(self.host, step, return_value='fixture'))

    def test_missing_tool_stops_before_checkout(self):
        self.stub_setup('tools')
        with patch.object(self.host, 'execute', side_effect=FileNotFoundError('missing gbs')):
            code, terminal, report = self.invoke('setup', *self.setup_args)
        self.assertEqual(code, 1)
        self.assertIn('STEP 1: Host tools ... FAIL', terminal)
        self.assertIn('Contact the build-host administrator.', terminal)
        self.assertIn('missing gbs', report)
        self.host.evidence.assert_not_called()

    def test_pinned_training_hash_mismatch_stops(self):
        self.stub_setup('training')
        training = self.host.directory('training/synthetic')
        (training/'A.cpp').write_bytes(b'wrong')
        evidence = self.host.directory(self.host.skill/'references')
        (evidence/'training-set.json').write_text(json.dumps([
            {'file':'{synthetic_dir}/A.cpp', 'bytes':5, 'sha256':'a'*64}]))
        code, terminal, report = self.invoke('setup', *self.setup_args)
        self.assertEqual(code, 1)
        self.assertIn('STEP 3: Training inputs and SHA256 ... FAIL', terminal)
        self.assertIn('Training SHA256 or byte length mismatch', report)
        self.host.snapshot.assert_not_called()

    def test_unreachable_snapshot_stops_at_first_project(self):
        self.stub_setup('snapshot')
        with patch.object(self.host, 'helper', side_effect=OSError('HTTP Error 404: snapshot absent')) as helper:
            code, terminal, report = self.invoke('setup', *self.setup_args)
        self.assertEqual(code, 1)
        self.assertEqual(helper.call_count, 1)
        self.assertIn('STEP 4: T snapshot and sysroots ... FAIL', terminal)
        self.assertIn('HTTP Error 404', report)
        self.host.source.assert_not_called()

    def upstream(self):
        upstream = self.host.directory('upstream')
        self.host.git(upstream, 'init', '-q', '-b', 'main')
        (upstream/'packaging').mkdir()
        (upstream/'packaging/llvm.spec').write_text('Name: llvm\nVersion: 22.1.8\n')
        self.host.git(upstream, 'add', '.')
        self.host.git(upstream, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                      'commit', '-qm', 'Pinned fixture')
        return upstream, self.host.git(upstream, 'rev-parse', 'HEAD')

    def test_missing_revision_does_not_install_checkout(self):
        self.stub_setup('source')
        self.upstream()
        code, terminal, report = self.invoke('setup', *self.setup_args)
        self.assertEqual(code, 1)
        self.assertIn('STEP 6: LLVM source and revision ... FAIL', terminal)
        self.assertIn('a'*40, report)
        self.assertFalse((self.workspace/'source').exists())
        self.host.export_refs.assert_not_called()

    def test_export_refs_are_local_and_rerun_reuses_checkouts(self):
        upstream, revision = self.upstream()
        self.assertIn('created', self.host.source(str(upstream), revision))
        self.assertIn('created at', self.host.export_refs(revision))
        for name in host_verify.CHECKOUTS:
            checkout = self.workspace/name
            for ref in ('refs/heads/offline-export', 'refs/tags/upstream/22.1.8'):
                self.assertEqual(self.host.git(checkout, 'rev-parse', ref), revision)
        with self.assertRaises(RuntimeError):
            self.host.git(upstream, 'rev-parse', '--verify', 'refs/heads/offline-export')
        self.assertIn('SKIPPED', self.host.source(str(upstream), revision))
        self.assertIn('SKIPPED', self.host.export_refs(revision))
        self.assertIn('configured', self.host.identity('Test', 'test@example.invalid'))
        self.assertIn('SKIPPED', self.host.identity('Test', 'test@example.invalid'))

    def test_export_uses_literal_suffixed_version(self):
        upstream, revision = self.upstream()
        self.host.source(str(upstream), revision)
        spec = self.workspace/'source/packaging/llvm.spec'
        spec.write_text('Name: llvm\nVersion: 22.1.8~rc1\n')
        self.assertIn('refs/tags/upstream/22.1.8%7Erc1', self.host.export_refs(revision))

    def test_missing_export_branch_fails_when_fixed_create_is_denied(self):
        self.stub_setup('export_refs')
        upstream, revision = self.upstream()
        self.assertIn('created', host_verify.Host.source(self.host, str(upstream), revision))
        git = self.host.git

        def failure(repo, *args):
            if args[:2] == ('update-ref', 'refs/heads/offline-export'):
                raise OSError('Cannot write missing offline-export branch')
            return git(repo, *args)

        with patch.object(self.host, 'git', side_effect=failure):
            code, terminal, report = self.invoke('setup', *self.setup_args)
        self.assertEqual(code, 1)
        self.assertIn('STEP 7: GBS export branch and tag ... FAIL', terminal)
        self.assertIn('Cannot write missing offline-export branch', report)
        self.host.identity.assert_not_called()

    def test_each_setup_step_has_a_failure_boundary(self):
        methods = ['tools', 'evidence', 'training', 'snapshot', 'snapshot', 'source',
                   'export_refs', 'identity', 'configure']
        self.stub_setup()
        for index, method in enumerate(methods, 1):
            with self.subTest(step=index):
                operation = getattr(self.host, method)
                operation.side_effect = (['T success', ValueError('broken D')] if index == 5
                                         else ValueError(f'broken {method}'))
                code, terminal, report = self.invoke('setup', *self.setup_args)
                operation.side_effect = None
                self.assertEqual(code, 1)
                self.assertIn(f'STEP {index}:', terminal)
                self.assertIn('... FAIL', terminal)
                self.assertNotIn(f'STEP {index + 1}:', terminal)
                self.assertIn('broken', report)

    def test_repeat_setup_pass_preserves_single_report(self):
        self.stub_setup()
        first, _, _ = self.invoke('setup', *self.setup_args)
        self.host.configure.return_value = 'SKIPPED; verified configuration'
        second, terminal, report = self.invoke('setup', *self.setup_args)
        self.assertEqual((first, second), (0, 0))
        self.assertIn('STEP 9: Refresh and GBS configuration ... PASS (SKIPPED;', terminal)
        self.assertEqual(report.count('Refresh and GBS configuration'), 1)

    def test_configuration_uses_pinned_version_release_and_detects_local_edits(self):
        upstream, revision = self.upstream()
        self.host.source(str(upstream), revision)
        (self.workspace/'source/packaging/llvm.spec').write_text('Name: llvm\nVersion: 22.1.8\nRelease: 3\n')
        opts = host_verify.argument_parser().parse_args(['setup', '--workspace', str(self.workspace), *self.setup_args])
        for project, snapshot in (('T', opts.t_snapshot), ('D', opts.d_snapshot)):
            root = self.host.directory(f'projects/{project}')
            conf = root/'build.conf'
            conf.write_text('Macros:\n:Macros\n')
            host_verify.write_json(root/'snapshot.json', {'project': project, 'snapshot': snapshot,
                                                         'build_conf_sha256': host_verify.digest(conf)})
            include = self.host.directory(root/'sysroots/x86_64/usr/lib/clang/21/include')
            (include/'stddef.h').touch()
        with patch.object(self.host, 'helper', side_effect=lambda script, *args:
                          self.host.execute((sys.executable, '-B', SCRIPTS/script, *args))):
            self.assertEqual(self.host.configure(opts), str(self.workspace/'refresh.json'))
            self.assertIn('SKIPPED', self.host.configure(opts))
        site = host_verify.read(self.workspace/'refresh.json')
        self.assertEqual(site['projects']['T']['native']['pgo-build']['package_nvr'], 'llvm-22.1.8-3')
        pipe = self.workspace/'projects/T/pipeline.json'
        self.assertTrue(host_verify.read(pipe)['paths']['resource_dir'].endswith('/usr/lib/clang/21'))
        pipe.write_text('{}')
        with self.assertRaisesRegex(ValueError, 'receipt or refresh configuration differs'):
            self.host.configure(opts)

    def phase_fixture(self, fail=None):
        self.host.refresh_config = Mock(return_value={})
        self.host.check_inputs = Mock(return_value=['--current', '/fixture'])
        done = {'regenerate_or_requalify': True}
        preflight = {'dry_run': False, 'admission': dict.fromkeys(host_verify.STAGES)}
        plan = {'executes_builds': False, 'stages': [{'stage': name} for name in host_verify.STAGES]}
        self.host.refresh = Mock(side_effect=lambda action, project, *_: (
            self.phase_result(action, project, fail, {'check': done, 'preflight': preflight, 'generate': plan})))

    def phase_result(self, action, project, fail, data):
        if (action, project) == fail:
            raise RuntimeError('pinned digest mismatch')
        return data[action], self.host.logs/f'{project}-{action}.log'

    def test_phase1_pass_runs_all_six_commands(self):
        self.phase_fixture()
        code, terminal, report = self.invoke('dryrun')
        self.assertEqual(code, 0)
        self.assertIn('PHASE1 PASS', terminal)
        self.assertEqual(self.host.refresh.call_count, 6)
        self.assertIn('T generate --dry-run: PASS', report)
        self.assertIn('D generate --dry-run: PASS', report)

    def test_phase1_failure_stops_and_reports_first_step(self):
        self.phase_fixture(fail=('preflight', 'D'))
        code, terminal, report = self.invoke('dryrun')
        self.assertEqual(code, 1)
        self.assertIn('PHASE1 FAIL (D preflight)', terminal)
        self.assertEqual(self.host.refresh.call_count, 5)
        self.assertIn('pinned digest mismatch', report)
        self.assertIn('D generate --dry-run: not run', report)

    def test_run_product_gate_failure_calls_report_and_keeps_verbatim_error(self):
        self.host.refresh_config = Mock(return_value={})
        log = self.host.logs/'G7.log'
        log.write_text('runtime entry\nBOLT_GATE_FAILED: profile stale\nMemory peak: 4.0M\n')
        info = {'events': [{'stage': 'bolt-match', 'status': 'STOP', 'log': str(log)}]}
        self.host.refresh = Mock(side_effect=[({}, log), RuntimeError('command exited 1'), (info, log)])
        code, terminal, report = self.invoke('run', '--project', 'D')
        self.assertEqual(code, 1)
        self.assertIn('RUN FAIL (D bolt-match)', terminal)
        self.assertIn('BOLT_GATE_FAILED: profile stale', report)
        self.assertIn('G7 bolt-match | STOP', report)
        self.assertIn('~4194304 (4.0M)', report)
        self.host.refresh.assert_called_with('report', 'D')

    def test_run_success_requires_all_stage_receipts(self):
        self.host.refresh_config = Mock(return_value={'projects': {'T': {'output': str(self.workspace)}}})
        log = self.host.logs/'driver.log'
        info = {'events': [{'stage': stage, 'status': 'PASS'} for stage in host_verify.STAGES]}
        self.host.refresh = Mock(side_effect=[({}, log), (None, log), (info, log)])
        code, terminal, report = self.invoke('run', '--project', 'T')
        self.assertEqual(code, 0)
        self.assertIn('RUN PASS (T)', terminal)
        self.assertIn('profile generation passed. Qualification is pending.', terminal)
        self.assertIn('G8 write-manifest | PASS', report)

    def test_ninja_budget_reports_actual_value_or_missing(self):
        def receipt(output, stage, name=None):
            if output.parent.name != 'T':
                return {}
            timing = {'seconds': 49, 'workers': 4, 'ninja_calls': 60}
            if stage == 'pgo-build':
                timing['budget_seconds'] = 300
            return {'PGO_NINJA_TIMING': [timing], 'PGO_NINJA_CHECK': [{'violation_count': 0}]}

        self.host.receipt = receipt
        self.host.data = {}
        self.host.render()
        report = self.host.report.read_text()
        self.assertIn('| T | G4 before build | 49 | 4 | 60 | 300 | 251.000 | 0 |', report)
        self.assertIn('| T | G5 reconfiguration | 49 | 4 | 60 | missing | missing | 0 |', report)

    def test_live_generate_accepts_wait_notice_and_json_in_the_log(self):
        script = self.host.directory(self.host.skill/'scripts')/'refresh.py'
        script.write_text('import sys\nprint("WAIT pgo-build: free disk", file=sys.stderr)\nprint("{}")\n')
        with contextlib.redirect_stdout(io.StringIO()) as terminal:
            result, log = self.host.refresh('generate', 'T', '--show-wait', live=True)
        self.assertIsNone(result)
        self.assertIn('WAIT pgo-build', terminal.getvalue())
        self.assertIn('WAIT pgo-build', log.read_text())

    def test_wait_message_reports_driver_constraints_and_a_recheck_time(self):
        allocation = refresh.admission('pgo-build', 7 * refresh.GIB, 23)
        with contextlib.redirect_stderr(io.StringIO()) as terminal:
            refresh.report_wait('pgo-build', allocation, 8 * refresh.GIB)
        for phrase in ('MemoryMax', 'free disk', 'after the OOM', 'Next check:'):
            self.assertIn(phrase, terminal.getvalue())

    def test_workspace_refuses_outside_paths_and_symlinks(self):
        outside = self.workspace.parent
        with self.assertRaises(ValueError):
            self.host.path(outside)
        (self.workspace/'alias').symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.host.path('alias/file')


if __name__ == '__main__':
    unittest.main()
