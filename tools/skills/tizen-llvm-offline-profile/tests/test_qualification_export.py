import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL/'scripts'))
import qualification_export
import manifest


class QualificationExportTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.index = self.root/'index.json'
        self.output = self.root/'report.md'
        doc = {'format': 1, 'llvm_version': '22.1.8', 'profiles': []}
        for p in ('T', 'D'):
            stem = self.root/p
            stem.mkdir()
            pg, bolt = stem/'clang.profdata', stem/'clang.fdata'
            pg.write_bytes((p+' profile').encode())
            bolt.write_bytes((p+' bolt').encode())
            doc['profiles'].extend(manifest.generate(stem, p, doc['llvm_version'], pg, bolt)['profiles'])
        self.release = self.root/'manifest.json'
        self.release.write_text(json.dumps(doc))
        self.data = {'manifest': self.release.name}

    def generate(self):
        self.index.write_text(json.dumps(self.data))
        qualification_export.export(self.index, self.output)

    def test_export_cli_is_byte_deterministic_and_ignores_unlisted_fields(self):
        self.data['ignored'] = 'GitHub Claude /srv/internal/path'
        self.index.write_text(json.dumps(self.data))
        argv = [sys.executable, '-B', str(SKILL/'scripts/refresh.py'), 'export',
                '--evidence', str(self.index), '--output', str(self.output)]
        subprocess.run(argv, check=True)
        first = self.output.read_bytes()
        subprocess.run(argv, check=True)
        self.assertEqual(first, self.output.read_bytes())
        self.assertIn(b'| D | G8 | pending |', first)
        self.assertNotIn(b'internal', first)

    def test_base_dev_compiler_identity_and_paired_cpu_rows(self):
        manifest_path = self.root/'compiler.json'
        manifest_path.write_text(json.dumps({'variants': {
            'B0': {'clang_bytes': 101, 'clang_sha256': 'a'*64, 'bolt_sections': []},
            'B1': {'clang_bytes': 102, 'clang_sha256': 'b'*64, 'bolt_sections': ['.bolt.org.text']},
            'B3': {'clang_bytes': 103, 'clang_sha256': 'c'*64, 'bolt_sections': ['.bolt.org.text']},
        }}))
        values = {'groups': {'all': {'tus': 30, 'ratio': .9, 'ci': [.88, .92]}}}
        (self.root/'paired.json').write_text(json.dumps({'rounds': 5, 'pairs': {
            'B3/B0': values, 'B3/B1': values,
        }}))
        self.data['benchmarks'] = {'D': {'compiler_manifest': manifest_path.name,
                                         'variant_names': ['B0','B1','B3'], 'controlled': False,
                                         'single': 'paired.json'}}
        self.generate()
        text = self.output.read_text()
        self.assertIn('| PGO+BOLT | 103 | ' + 'c'*64 + ' | yes |', text)
        self.assertIn('| Single-thread | 30 | 5 | 0.9000 [0.8800, 0.9200]', text)
        self.assertIn('Measured under uncontrolled conditions.', text)

    def test_cross_project_profile_in_stage_fails_and_keeps_existing_export(self):
        self.generate()
        previous = self.output.read_bytes()
        stage = self.root/'D'/'clang.profdata'
        record = {'path': str(stage), **manifest.file_identity(stage)}
        (self.root/'g3.json').write_text(json.dumps(record))
        self.data['projects'] = {'T': {'stages': {'G3': 'g3.json'}}}
        with self.assertRaisesRegex(ValueError, 'does not match the release manifest'):
            self.generate()
        self.assertEqual(self.output.read_bytes(), previous)

    def test_receipt_hash_checked(self):
        (self.root/'g1.json').write_text('{"step":"G1"}')
        self.data['projects'] = {'T': {'stages': {'G1': {'path': 'g1.json', 'sha256': '0'*64}}}}
        with self.assertRaisesRegex(ValueError, 'receipt SHA256'):
            self.generate()

    def test_named_but_unavailable_receipt_is_pending(self):
        self.data['projects'] = {'T': {'stages': {'G1': 'g1-not-yet-available.json'}}}
        self.generate()
        self.assertIn('| T | G1 | pending | pending | pending |', self.output.read_text())

    def test_outward_text_blocks_rendered_forbidden_words_before_write(self):
        doc = json.loads(self.release.read_text())
        for version in ('22.1.8-GitHub', '22.1.8-sandbox', '22.1.8-task123',
                        '22.1.8-Claude', '22.1.8-Codex', '22.1.8-Kimi', '22.1.8-AI', '22.1.8-lhmax'):
            with self.subTest(version=version):
                self.release.write_text(json.dumps({**doc, 'llvm_version': version}))
                with self.assertRaisesRegex(ValueError, 'Forbidden text'):
                    self.generate()
                self.assertFalse(self.output.exists())
        self.assertTrue(qualification_export.FORBIDDEN.search('Path: `/srv/build/internal`'))

    def test_outputs_never_overwrite_input(self):
        self.index.write_text(json.dumps(self.data))
        before = self.release.read_bytes()
        with self.assertRaisesRegex(ValueError, 'overwrite input'):
            qualification_export.export(self.index, self.release)
        self.assertEqual(self.release.read_bytes(), before)

    def test_primary_benchmark_renders_paired_ratios_and_separate_round_totals(self):
        pairs = {name: {'groups': {'all': {'tus': 30, 'ratio': v, 'ci': [v-.01,v+.01]}}}
                 for name, v in (('V3/V0', .8037), ('V3/V1', .9610))}
        (self.root/'paired.json').write_text(json.dumps({'rounds': 5, 'pairs': pairs}))
        cpu = {name: {'total': {'median': v}} for name, v in (('V0',72.4), ('V1',62.2), ('V3',59.6))}
        (self.root/'totals.json').write_text(json.dumps({'single': {'cpu': cpu, 'formal_pairs': {'IDENTICAL': 900}}}))
        self.data['benchmarks'] = {'T': {'single': 'paired.json', 'totals': 'totals.json'}}
        self.generate()
        text = self.output.read_text()
        self.assertIn('0.8037 [0.7937, 0.8137] | 0.9610 [0.9510, 0.9710]', text)
        self.assertIn('72.400 / 62.200 / 59.600', text)
        self.assertIn('900 identical, 0 other', text)
