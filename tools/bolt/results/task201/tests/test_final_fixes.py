import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import unittest
from unittest.mock import patch

import test_pgo_review as r
import validate_rpm as rpm


class FinalFixes(r.Scratch):
    def test_four_review_driver_cases_and_controls(self):
        p = '/p'
        base = [{'command':'clang -fprofile-instr-use=/p -c ok.cpp -o ok.o'},
                {'command':'clang -c runtime.c -o compiler-rt/runtime.o'}]
        for command in (
            'clang -c -x c++ source.S -o miss.o',
            'clang -c source.cpp -include config.S -o miss.o',
            'clang -MD -MT -fprofile-instr-use=/p -c main.cpp -o main.o',
            'cmake -E env LC_ALL=C clang -c src.cpp -o miss.o',
        ):
            with self.subTest(command=command):
                report = r.h.scan_pgo_commands(base+[{'command':command}],p)
                self.assertEqual((report['profile_use'],report['runtime_compile'],report['violation_count']), (1,1,1))
                print('DRIVER_REJECT',json.dumps(report['violations'][0]),flush=True)
        extra = [
            {'command':'cmake -E env LC_ALL=C clang -include config.S -c src.cpp '
                       '-fprofile-instr-use=/p -o main.o'},
            {'command':'clang -x assembler-with-cpp -c source.C -o pure-asm.o'},
            {'command':'clang -MD -MT deps.o -fprofile-instr-use=/p -c src.cpp -o src.o'},
        ]
        report = r.h.scan_pgo_commands(base+extra,p)
        self.assertEqual((report['profile_use'],report['violation_count']),(3,0))

    def test_nondefault_zero_input_target_is_checked(self):
        graph = self.build/'build.ninja'
        graph.write_text("""rule valid
  command = clang -fprofile-instr-use=/p -c $in -o $out
rule runtime
  command = clang -c $in -o $out
rule custom
  command = clang -c generated.c -o opt.o
build main.o: valid main.cpp
build compiler-rt/runtime.o: runtime runtime.c
build opt.o secondary.stamp: custom
default main.o compiler-rt/runtime.o
""")
        rows = r.h.ninja_graph(self.build,self.path,time.monotonic()+90)
        report = r.h.scan_pgo_commands(rows,'/p')
        self.assertEqual(report['violation_count'],1)
        self.assertEqual(report['violations'][0]['output'],'opt.o')
        self.assertEqual(report['profile_use'],1)
        self.assertEqual(report['runtime_compile'],1)
        print('OPTIONAL_EDGE_REJECT',json.dumps(report['violations'][0]),flush=True)

    def provider(self):
        path = r.HERE.parent/'task198/verify/installed-fixture/usr/lib64/clang/22/lib/linux/libclang_rt.profile-x86_64.a'
        return path, path.relative_to(r.HERE.parent/'task198/verify/installed-fixture').as_posix()

    def read_member_layout(self,path):
        output = self.path/'readelf.txt'
        with output.open('wb') as stream:
            subprocess.run(['/usr/bin/readelf','-W','-h','-S','-s','-d',str(path)],stdout=stream,check=True,timeout=20)
        return output

    def test_provider_unknown_undefined_symbol_is_rejected(self):
        provider, relative = self.provider()
        log = self.read_member_layout(provider)
        members = r.h.archive_members(provider)
        self.assertEqual(r.h.check_runtime_path(relative,'archive',log,members),[])
        with log.open('a') as stream:
            stream.write(' 999: 0000000000000000 0 NOTYPE GLOBAL DEFAULT UND __llvm_profile_unexpected_dependency\n')
            stream.write(' 1000: 0000000000000000 0 NOTYPE GLOBAL DEFAULT UND extra_dependency\n')
        findings = r.h.check_runtime_path(relative,'archive',log,members)
        self.assertEqual(len(findings),2)
        self.assertTrue(any('__llvm_profile_unexpected_dependency' in item['line'] for item in findings))
        self.assertTrue(any('extra_dependency' in item['line'] for item in findings))
        print('PROVIDER_UNDEFINED_REJECT',json.dumps(findings),flush=True)

    def test_provider_with_added_instrumented_member_is_rejected(self):
        provider, relative = self.provider()
        archive = self.path/provider.name
        shutil.copy2(provider,archive)
        source, obj = self.path/'addition.c', self.path/'addition.o'
        source.write_text('int arbitrary __attribute__((section("__llvm_prf_cnts"))) = 1;\n')
        subprocess.run(['/usr/bin/cc','-c',str(source),'-o',str(obj)],check=True,timeout=20)
        subprocess.run(['/usr/bin/ar','r',str(archive),str(obj)],check=True,timeout=20)
        log = self.read_member_layout(archive)
        findings = r.h.check_runtime_path(relative,'archive',log,r.h.archive_members(archive))
        self.assertTrue(any('unexpected profiling section' in item['line'] for item in findings))
        self.assertTrue(any('member inventory differs' in item['line'] for item in findings))

    def test_different_profdata_cannot_reuse_objects_before_or_after_cleanup(self):
        fixture = r.ManifestTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        initial = fixture.prepare('T')
        old_obj = fixture.build/'old.o'
        old_obj.write_text('compiled using original profile')
        (fixture.build/'build.ninja').touch()
        source = fixture.doc['profiles'][1]['profdata']
        current_source = fixture.path/source['file']
        original_compressed = current_source.read_bytes()
        replacement = fixture.asset('T','profdata',b'new valid profile')
        fixture.doc['profiles'][1]['profdata'] = replacement
        fixture.save()
        for clean in (False,True):
            with self.subTest(clean=clean):
                if clean:
                    r.h.clean_pgo_outputs(fixture.build)
                with self.assertRaisesRegex(r.h.GateError,'PGO profdata changed; use a clean build directory'):
                    fixture.prepare('T')
                self.assertEqual(json.loads((fixture.work/'state.json').read_text()),initial)
                self.assertEqual(old_obj.read_text(),'compiled using original profile')
        fixture.doc['profiles'][1]['profdata'] = source
        current_source.write_bytes(original_compressed)
        fixture.save()
        self.assertEqual(fixture.prepare('T'),initial)

    def test_ready_row_cannot_override_unqualified_in_either_variant(self):
        selected = r.ManifestTests()
        selected.setUp()
        self.addCleanup(selected.doCleanups)
        qb = r.load('candidate_helper',r.HERE/'qb/packaging/clang-bolt-helper.py')
        selected.doc['status'] = 'UNQUALIFIED'
        selected.doc['profiles'][1]['status'] = 'READY'
        selected.save()
        for helper in (r.h,qb):
            with self.assertRaisesRegex(helper.GateError,'profile row status differs from manifest'):
                helper.select_pgo_profile(selected.manifest,'T',True,True)

    def test_buildroot_message_labels_supplied_paths(self):
        actual, expected = self.path/'actual-command-root', self.path/'expected-rpm-root'
        actual.mkdir()
        expected.mkdir()
        with patch.dict(os.environ, {'RPM_BUILD_ROOT':str(expected)}):
            with self.assertRaises(r.h.GateError) as error:
                r.h.pgo_buildroot(actual)
        self.assertEqual(str(error.exception),f'RPM_BUILD_ROOT mismatch: actual={actual} expected={expected}')

    def test_enabled_and_baseline_rpm_use_distinct_build_directories(self):
        flags = dict(llvm_speedup=1,hybrid_link=1,clang_bolt=1,clang_pgo=None)
        spec = r.PACKAGING/'llvm.spec'
        for macro,wanted in (('T','build-pgo'),(False,'build')):
            with self.subTest(macro=macro):
                expanded, _ = rpm.expand(spec,'x86_64','T',flags,selector=macro)
                build = expanded.split('\n%build\n',1)[1].split('\n%install\n',1)[0]
                commands = [line for line in build.splitlines()
                            if line == f'mkdir -p {wanted}' or line == f'cd {wanted}']
                self.assertEqual(commands,[f'mkdir -p {wanted}',f'cd {wanted}'])
                result = subprocess.run(['/bin/bash','--noprofile','--norc','-s'],
                                        input='\n'.join([*commands,'pwd','']),text=True,capture_output=True,
                                        cwd=self.path,check=True,timeout=10)
                self.assertEqual(Path(result.stdout.strip()),self.path/wanted)
                cache = self.path/wanted/'CMakeCache.txt'
                if macro:
                    cache.write_text('LLVM_PROFDATA_FILE:FILEPATH=/p\n')
                else:
                    self.assertFalse(cache.exists())


if __name__ == '__main__':
    unittest.main()
