import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
W = HERE.parents[1]
CLANG = Path(os.environ.get('TIZEN_CLANG', W/'archive/task198/verify/installed-fixture/usr/bin/clang'))
PROFILE = Path(os.environ.get('TIZEN_PROFDATA', W/'archive/keep-196/profiles/T-clang.profdata'))
HELPER = Path(os.environ.get('PGO_HELPER', HERE/'product/packaging/clang-bolt-helper.py'))
OPTIONS = (
    '--undefine-macro', '-ccc-install-dir', '-dwarf-debug-producer',
    '-fdebug-compilation-dir', '-fexperimental-openacc-macro-override',
    '-fmodule-implementation-of', '-force-rootsig-ver', '-gen-cdb-fragment-path',
    '-internal-externc-isystem', '-isystem-after', '-mlink-bitcode-file',
    '-opt-record-format', '-record-command-line',
)


def load(file, name='driver_gate'):
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


h = load(HELPER)


class DriverCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CLANG.is_file():
            raise unittest.SkipTest('Tizen clang 22.1.8 is unavailable: '+str(CLANG))
        result = subprocess.run([CLANG, '--version'], capture_output=True, text=True, check=True, timeout=45)
        if 'clang version 22.1.8' not in result.stdout or 'tizen-linux' not in result.stdout:
            raise unittest.SkipTest('Tizen clang 22.1.8 not found: '+result.stdout)
        print(result.stdout, flush=True)
        digest = hashlib.sha256()
        with CLANG.open('rb') as stream:
            for block in iter(lambda: stream.read(1024*1024), b''):
                digest.update(block)
        print('TIZEN_CLANG_SHA256', digest.hexdigest(), flush=True)
        if not PROFILE.is_file():
            raise unittest.SkipTest('verified profdata fixture is unavailable: '+str(PROFILE))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='clang-driver-')
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        for name in ('main.cpp', 'source.S', 'config.S', 'input.o', 'other.cpp', 'runtime.c'):
            (self.work/name).touch()
        self.opt = '-fprofile-instr-use='+str(PROFILE)

    def scan(self, args, *, rule='', output='', expected=PROFILE, prefix=()):
        row = {'directory':str(self.work), 'output':output, 'rule':rule,
               'command':shlex.join([*prefix, str(CLANG), *args])}
        report = h.scan_pgo_commands([row], expected)
        print('DRIVER_GATE', json.dumps({'args':args, 'report':report}), flush=True)
        return report

    def test_review_13_operand_spellings(self):
        for opt in OPTIONS:
            with self.subTest(opt=opt):
                args = [opt, '-fprofile-instr-use=/p', '-x','c++','-c','-', '-o','main.o']
                result = subprocess.run([CLANG, '-###', *args], cwd=self.work, text=True,
                                        capture_output=True, timeout=10)
                print('ACTUAL_DRIVER', json.dumps({'option':opt,'exit':result.returncode,'stderr':result.stderr}), flush=True)
                self.assertNotIn('"-fprofile-instrument-use-path=/p"', result.stderr)
                self.assertEqual(self.scan(args, expected='/p')['violation_count'], 1)
                args[1] = self.opt
                with_profile = subprocess.run([CLANG, '-###', *args], cwd=self.work, text=True,
                                              capture_output=True, timeout=10)
                emitted = f'"-fprofile-instrument-use-path={PROFILE}"' in with_profile.stderr
                expected = with_profile.returncode == 0 and emitted
                print('VALID_PROFILE_CONTROL', json.dumps({'option':opt,
                      'driver_exit':with_profile.returncode, 'cc1_profile_path':emitted}), flush=True)
                self.assertEqual(self.scan(args)['profile_use'], int(expected))

    def test_old_review_cases_and_correct_compile(self):
        for args in (['-c','-x','c++','source.S','-o','main.o'],
                     ['-c','main.cpp','-include','config.S','-o','main.o'],
                     ['-MD','-MT',self.opt,'-c','main.cpp','-o','main.o']):
            with self.subTest(args=args):
                self.assertEqual(self.scan(args)['violation_count'], 1)
        wrapped = ('cmake','-E','env','LC_ALL=C','ccache')
        self.assertEqual(self.scan(['-c','main.cpp','-o','main.o'], prefix=wrapped)['violation_count'], 1)
        self.assertEqual(self.scan(['-fdebug-compilation-dir','/','-MD','-MT','x',self.opt,
                                    '-c','main.cpp','-o','main.o'], prefix=wrapped)['profile_use'], 1)
        self.assertEqual(self.scan(['-MT',self.opt,self.opt,'-c','main.cpp','-o','main.o'])['profile_use'], 1)

    def test_duplicate_compile_and_link_occurrences(self):
        compile_args = ['-c','main.cpp','-o','main.o']
        for opts in ([self.opt,self.opt], [self.opt,'--coverage'], ['-Xclang',self.opt],
                     ['-Xclang','-fprofile-instrument-use-path='+str(PROFILE),'-Xclang','-fprofile-instrument-use=llvm']):
            self.assertEqual(self.scan([*opts,*compile_args])['violation_count'], 1)
        link_args = ['input.o', '-o', 'main']
        self.assertEqual(self.scan([self.opt,self.opt,*link_args])['violation_count'], 0)
        self.assertEqual(self.scan([self.opt,self.opt,'-flto=thin','-fcolor-diagnostics',*link_args])['violation_count'], 0)
        self.assertEqual(self.scan([self.opt,self.opt,self.opt,*link_args])['violation_count'], 1)
        self.assertEqual(self.scan([self.opt,'-fprofile-instr-use=/wrong',*link_args])['violation_count'], 1)

    def test_runtime_and_assembler(self):
        args = ['-c', 'runtime.c', '-o', 'compiler-rt/runtime.o']
        self.assertEqual(self.scan(args)['runtime_compile'],1)
        for flag in (self.opt, '--coverage', '-fcoverage-mapping'):
            self.assertEqual(self.scan([flag,*args])['violation_count'],1)
        self.assertEqual(self.scan(['-c','source.S','-o','asm.o'])['violation_count'],0)
        self.assertEqual(self.scan([self.opt,'-c','source.S','-o','asm.o'])['violation_count'],1)

    def test_driver_error_no_jobs_and_multiple_cc1(self):
        rule = 'CXX_COMPILER__main'
        for args in (['--never-a-clang-option','-c','main.cpp'],
                     ['-fprofile-instr-use=/does/not/exist','-c','main.cpp'],
                     ['-c','missing.cpp'], ['-v'], ['-c','main.cpp','other.cpp']):
            with self.subTest(args=args):
                self.assertEqual(self.scan(args,rule=rule)['violation_count'],1)

    def test_ninja_response_generated_link_and_nondefault(self):
        graph = self.work/'build.ninja'
        graph.write_text(f"""rule generate
  command = touch $out
rule CXX_COMPILER__main
  command = {CLANG} @$out.rsp -o $out
  rspfile = $out.rsp
  rspfile_content = -c $in $flags
rule CXX_EXECUTABLE_LINKER__main
  command = {CLANG} $in -o $out $flags
build generated.cpp: generate main.cpp
build main.o: CXX_COMPILER__main generated.cpp
  flags = {self.opt}
build ignored.o: CXX_COMPILER__main main.cpp
build bin/main: CXX_EXECUTABLE_LINKER__main main.o
  flags = {self.opt} {self.opt}
default bin/main
""")
        generated = set()
        deadline = time.monotonic()+120
        rows = h.ninja_graph(self.work, self.work, deadline, generated)
        report = h.scan_pgo_commands(rows, PROFILE, deadline, generated, self.work)
        print('NINJA_RESPONSE_FILE',json.dumps(report),flush=True)
        self.assertEqual(report['profile_use'],1)
        self.assertEqual([v['output'] for v in report['violations']],['ignored.o'])
        self.assertFalse((self.work/'generated.cpp').exists())
        self.assertFalse((self.work/'main.o').exists())
        self.assertFalse((self.work/'main.o.rsp').exists())

    def test_planned_in_tree_driver_is_runtime_only(self):
        (self.work/'CMakeCache.txt').write_text(
            f'CMAKE_CXX_COMPILER:FILEPATH={CLANG.with_name("clang++")}\n')
        future = self.work/'bin/clang++'
        generated = {str(self.work/'bin/clang')}
        rows = [{'command': f'{future} -c main.cpp -o compiler-rt/aux.o',
                 'output': 'compiler-rt/aux.o', 'directory': str(self.work)},
                {'command': f'{future} -c main.cpp -o main.o',
                 'output': 'main.o', 'directory': str(self.work), 'rule': 'CXX_COMPILER__main'},
                {'command': f'{future} {self.opt} -c main.cpp -o compiler-rt/bad.o',
                 'output': 'compiler-rt/bad.o', 'directory': str(self.work)}]
        report = h.scan_pgo_commands(rows, PROFILE, generated=generated, scratch=self.work, build=self.work)
        self.assertEqual(report['planned_runtime_drivers'],2)
        self.assertEqual([v['output'] for v in report['violations']],['main.o','compiler-rt/bad.o'])
        print('PLANNED_RUNTIME_DRIVER',json.dumps(report),flush=True)

    def test_dedup_and_expired_budget(self):
        command = shlex.join([str(CLANG), self.opt, '-c', 'main.cpp'])
        rows = [{'command': command, 'directory': str(self.work), 'output': f'{i}.o'}
                for i in range(12)]
        with patch.object(h, 'clang_dry_run', wraps=h.clang_dry_run) as run:
            report = h.scan_pgo_commands(rows, PROFILE)
            self.assertEqual(run.call_count,1)
            self.assertEqual((report['profile_use'], report['driver_commands']), (12,1))
        with self.assertRaisesRegex(h.GateError, 'deadline'):
            h.scan_pgo_commands(rows, PROFILE, deadline=time.monotonic()-1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
