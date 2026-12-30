import contextlib
import gzip
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import bolt_stale_gate as gate
import header_precheck as pre
import libstdcxx_headers as headers
import manifest
import pgo_pair
import refresh


class Freeze(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def metadata(self, version='14'):
        xml = '<metadata xmlns="http://linux.duke.edu/metadata/common">'
        for name in ('gcc', 'binutils', 'libstdc++-devel'):
            ver = version if name == 'libstdc++-devel' else '1'
            xml += (f'<package><name>{name}</name><arch>x86_64</arch>'
                    f'<version epoch="0" ver="{ver}" rel="5"/></package>')
        primary = self.root/'primary.xml.gz'
        primary.write_bytes(gzip.compress((xml+'</metadata>').encode()))
        (self.root/'snapshot.json').write_text(json.dumps(
            dict(snapshot='fixed',project='T',primary=manifest.file_identity(primary))))

    def tree(self):
        inc = self.root/'sysroots/x86_64/usr/lib64/gcc/triple/14/include/c++'
        (inc/'bits').mkdir(parents=True)
        (inc/'vector').write_text('vector')
        (inc/'bits/stl_vector.h').write_text('a')
        return inc

    def test_devel_nvr(self):
        self.tree()
        self.metadata()
        a = refresh.snapshot_toolchain(self.root,'T','fixed')
        self.assertEqual(a['libstdc++-devel']['nvr'],'libstdc++-devel-14-5')
        self.metadata('15')
        b = refresh.snapshot_toolchain(self.root,'T','fixed')
        self.assertNotEqual(a['packages'],b['packages'])

    def test_same_nvr_changed_bytes(self):
        inc = self.tree()
        self.metadata()
        def ident():
            return refresh.snapshot_toolchain(self.root,'T','fixed')['libstdc++-devel']
        a = ident()
        (inc/'bits/stl_vector.h').write_text('b')
        self.assertNotEqual(a['headers_sha256'], ident()['headers_sha256'])

    def test_missing_devel_tree(self):
        self.metadata()
        with self.assertRaises((ValueError,FileNotFoundError)):
            refresh.snapshot_toolchain(self.root,'T','fixed')

    def test_header_rename_changes_hash(self):
        inc = self.tree()
        (inc/'one').touch()
        a = headers.header_identity(inc)
        (inc/'one').rename(inc/'two')
        self.assertNotEqual(a,headers.header_identity(inc))

    def test_wrong_header_symlink(self):
        inc = self.tree()
        (inc/'outside').symlink_to(__file__)
        with self.assertRaises(ValueError):
            headers.header_identity(inc)

    def test_coverage_and_full_D(self):
        r = pre.compare({'a':{'x':'a','y':'q'}},{'a':{'x':'b','y':'q','z':'z'}},
                        {('a','x'):6,('a','y'):94},200,.05)
        self.assertEqual((r['changed_functions'],r['unpaired_functions']), (1,1))
        self.assertEqual((r['changed_share_comparable'],r['changed_share_full_D']), (.06,.03))
        self.assertEqual(r['recommendation'],'REFRESH')

    def test_exact_threshold(self):
        r = pre.compare({'a':{'x':'a','y':'q'}},{'a':{'x':'b','y':'q'}},
                        {('a','x'):5,('a','y'):95},200,.05)
        self.assertNotEqual(r['recommendation'],'REFRESH')

    def test_no_coverage(self):
        with self.assertRaises(ValueError):
            pre.compare({'a':{'x':'a'}},{'a':{'x':'b'}},{},100,.05)

    def test_missing_tu(self):
        with self.assertRaises(ValueError):
            pre.compare({'a':{'x':'a'}},{},{},100,.05)

    def run_failure(self, exit_failure):
        pipeline = Mock()
        pipeline.root = self.root
        tool = self.root/'bolt'
        tool.touch()
        pipeline.tools = {'llvm_bolt':tool}
        (self.root/'bolt-tools.json').write_text(json.dumps({'llvm_bolt':manifest.file_identity(tool)}))
        pipeline.rewrite.return_value = {'argv':['bolt','-stale-threshold=5','-report-stale','-o',str(self.root/'out')]}
        log = self.root/'rewrite.txt'
        log.write_text(gate.STALE_HEADER+'\n'+''.join(f'  func{i}\n' for i in range(230))+
                       'BOLT-INFO: 1000 out of 2000 functions in the binary (50%) have non-empty execution profile\n'
                       'BOLT-ERROR: 230 (23%) functions have invalid (possibly stale) profile.\n')
        gate.limit_report(log)
        self.assertNotIn('func200',log.read_text())
        if exit_failure:
            pipeline.run.side_effect = RuntimeError('nonzero')
        pipeline.run.return_value = log
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises((gate.GateError,RuntimeError)):
            pgo_pair.Pipeline.stage(pipeline,'bolt-match',self.root)
        self.assertIn('N=1000 S=230 U=0 R=0.23 S/N=0.23',out.getvalue())
        self.assertEqual(out.getvalue().count('  func'),200)
        self.assertEqual((self.root/'bolt-failure.log').read_text(),out.getvalue())
        self.assertFalse((self.root/'bolt-match.json').exists())

    def test_nonzero_bolt(self):
        self.run_failure(True)

    def test_zero_exit_gate_failure(self):
        self.run_failure(False)

    def test_no_fabricated_counts(self):
        p = self.root/'rewrite.txt'
        p.write_text('aborted\n')
        self.assertIn('N=UNKNOWN',gate.failure_report(p))

    def test_rewrite_records_stale(self):
        fake = Mock()
        fake.root = self.root
        fake.tool.side_effect = lambda *x:x
        fake.action.side_effect = lambda x:x
        argv = pgo_pair.Pipeline.rewrite(fake)
        self.assertEqual(argv.count('-report-stale'),1)
        self.assertIn('-stale-threshold=5',argv)
