import hashlib
import importlib.util
import json
import lzma
import os
from pathlib import Path
import signal
import shutil
import subprocess
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
PACKAGING = Path(os.environ.get('TASK198_PACKAGING', HERE/'product/packaging'))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


h = load('pgo_review_helper', PACKAGING/'clang-bolt-helper.py')
converter = load('pgo_review_converter', PACKAGING/'llvm-static-archives-native.py')


class Scratch(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix='batch2-fixtures-')
        self.addCleanup(self.scratch.cleanup)
        self.path = Path(self.scratch.name)
        self.build = self.path/'build'
        self.build.mkdir()
        self.work = self.build/'pgo-profiles'
        for needed in ('a.c','a.cpp','f.cpp','f.i','f.ii','file','foo.cpp','f.o',
                       'other.o','source.S','source.C','main.cpp','source.cpp',
                       'src.cpp','ok.cpp','runtime.c','generated.c','main.ii',
                       'crtend.c','bolt.cpp','main.o'):
            (self.build/needed).touch()

    def scan_fixture(self, rows, expected):
        from test_driver_gate import PROFILE
        rows = [{**row, 'directory':row.get('directory',str(self.build)),
                 'command':row['command'].replace('-fprofile-instr-use='+str(expected),
                                                  '-fprofile-instr-use='+str(PROFILE))}
                for row in rows]
        return h.scan_pgo_commands(rows, PROFILE)


class ManifestTests(Scratch):
    def setUp(self):
        super().setUp()
        self.manifest = self.path/'manifest.json'
        self.make_manifest()

    def asset(self, project, kind, data):
        source = self.path/f'{project}-clang.{kind}.xz'
        compressed = lzma.compress(data, preset=0)
        source.write_bytes(compressed)
        return {'file':source.name, 'bytes':len(data), 'sha256':hashlib.sha256(data).hexdigest(),
                'xz_bytes':len(compressed), 'xz_sha256':hashlib.sha256(compressed).hexdigest()}

    def make_manifest(self):
        self.doc = {'format':1, 'llvm_version':h.CERTIFIED['llvm_version'],
                    'status':'READY', 'profiles':[]}
        for project in 'TD':
            p = self.asset(project, 'profdata', (project+'-profile').encode())
            self.doc['profiles'] += [
                {'project':project, 'pgo':True, 'bolt':False, 'profdata':p},
                {'project':project, 'pgo':True, 'bolt':True, 'profdata':p,
                 'bolt_profile':self.asset(project, 'fdata', (project+'-fdata').encode())},
            ]
        self.save()

    def save(self):
        self.manifest.write_text(json.dumps(self.doc))

    def prepare(self, project='T', bolt=True, source=None, fdata=None):
        source = self.path/f'{project}-clang.profdata.xz' if source is None else source
        if bolt:
            fdata = self.path/f'{project}-clang.fdata.xz' if fdata is None else fdata
        return h.prepare_pgo(self.manifest, project, self.work, source, fdata)

    def test_select_four_modes_and_digests(self):
        for project in 'TD':
            self.build = self.path/project
            self.build.mkdir()
            self.work = self.build/'pgo-profiles'
            for bolt in (False, True):
                with self.subTest(project=project, bolt=bolt):
                    s = self.prepare(project, bolt)
                    self.assertEqual(s, h.load_pgo_state(self.build, self.manifest, project, bolt))
                    self.assertEqual(s['mode'], 'enabled')
                    self.assertEqual((self.work/'clang.profdata').read_bytes(), (project+'-profile').encode())
                    if bolt:
                        actual = h.profile_identity(self.work/'clang.fdata', s['bolt'])
                        self.assertEqual(actual, {'sha256':s['bolt']['sha256'], 'bytes':s['bolt']['bytes']})
                        self.assertNotEqual(actual['sha256'], h.PROFILE_SHA)
                    else:
                        self.assertFalse((self.work/'clang.fdata').exists())

    def test_missing_project_rows_are_rejected_with_unqualified_other_project(self):
        previous = self.prepare()
        self.doc['status'] = 'UNQUALIFIED'
        self.doc['profiles'] = self.doc['profiles'][:2]
        self.save()
        with self.assertRaisesRegex(h.GateError, 'missing profile mapping'):
            self.prepare('D')
        self.assertEqual(json.loads((self.work/'state.json').read_text()), previous)
        self.assertEqual((self.work/'clang.profdata').read_bytes(), b'T-profile')

    def test_malformed_profiles_cannot_fall_back(self):
        for malformed in ({}, '', None, [0]):
            with self.subTest(malformed=malformed):
                self.doc['profiles'] = malformed
                self.save()
                with self.assertRaisesRegex(h.GateError, 'array|mapping key'):
                    self.prepare('D')

    def test_duplicate_json_and_mapping_keys(self):
        self.doc['profiles'].append(self.doc['profiles'][0])
        self.save()
        with self.assertRaisesRegex(h.GateError, 'duplicate profile mapping'):
            self.prepare()
        self.manifest.write_text('{"profiles":[],"profiles":[]}')
        with self.assertRaisesRegex(h.GateError, 'duplicate'):
            self.prepare()

    def test_present_project_missing_combination_fails(self):
        del self.doc['profiles'][1]
        self.save()
        with self.assertRaisesRegex(h.GateError, 'missing profile mapping'):
            self.prepare()

    def test_missing_asset_fields_have_gate_diagnostic(self):
        del self.doc['profiles'][1]['bolt_profile']
        self.save()
        with self.assertRaisesRegex(h.GateError, 'missing profile mapping fields'):
            self.prepare()
        self.make_manifest()
        del self.doc['profiles'][1]['bolt_profile']['bytes']
        self.save()
        with self.assertRaisesRegex(h.GateError, 'invalid profile size bytes'):
            self.prepare()

    def test_status_must_agree_with_manifest(self):
        for document, row in (('READY','UNQUALIFIED'), ('UNQUALIFIED','READY')):
            with self.subTest(document=document,row=row):
                self.doc['status'] = document
                self.doc['profiles'][1]['status'] = row
                self.save()
                with self.assertRaisesRegex(h.GateError, 'profile row status differs from manifest'):
                    self.prepare()
        self.doc['status'] = 'READY'
        self.doc['profiles'][1]['status'] = 'READY'
        self.save()
        self.assertEqual(self.prepare()['mode'], 'enabled')
        self.doc['profiles'][1]['status'] = 'PLACEHOLDER'
        self.save()
        with self.assertRaisesRegex(h.GateError, 'invalid profile row status'):
            self.prepare()

    def test_t_and_d_cannot_exchange_assets(self):
        for project, foreign in (('T', 'D'), ('D', 'T')):
            for kind in ('profdata', 'fdata'):
                with self.subTest(project=project, kind=kind):
                    original = self.path/f'{project}-clang.{kind}.xz'
                    other = self.path/f'{foreign}-clang.{kind}.xz'
                    forged = self.path/'foreign'/original.name
                    forged.parent.mkdir(exist_ok=True)
                    forged.write_bytes(other.read_bytes())
                    key = 'source' if kind == 'profdata' else 'fdata'
                    for path in (other, forged):
                        with self.assertRaisesRegex(h.GateError, 'compressed profile identity mismatch'):
                            self.prepare(project, **{key:path})
        self.assertFalse(self.work.exists())

    def test_placeholder_anywhere_including_block_boundary(self):
        for offset in (0, 1024*1024-4, 2*1024*1024):
            with self.subTest(offset=offset):
                self.doc['profiles'][1]['profdata'] = self.asset('T', 'profdata', b'x'*offset+b'PLACEHOLDER')
                self.save()
                with self.assertRaisesRegex(h.GateError, 'placeholder profile payload'):
                    self.prepare()

    def test_bad_expanded_hash_or_size_leaves_no_state(self):
        for key, value, message in (('sha256', '0'*64, 'uncompressed profile identity'),
                                    ('bytes', 1, 'profile exceeds declared size')):
            with self.subTest(key=key):
                self.make_manifest()
                self.doc['profiles'][1]['profdata'][key] = value
                self.save()
                with self.assertRaisesRegex(h.GateError, message):
                    self.prepare()
                self.assertFalse(self.work.exists())

    def test_bad_second_asset_or_state_write_preserves_valid_pair(self):
        first = self.prepare('T')
        with self.assertRaisesRegex(h.GateError, 'compressed profile identity'):
            self.prepare('T', fdata=self.path/'D-clang.fdata.xz')
        with patch.object(h, 'save', side_effect=OSError('fixture write failure')):
            with self.assertRaisesRegex(OSError, 'fixture write failure'):
                self.prepare('T')
        self.assertEqual(h.load_pgo_state(self.build, self.manifest, 'T', True), first)
        self.assertEqual(self.prepare('T')['project'], 'T')
        self.assertFalse(list(self.build.glob('.pgo-stage-*')))

    def test_foreign_ambient_state_does_not_select_profile(self):
        with patch.dict(os.environ, {'TIZEN_PGO_STATE':str(self.path/'missing.json')}):
            self.assertEqual(self.prepare()['project'], 'T')
            with patch.object(h, 'PROFILE_SHA', hashlib.sha256(b'legacy').hexdigest()):
                identity = h.profile_identity(self.prepare_path(b'legacy'))
            self.assertEqual(identity['sha256'], hashlib.sha256(b'legacy').hexdigest())

    def prepare_path(self, data):
        path = self.path/'baseline.fdata'
        path.write_bytes(data)
        return path

    def test_missing_conflicting_or_foreign_state_fails(self):
        with self.assertRaisesRegex(h.GateError, 'missing PGO state'):
            h.load_pgo_state(self.build, self.manifest, 'T', True)
        self.prepare()
        with self.assertRaisesRegex(h.GateError, 'does not match'):
            h.load_pgo_state(self.build, self.manifest, 'D', True)
        (self.work/'no-project-profile').touch()
        with self.assertRaisesRegex(h.GateError, 'conflicting legacy'):
            h.load_pgo_state(self.build, self.manifest, 'T', True)

    def test_cleanup_then_reconfigure(self):
        self.prepare()
        cache = self.build/'CMakeCache.txt'
        cache.write_text('KEEP:STRING=ok\nLLVM_PROFDATA_FILE:FILEPATH=/profile\n'
                         'TIZEN_PGO_EXCLUDE_RUNTIMES:BOOL=ON\n')
        h.clean_pgo_outputs(self.build)
        self.assertEqual(cache.read_text(), 'KEEP:STRING=ok\n')
        self.assertFalse((self.work/'clang.profdata').exists())
        self.assertFalse((self.work/'clang.fdata').exists())
        self.assertEqual(self.prepare()['mode'], 'enabled')


class GraphTests(Scratch):
    opt = '-fprofile-instr-use=/fixture'
    runtime_rule = {'command':'clang -c a.c -o compiler-rt/a.o', 'output':'compiler-rt/a.o',
                    'rule':'C_COMPILER__runtime'}
    main_rule = {'command':'clang -fprofile-instr-use=/fixture -c a.cpp -o a.o',
                 'output':'a.o', 'rule':'CXX_COMPILER__main'}

    def scan(self, command, rule='CXX_COMPILER__other', **fields):
        return self.scan_fixture([self.main_rule, self.runtime_rule,
                                    {'command':command, 'rule':rule, **fields}], '/fixture')

    def test_missing_compile_cannot_borrow_from_echo_or_link(self):
        for tail in ('echo '+self.opt, f'clang other.o {self.opt} {self.opt} -o x'):
            with self.subTest(tail=tail):
                r = self.scan('clang -c foo.cpp -o foo.o && '+tail)
                self.assertEqual(r['profile_use'], 1)
                self.assertEqual(r['violation_count'], 1)
                self.assertIn('main compile', r['violations'][0]['reason'])

    def test_preprocessed_inputs_and_explicit_language_need_profile(self):
        for argv in ('f.ii', 'f.i', '-x c++ file', '-x c file'):
            with self.subTest(argv=argv):
                self.assertEqual(self.scan(f'clang -c {argv} -o x.o')['violation_count'], 1)
                self.assertEqual(self.scan(f'clang {self.opt} -c {argv} -o x.o')['violation_count'], 0)

    def test_main_compile_one_correct_flag_only(self):
        for flags in ('', '-fprofile-instr-use=/wrong', f'{self.opt} {self.opt}', f'{self.opt} --coverage', f'-Xclang {self.opt}'):
            with self.subTest(flags=flags):
                self.assertEqual(self.scan(f'clang {flags} -c f.cpp -o f.o')['violation_count'], 1)

    def test_link_duplicate_allowed_with_correct_path(self):
        self.assertEqual(self.scan(f'clang {self.opt} {self.opt} f.o -o f', rule='')['violation_count'], 0)
        self.assertEqual(self.scan(f'clang {self.opt} -fprofile-instr-use=/wrong f.o -o f', rule='')['violation_count'], 1)

    def test_runtime_boundary_is_explicit(self):
        for output in ('runtimes/a.o', 'compiler-rt/a.o', 'openmp/a.o', 'offload/a.o',
                       'lib64/clang/22/lib/linux/a.o', 'clang_rt.crtbegin.o',
                       'clang_rt.crtend.o', 'libclang_rt.profile-x86_64.a'):
            with self.subTest(output=output):
                self.assertEqual(self.scan('clang --coverage -c a.c -o '+output)['violation_count'], 1)
                self.assertEqual(self.scan('clang -fcoverage-mapping -c a.c -o '+output)['violation_count'], 1)
                self.assertEqual(self.scan('clang -c a.c -o '+output)['violation_count'], 0)
        self.assertEqual(self.scan('clang -c a.c -o clang-tidy/openmp/a.o')['violation_count'], 1)

    def test_unknown_compiler_and_unexpanded_response_are_violations(self):
        for cmd in ('mystery -c x.cpp -o x.o', 'clang @x.rsp -o x.o'):
            self.assertGreater(self.scan(cmd)['violation_count'], 0)

    def test_missing_compdb_rule_fails(self):
        replies = (json.dumps([{'command': 'clang -c x.c -o x.o', 'output': 'x.o'}]),
                   'y.o: CXX_COMPILER__y\n')

        def command(argv, log, deadline, cwd):
            log.write_text(next(replies_iter))
            return log

        replies_iter = iter(replies)
        with patch.object(h, 'pgo_tool', side_effect=command):
            with self.assertRaisesRegex(h.GateError, 'missing Ninja compiler edge'):
                h.ninja_graph(self.build, self.path, time.monotonic()+5)

    def test_supervisor_propagates_exit_and_retains_output(self):
        log = self.path/'tool.log'
        previous = signal.signal(signal.SIGCHLD, signal.SIG_IGN)
        try:
            with self.assertRaises(h.GateError):
                h.pgo_tool(['/bin/sh', '-c', 'printf failure; exit 17'], log, time.monotonic()+8)
        finally:
            signal.signal(signal.SIGCHLD, previous)
        self.assertIn('failure', log.read_text())

    def test_expired_deadline_and_cancellation(self):
        with self.assertRaisesRegex(h.GateError, 'deadline exceeded'):
            h.pgo_tool(['/usr/bin/true'], self.path/'log', time.monotonic()-1)
        with patch.object(h, 'check_cancel', side_effect=h.GateError('fixture cancelled')):
            with self.assertRaisesRegex(h.GateError, 'fixture cancelled'):
                h.pgo_tool(['/usr/bin/true'], self.path/'log', time.monotonic()+8)


class PayloadTests(Scratch):
    def setUp(self):
        super().setUp()
        self.root = self.path/'root'
        self.bin = self.root/'usr/bin'
        self.bin.mkdir(parents=True)
        self.nested = self.root/'usr/lib64/clang/22/lib/linux'
        self.nested.mkdir(parents=True)
        self.good = self.path/'good.c'
        self.good.write_text('int main(void) { return 0; }\n')
        self.bad = self.path/'profile.c'
        self.bad.write_text('int __llvm_profile_fixture;\n')
        self.command('cc', self.good, '-o', self.bin/'clang-22')
        self.command('cc', '-fPIC', '-shared', self.good, '-o', self.nested/'libclean.so')
        self.command('cc', '-c', self.good, '-o', self.path/'good.o')
        self.command('cc', '-fPIC', '-c', self.bad, '-o', self.path/'profile.o')
        self.command('ar', 'rcs', self.nested/'ordinary.fixture', self.path/'good.o')
        approved = HERE.parent/'task198/verify/installed-fixture/usr/lib64/clang/22/lib/linux/libclang_rt.profile-x86_64.a'
        shutil.copy2(approved,self.nested/approved.name)
        self.inventory = self.build/'inventory.json'
        self.record()
        env = patch.dict(os.environ, {'RPM_BUILD_ROOT': str(self.root)+'/.'})
        env.start()
        self.addCleanup(env.stop)

    def command(self, tool, *args):
        subprocess.run([f'/usr/bin/{tool}', *args], check=True, capture_output=True, timeout=20)

    def record(self):
        self.inventory.write_text(json.dumps(h.pgo_payload(self.root)))

    def audit(self):
        return h.pgo_runtime_dependencies(self.root, {'build':str(self.build)}, self.inventory)

    def test_provider_and_archive_magic_are_audited(self):
        result = self.audit()
        self.assertEqual(result['archives'], 2)
        self.assertEqual(result['archive_members'], 1+len(h.PGO_PROVIDER_MEMBERS))
        self.assertFalse(result['findings'])

    def test_instrumented_nested_archive_and_object_rejected(self):
        self.command('ar', 'rcs', self.nested/'other.a', self.path/'profile.o')
        (self.nested/'runtime.o').write_bytes((self.path/'profile.o').read_bytes())
        self.record()
        with self.assertRaisesRegex(h.GateError, 'runtime dependency gate failed'):
            self.audit()

    def test_wrong_root_missing_env_and_empty_inventory(self):
        with self.assertRaisesRegex(h.GateError, 'RPM_BUILD_ROOT mismatch'):
            h.pgo_buildroot(self.root/'usr')
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(h.GateError, 'RPM_BUILD_ROOT is required'):
                h.pgo_buildroot(self.root)
        with self.assertRaisesRegex(h.GateError, 'incomplete or empty'):
            h.pgo_payload(self.path)

    def test_inventory_mismatch_and_traversal_error_fail(self):
        (self.nested/'ordinary.fixture').unlink()
        with self.assertRaisesRegex(h.GateError, 'inventory differs'):
            self.audit()

        def walk(root, *, followlinks, onerror):
            onerror(PermissionError('fixture unreadable'))

        with patch.object(h.os, 'walk', side_effect=walk):
            with self.assertRaisesRegex(PermissionError, 'fixture unreadable'):
                h.pgo_payload(self.root)

    def test_profile_needed_is_rejected_even_for_provider(self):
        log = self.path/'readelf.txt'
        log.write_text('File: member.o\nELF Header:\n (NEEDED) Shared library: [libclang_rt.profile.so]\n')
        self.assertTrue(h.check_runtime_path(
            'usr/lib64/clang/22/lib/linux/libclang_rt.profile-x86_64.a', 'archive', log, 1))

    def test_truncated_tool_output_fails_closed(self):
        log = self.path/'readelf.log'
        log.write_text('File: member.o\n')
        with self.assertRaisesRegex(h.GateError, 'could not inspect complete ELF payload'):
            h.check_runtime_path('a.a', 'archive', log, 1)


class ConverterTests(unittest.TestCase):
    def test_only_confirmed_oom_exit_or_abort_can_be_deferred(self):
        banner = 'LLVM ERROR: out of memory\n'
        for code, status, diagnostic, allowed in [
            (os.CLD_EXITED, 1, banner, True),
            (os.CLD_EXITED, 1, 'malloc: Cannot allocate memory\n', True),
            (os.CLD_EXITED, 1, 'syntax error\n', False),
            (os.CLD_EXITED, 0, banner, False),
            (os.CLD_DUMPED, signal.SIGABRT, banner, True),
            (os.CLD_KILLED, signal.SIGABRT, banner, True),
            (os.CLD_DUMPED, signal.SIGABRT, 'allocation: ENOMEM\n', False),
            (os.CLD_DUMPED, signal.SIGABRT, '', False),
            (os.CLD_KILLED, signal.SIGKILL, banner, False),
        ]:
            with self.subTest(code=code, status=status, diagnostic=diagnostic):
                self.assertEqual(converter.archive_memory_exit(SimpleNamespace(si_code=code, si_status=status),
                                                               diagnostic), allowed)


if __name__ == '__main__':
    unittest.main()
