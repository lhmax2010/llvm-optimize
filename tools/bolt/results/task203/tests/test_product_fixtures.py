import ast
from pathlib import Path
import subprocess
import time
import unittest
from unittest.mock import patch

from test_pgo_review import HERE, PACKAGING, Scratch, h

BASE = 'd690b3a182db27ea100b574c5b31c352ffc90aef'
TOOLS = HERE/'verify/bin'


def git_show(path):
    return subprocess.check_output(['/usr/bin/git', '-C', str(PACKAGING.parent), 'show', path], text=True)


class ProductFixtures(Scratch):
    def test_real_ninja_graph_and_response_file_then_reconfigure(self):
        from test_driver_gate import PROFILE
        profile = PROFILE
        option = '-fprofile-instr-use='+str(profile)
        graph = self.build/'build.ninja'
        body = """rule CXX_COMPILER__main
  command = clang @$out.rsp -o $out
  rspfile = $out.rsp
  rspfile_content = -c $in $flags
rule C_COMPILER__compiler_rt
  command = clang -c $in -o $out
rule CXX_EXECUTABLE_LINKER__main
  command = clang $in -o $out $flags
build main.o: CXX_COMPILER__main main.ii
  flags = %s
build compiler-rt/a.o: C_COMPILER__compiler_rt runtime.c
build compiler-rt/clang_rt.crtend.o: C_COMPILER__compiler_rt crtend.c
build bin/main: CXX_EXECUTABLE_LINKER__main main.o
  flags = %s %s
default bin/main compiler-rt/a.o compiler-rt/clang_rt.crtend.o
"""
        graph.write_text(body % (option, option, option))
        args = (self.build, self.path, time.monotonic()+300)
        commands = h.ninja_graph(*args)
        first = self.scan_fixture(commands, profile)
        self.assertEqual(first['violations'], [], first)
        self.assertEqual(first['profile_use'], 1)
        self.assertEqual(first['runtime_compile'], 2)
        graph.write_text(graph.read_text()+"""build bolt.o: CXX_COMPILER__main bolt.cpp
default bolt.o
""")
        second = self.scan_fixture(h.ninja_graph(*args), profile)
        self.assertEqual(second['violation_count'], 1, second)
        self.assertEqual(second['violations'][0]['output'], 'bolt.o')
        self.assertIn('main compile', second['violations'][0]['reason'])
        print('NINJA_RECONFIGURE_FIXTURE', second['violations'][0], flush=True)

    def test_cmake_runtime_filter_matches_pinned_upstream_spelling(self):
        upstream = git_show(BASE+':llvm/cmake/modules/HandleLLVMOptions.cmake')
        self.assertIn(r'-fprofile-instr-use=\"${LLVM_PROFDATA_FILE}\"', upstream)
        variables = ('CMAKE_C_FLAGS','CMAKE_CXX_FLAGS','CMAKE_ASM_FLAGS','CMAKE_EXE_LINKER_FLAGS',
                     'CMAKE_MODULE_LINKER_FLAGS','CMAKE_SHARED_LINKER_FLAGS')
        scripts = []
        for runtime in ('compiler-rt', 'openmp'):
            spec = git_show('refs/task203/accepted/release:'+runtime+'/CMakeLists.txt')
            block = spec[spec.index('if(TIZEN_PGO_EXCLUDE_RUNTIMES'):].split('endif()', 1)[0]+'endif()'
            for enabled in (True, False):
                lines = ['set(TIZEN_PGO_EXCLUDE_RUNTIMES '+('ON' if enabled else 'OFF')+')',
                         'set(LLVM_PROFDATA_FILE "/pgodata/fixture a.profdata")']
                lines += [f'set({variable} "-g -fprofile-instr-use=\\\"${{LLVM_PROFDATA_FILE}}\\\" -O2")'
                          for variable in variables]
                lines += [block]
                for var in variables:
                    lines += [f'if("${{{var}}}" MATCHES "profile-instr-use")',
                              f'set(has_{var} "YES")', 'else()', f'set(has_{var} "NO")', 'endif()',
                              f'if(NOT has_{var} STREQUAL "'+('NO' if enabled else 'YES')+'")',
                              f'message(FATAL_ERROR "{runtime}: ${{{var}}}")', 'endif()']
                file = self.path/f'{runtime}-{int(enabled)}.cmake'
                file.write_text('\n'.join(lines)+'\n')
                scripts.append(file)
        for item in scripts:
            subprocess.run([str(TOOLS/'cmake'), '-P', str(item)], cwd=self.path, check=True, timeout=30)

    def test_default_bolt_gates_do_not_change(self):
        baseline = git_show(BASE+':packaging/clang-bolt-helper.py')
        changed = (PACKAGING/'clang-bolt-helper.py').read_text()

        def functions(source):
            names = {'match_counts','mapped_file_range','strip_layout','verify_strip_layout','post_gate'}
            return {node.name:ast.get_source_segment(source,node) for node in ast.parse(source).body
                    if isinstance(node, ast.FunctionDef) and node.name in names}

        self.assertEqual(functions(baseline), functions(changed))

    def test_actual_rewrite_records_selected_digest_for_t_and_d(self):
        for project in 'TD':
            with self.subTest(project=project):
                work = self.path/project
                tool, source, output, fdata = (self.path/path for path in ('bolt','ordinary','candidate','fdata'))
                for file in (tool, source, output):
                    file.write_bytes(b'fixture')
                fdata.write_bytes((project+'-fdata').encode())
                pair = {'sha256':h.digest(fdata), 'bytes':fdata.stat().st_size, 'project':project,
                        'manifest_sha256':'0'*64}
                with (patch.object(h, 'call', return_value='fixture'),
                      patch.object(h, 'certified_version'), patch.object(h, 'match_counts', return_value={}),
                      patch.object(h, 'ELF') as elf):
                    elf.return_value.audit.return_value = {}
                    receipt = h.rewrite(str(tool), str(fdata), str(source), str(output), work, paired=pair)
                self.assertEqual(receipt['profile_sha256'], pair['sha256'])
                self.assertEqual(receipt['profile_bytes'], pair['bytes'])
                self.assertEqual(receipt['profile_project'], project)


if __name__ == '__main__':
    unittest.main()
