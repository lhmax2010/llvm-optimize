from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL/'scripts'))
import manifest
import pgo_pair
import refresh


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.rows = pgo_pair.read(SKILL/'references/training-set.json')
        self.warning = 'LLVM Profile Warning: Running out of static counters'

    def fixture(self, project, warn_label=None):
        root = self.root/project
        cfg = pgo_pair.read(SKILL/'config.example.json')
        cfg['project'] = project
        cfg['paths']['pgo_build'] = str(root/'pgo-build')
        cfg['paths']['pgo_root'] = str(root/'g4-root')
        cfg['resources']['lock_path'] = str(self.root/f'{project}-worker.lock')
        pipeline = refresh.RefreshPipeline(cfg, root, self.rows, {
            'native': {'instrumented-build': {}, 'pgo-build': {}}
        }, self.root)
        calls = []

        def run(attempt, label, action):
            calls.append(label)
            log = attempt/(label+'.txt')
            log.write_text((self.warning if label == warn_label else 'command succeeded')+'\n')
            if label == 'build-0':
                (attempt/'preflight-rpm.log').write_text('success')
            else:
                work = Path(action['cwd'])
                (work/'sample.profraw').write_bytes(b'fixture profile')
                (work/'input.o').write_bytes(b'fixture object')
            return log

        pipeline.run = run
        pipeline.admit = Mock(return_value=True)
        pipeline.verify_inputs = Mock()
        pipeline.watchdog = Mock()
        pipeline.source_identity = Mock(return_value={})
        pipeline.approved = {'jobs': 2, 'thinlto_jobs': 2, 'link_jobs': 1}
        pipeline.record_tools = Mock(return_value={})
        for name in ('instrumented_clang', 'llvm_profdata'):
            tool = root/'g1-build'/'bin'/name
            tool.parent.mkdir(parents=True, exist_ok=True)
            tool.write_bytes(name.encode())
            pipeline.tools[name] = tool
        directory = tool.parent.parent
        pipeline.fixture_compile = [{'directory': str(directory), 'file': 'demo.cpp', 'output': 'demo.o',
                                     'command': 'clang++ -march=nehalem -O3 -flto=thin -c demo.cpp -o demo.o'}]
        with gzip.open(directory/refresh.profile_flags.PREVIEW, 'wt') as stream:
            json.dump({'rows': pipeline.fixture_compile, 'rpm_optflags': '-march=nehalem',
                       'expanded_cmake_argv': ['cmake', '-DLLVM_ENABLE_LTO=Thin']}, stream)
        pipeline.custom = Mock(return_value=[{}])
        return pipeline, calls

    def execute(self, pipeline, stages):
        with patch.object(refresh, 'verify_sysroots'), patch.object(refresh.build_jobs, 'require_rpm_log'), \
                patch.object(refresh.profile_flags, 'ninja_rows', return_value=pipeline.fixture_compile), \
                patch('builtins.print'):
            pipeline.execute(stages, True)

    def test_g1_documents_warning_but_allows_g2(self):
        pipeline, calls = self.fixture('T', 'build-0')
        self.execute(pipeline, list(refresh.STAGES[:2]))
        passed = pgo_pair.read(pipeline.root/'instrumented-build.done.json')
        audit = pgo_pair.read(Path(passed['attempt'])/'g1-static-counters.json')
        self.assertEqual(audit['count'], 1)
        self.assertEqual(audit['warnings'][0]['text'], self.warning)
        self.assertTrue(pipeline.checkpoint('ir-train'))
        self.assertIn('ir-22', calls)

    def test_g2_smoke_hit_stops_before_training(self):
        pipeline, calls = self.fixture('T', 'single-input-smoke')
        with self.assertRaisesRegex(RuntimeError, pgo_pair.COUNTER_RECOVERY.split('.')[0]):
            self.execute(pipeline, list(refresh.STAGES[:3]))
        failure, = pipeline.root.glob('ir-train-*/static-counter-failure.json')
        self.assertEqual(pgo_pair.read(failure)['input_number'], 0)
        self.assertEqual(pgo_pair.read(failure)['text'], self.warning)
        self.assertEqual(calls, ['build-0', 'single-input-smoke'])
        self.assertFalse(pipeline.checkpoint('ir-train'))
        self.assertFalse(pipeline.checkpoint('merge-profdata'))

    def test_g1_flag_difference_prevents_g2(self):
        pipeline, calls = self.fixture('T')
        pipeline.fixture_compile[0]['command'] = pipeline.fixture_compile[0]['command'].replace(' -march=nehalem', '')
        with self.assertRaisesRegex(RuntimeError, 'G1 and G4 compile options differ'):
            self.execute(pipeline, list(refresh.STAGES[:2]))
        self.assertFalse(pipeline.checkpoint('instrumented-build'))
        self.assertEqual(calls, ['build-0'])

    def test_g2_training_hit_records_prior_artifacts_and_stops_merge(self):
        pipeline, calls = self.fixture('D', 'ir-01')
        with self.assertRaisesRegex(RuntimeError, 'repeat training'):
            self.execute(pipeline, list(refresh.STAGES[:3]))
        failure, = pipeline.root.glob('ir-train-*/static-counter-failure.json')
        doc = pgo_pair.read(failure)
        self.assertEqual(doc['input_number'], 2)
        self.assertEqual(doc['input_name'], self.rows[1]['name'])
        self.assertTrue(any('/ir/00/' in row['path'] and row['sha256'] == hashlib.sha256(b'fixture profile').hexdigest()
                            for row in doc['artifacts']))
        self.assertNotIn('ir-02', calls)
        self.assertNotIn('merge', calls)
        self.assertFalse(pipeline.checkpoint('ir-train'))

    def test_g2_clean_projects_capture_23_profiles_and_separate_smoke(self):
        for project in ('T', 'D'):
            with self.subTest(project=project):
                pipeline, calls = self.fixture(project)
                self.execute(pipeline, list(refresh.STAGES[:2]))
                checkpoint = pgo_pair.read(pipeline.root/'ir-train.done.json')
                records = [row for row in checkpoint['artifacts'] if row['path'].endswith('.profraw')]
                self.assertEqual(len(records), 23)
                self.assertFalse(any('/smoke/' in row['path'] for row in records))
                audit = pgo_pair.read(Path(checkpoint['attempt'])/'g2-static-counters.json')
                self.assertEqual(audit['count'], 0)
                self.assertEqual(len(audit['logs']), 24)
                self.assertIn('ir-22', calls)

    def test_g4_checkpoint_retains_compiler_and_log_and_rejects_replaced_binary(self):
        pipeline, _ = self.fixture('T')
        attempt = self.root/'g4-attempt'
        attempt.mkdir()
        compiler = Path(pipeline.paths['pgo_build'])/'bin/clang-22'
        compiler.parent.mkdir(parents=True)
        compiler.write_bytes(b'fixture executable')
        with patch.object(refresh, 'product_gate_receipt', return_value={}), \
                patch.object(refresh.build_jobs, 'require_rpm_log'):
            output = pipeline.stage('pgo-build', attempt)
        log = attempt/'build-0.txt'
        self.assertIn(log, output)
        self.assertIn(compiler, output)
        handoff = pgo_pair.read(attempt/'g4-handoff.json')
        self.assertEqual(handoff['log']['sha256'], manifest.file_identity(log)['sha256'])
        self.assertEqual(handoff['compiler']['sha256'], manifest.file_identity(compiler)['sha256'])
        pgo_pair.save(pipeline.root/'pgo-build.done.json', {
            'stage':'pgo-build', 'identity':pipeline.state_digest,
            'artifacts':[{'path':str(path), **manifest.file_identity(path)} for path in output],
        })
        self.assertTrue(pipeline.checkpoint('pgo-build'))
        compiler.write_bytes(b'replacement executable')
        with self.assertRaisesRegex(RuntimeError, 'checkpoint artifact changed'):
            pipeline.checkpoint('pgo-build')

    def test_legacy_g2_checkpoint_cannot_bypass_new_gate(self):
        pipeline, _ = self.fixture('T')
        pipeline.root.mkdir(exist_ok=True)
        raw = pipeline.root/'sample.profraw'
        raw.write_bytes(b'legacy profraw')
        pgo_pair.save(pipeline.root/'ir-train.done.json', {
            'stage': 'ir-train', 'identity': pipeline.state_digest,
            'artifacts': [{'path': str(raw), **manifest.file_identity(raw)}],
        })
        with self.assertRaisesRegex(RuntimeError, 'predates required artifact evidence'):
            pipeline.checkpoint('ir-train')

    def test_training_target_parameter_and_order_trigger_refresh(self):
        extra = {'ir': ['-fintegrated-cc1'], 'bolt': []}
        prior = dict.fromkeys(refresh.REGEN_KEYS, 'same')
        prior['training_sha256'] = refresh.training_identity(self.rows, extra)
        for case in ('target', 'argv', 'order'):
            with self.subTest(case=case):
                rows = deepcopy(self.rows)
                if case == 'target':
                    rows[0]['target'] = 'aarch64-tizen-linux-gnu'
                elif case == 'argv':
                    rows[0]['compiler_args'][-1] = '-O3'
                else:
                    rows[0], rows[1] = rows[1], rows[0]
                current = {**prior, 'training_sha256': refresh.training_identity(rows, extra)}
                self.assertEqual(refresh.changes(prior, current, []), ['changed:training_sha256'])

    def test_snapshot_toolchain_evr_detects_version_changes_and_checks_metadata(self):
        def make_receipt(version):
            primary = self.root/'primary.xml.gz'
            xml = f'''<metadata xmlns="http://linux.duke.edu/metadata/common">
            <package><name>clang</name><arch>x86_64</arch><version epoch="0" ver="{version}" rel="2"/></package>
            <package><name>binutils</name><arch>x86_64</arch><version epoch="0" ver="2.41" rel="1"/></package>
            </metadata>'''
            primary.write_bytes(gzip.compress(xml.encode(), mtime=0))
            (self.root/'snapshot.json').write_text(json.dumps({
                'project':'T', 'snapshot':'fixed', 'primary':manifest.file_identity(primary)}))
        self.assertEqual(refresh.snapshot_toolchain(self.root, 'T', 'fixed')['source'], 'pinned-snapshot')
        make_receipt('22.1.8')
        before = refresh.snapshot_toolchain(self.root, 'T', 'fixed')
        self.assertEqual(before['source'], 'snapshot-rpm-evr')
        make_receipt('22.1.9')
        after = refresh.snapshot_toolchain(self.root, 'T', 'fixed')
        prior = dict.fromkeys(refresh.REGEN_KEYS, 'same')
        self.assertEqual(refresh.changes({**prior, 'toolchain_identity':before},
                                         {**prior, 'toolchain_identity':after}, []),
                         ['changed:toolchain_identity'])
        (self.root/'primary.xml.gz').write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError, 'does not match'):
            refresh.snapshot_toolchain(self.root, 'T', 'fixed')
