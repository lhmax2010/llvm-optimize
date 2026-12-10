import hashlib
import json
from pathlib import Path
import subprocess
import time
import unittest
from unittest.mock import patch

import test_pgo_review as r
import validate_rpm as rpm


class AdditionalReviewBoundaries(r.Scratch):
    def asset(self, file, compressed, content):
        file.write_bytes(compressed)
        return {'file':file.name,'bytes':len(content),'xz_bytes':len(compressed),
                'sha256':hashlib.sha256(content).hexdigest(),
                'xz_sha256':hashlib.sha256(compressed).hexdigest()}

    def test_truncated_asset_and_midstream_cancel_remove_temp_output(self):
        import lzma

        path = self.path/'T-clang.profdata.xz'
        output = self.path/'expanded'
        content = b'workload'*(1024*256)
        packed = lzma.compress(content)
        info = self.asset(path, packed[:-8], content)
        with self.assertRaises((EOFError, lzma.LZMAError, r.h.GateError)):
            r.h.unpack_pgo_asset(path, output, info)
        self.assertFalse(output.exists())
        info = self.asset(path, packed, content)
        with patch.object(r.h, 'check_cancel', side_effect=[None,r.h.GateError('fixture cancelled')]):
            with self.assertRaisesRegex(r.h.GateError, 'fixture cancelled'):
                r.h.unpack_pgo_asset(path, output, info)
        self.assertCountEqual(self.path.iterdir(), [self.build,path])

    def test_missing_invalid_version_and_non_boolean_rows(self):
        for version in (None,'',7):
            with self.subTest(version=version):
                doc = {'format':1, 'profiles':[]}
                if version is not None:
                    doc['llvm_version'] = version
                with self.assertRaisesRegex(r.h.GateError, 'does not record the LLVM version'):
                    r.h.manifest_pairs(doc, '22.1.8')
        doc['llvm_version'] = 'PLACEHOLDER'
        with self.assertRaisesRegex(r.h.GateError, 'generated for LLVM PLACEHOLDER'):
            r.h.manifest_pairs(doc, '22.1.8')
        doc.update(llvm_version='22.1.8', profiles=[{'project':'T','pgo':True,'bolt':1}])
        with self.assertRaisesRegex(r.h.GateError, 'invalid profile mapping key'):
            r.h.manifest_pairs(doc, '22.1.8')


    def test_runtime_rejects_instrumented_executable_and_readelf_warning(self):
        log = self.path/'readelf'
        log.write_text('ELF Header:\n  [12] __llvm_prf_cnts PROGBITS\n'
                       'readelf: Warning: bad section index\n')
        report = r.h.check_runtime_path('usr/bin/clang-22','executable',log,1)
        self.assertEqual(len(report),2)
        self.assertIn('__llvm_prf_cnts', report[0]['line'])
        self.assertIn('Warning', report[1]['line'])

    def test_non_elf_archive_member_cannot_reduce_coverage(self):
        archive = self.path/'mixed.a'
        member = self.path/'text.txt'
        member.write_text('this is not an ELF object')
        subprocess.run(['/usr/bin/ar','rcs',str(archive),str(member)], check=True, timeout=10)
        self.assertEqual(r.h.archive_members(archive),1)
        log = self.path/'readelf.log'
        with self.assertRaisesRegex(r.h.GateError, 'COMMAND_FAILED'):
            r.h.pgo_tool(['/usr/bin/readelf','-W','-h',archive],log,time.monotonic()+60)
        self.assertRegex(log.read_text(), 'Not an ELF file|Failed to read file header')

    def test_spec_prepare_uses_package_version_and_never_hides_bad_assets(self):
        import lzma

        source = self.path/'source with spaces'
        source.mkdir()
        info = self.asset(source/'T-clang.profdata.xz', lzma.compress(b'sample'), b'sample')
        doc = {'format':1,'llvm_version':r.h.CERTIFIED['llvm_version'],'profiles':[{'project':'T','pgo':True,'bolt':False,'profdata':info}]}
        manifest = source/'llvm-profiles.manifest'
        manifest.write_text(json.dumps(doc))
        flags = dict(llvm_speedup=1, hybrid_link=1, clang_bolt=0, clang_pgo=1)
        helper = source/'clang-bolt-helper.py'
        pkgs = r.PACKAGING
        for version, expected, bad in [('22.1.7',1,False), ('22.1.8',0,False), ('22.1.8',1,True)]:
            with self.subTest(version=version, bad=bad):
                doc['llvm_version'] = version
                manifest.write_text(json.dumps(doc))
                helper.unlink(missing_ok=True)
                helper.symlink_to(pkgs/'clang-bolt-helper.py')
                if bad:
                    (source/info['file']).write_bytes(b'changed')
                text, _ = rpm.expand(pkgs/'llvm.spec','x86_64','clang',flags,source=source)
                line, = (line for line in text.splitlines() if ' pgo-prepare ' in line)
                status = subprocess.run(['/bin/bash','--noprofile','--norc','-c',line], cwd=self.build,
                                        capture_output=True,text=True,timeout=45)
                self.assertEqual(status.returncode,expected,status.stdout+status.stderr)
                if expected and bad:
                    self.assertIn('compressed profile identity mismatch',status.stderr)
                elif expected:
                    self.assertIn('were generated for LLVM 22.1.7, but this package is LLVM 22.1.8.',status.stderr)
                else:
                    self.assertEqual((self.work/'clang.profdata').read_bytes(),b'sample')
                print('SPEC_PREPARE_FIXTURE', pkgs.name, bad, expected, status.stderr.strip(),flush=True)

    def test_real_enomem_from_prlimit_is_confirmed(self):
        # RLIMIT_AS rejects this virtual mapping before it consumes physical pages.
        probe = """import mmap, sys
try:
    mmap.mmap(-1, 192 * 1024**2)
except OSError as error:
    print('mmap: '+error.strerror, file=sys.stderr)
    sys.exit(1)
sys.exit(0)
"""
        state = subprocess.run(['/usr/bin/prlimit','--as=50331648','--','/usr/bin/python3','-B','-c',probe],
                               capture_output=True,text=True,timeout=20)
        self.assertEqual(state.returncode,1)
        self.assertIn('Cannot allocate memory',state.stderr)
        self.assertTrue(r.converter.archive_memory_error(state.stderr))

    def test_no_input_ninja_edge_and_multiple_outputs_fail_closed(self):
        graph = self.build/'build.ninja'
        graph.write_text("""rule custom
  command = clang -x c++ -c /dev/null -o output.o
rule cc
  command = clang -fprofile-instr-use=/profile -c src.cpp -o primary.o
build primary.o: cc src.cpp
build output.o: custom
default primary.o output.o
""")
        result = self.scan_fixture(r.h.ninja_graph(self.build,self.path,time.monotonic()+90),'/profile')
        self.assertEqual(result['violation_count'],1)
        graph.write_text("""rule CXX_COMPILER__main
  command = clang -fprofile-instr-use=/profile -c src.cpp -o primary.o
build primary.o secondary.o: CXX_COMPILER__main src.cpp
""")
        with self.assertRaisesRegex(r.h.GateError,'missing Ninja compiler edge in compdb: secondary.o'):
            r.h.ninja_graph(self.build,self.path,time.monotonic()+90)

    def test_cmake_generates_runtime_and_main_ninja_edges(self):
        tool = r.HERE/'verify/bin'
        fixture = self.path/'cmake'
        fixture.mkdir()
        git = ['/usr/bin/git','-C',str(r.PACKAGING.parent),'show']
        for name in ('compiler-rt','openmp'):
            subproject = fixture/name
            subproject.mkdir()
            cmake = subprocess.check_output(git+['refs/task204/verified/release:'+name+'/CMakeLists.txt'],text=True)
            block = cmake[cmake.index('if(TIZEN_PGO_EXCLUDE_RUNTIMES'):].split('endif()',1)[0]+'endif()'
            (subproject/'CMakeLists.txt').write_text(block+'\nadd_library('+name+' STATIC a.c)\n')
            (subproject/'a.c').write_text('int runtime(void) { return 0; }\n')
        (fixture/'a.c').write_text('int main(void) { return 0; }\n')
        general = """cmake_minimum_required(VERSION 3.20)
project(ProfileFixture LANGUAGES C)
if(LLVM_PROFDATA_FILE)
  set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -fprofile-instr-use=\\"${LLVM_PROFDATA_FILE}\\"")
endif()
add_executable(main a.c)
add_subdirectory(compiler-rt)
add_subdirectory(openmp)
"""
        (fixture/'CMakeLists.txt').write_text(general)
        def configure(*args):
            subprocess.run([str(tool/'cmake'),'-S',str(fixture),'-B',str(self.build),'-G','Ninja',
                            '-DCMAKE_MAKE_PROGRAM='+str(tool/'ninja'),'-DCMAKE_C_COMPILER='+str(tool/'clang'),*args],
                           cwd=self.path,check=True,timeout=150,capture_output=True)
        configure('-DLLVM_PROFDATA_FILE=/profile','-DTIZEN_PGO_EXCLUDE_RUNTIMES=ON')
        from test_driver_gate import PROFILE
        generated = set()
        deadline = time.monotonic()+90
        graph = r.h.ninja_graph(self.build,self.path,deadline,generated)
        for row in graph:
            row['command'] = row['command'].replace('-fprofile-instr-use="/profile"',
                                                     '-fprofile-instr-use="'+str(PROFILE)+'"')
        result = r.h.scan_pgo_commands(graph,PROFILE,deadline,generated,self.path)
        self.assertEqual((result['profile_use'],result['runtime_compile'],result['violation_count']),(1,2,0),result)
        configure('-DLLVM_PROFDATA_FILE=','-DTIZEN_PGO_EXCLUDE_RUNTIMES=OFF')
        off = r.h.ninja_graph(self.build,self.path,time.monotonic()+90)
        self.assertFalse(any('fprofile-instr-use=' in row['command'] for row in off))
        # Configure the same graph without the runtime filters, in the same
        # build directory so generated path names are directly comparable.
        off_graph = (self.build/'build.ninja').read_bytes()
        for name in ('compiler-rt','openmp'):
            cmake = fixture/name/'CMakeLists.txt'
            cmake.write_text(cmake.read_text().split('endif()\n',1)[1])
        configure('-DLLVM_PROFDATA_FILE=','-DTIZEN_PGO_EXCLUDE_RUNTIMES=OFF')
        self.assertEqual(off_graph,(self.build/'build.ninja').read_bytes())


if __name__ == '__main__':
    unittest.main()
