"""Reproduce the OpenMP and Ninja alias review findings."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

import test_driver_gate as driver
from test_driver_gate import CLANG, HERE, PROFILE, h, load

before = load(HERE/'verify/helper-203.py','gate_203')
ARCHIVE = HERE/'verify/archived-ninja/build.ninja'
TOUCH = 'projects/openmp/runtime/src/test-touch-rt/'
SOURCE_ROOT = '/home/abuild/rpmbuild/BUILD/llvm-22.1.8'


def emit(label, data):
    print(label,json.dumps(data),flush=True)


class Review204(unittest.TestCase):
    setUpClass = classmethod(driver.DriverCases.setUpClass.__func__)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='gate204-')
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name).resolve()

    @staticmethod
    def extract(helper, build, logs, deadline, generated):
        logs.mkdir(exist_ok=True)
        metrics = {'ninja_calls': 0}
        start = time.monotonic()
        with patch.object(helper,'pgo_tool',wraps=helper.pgo_tool) as tool:
            args = {'metrics':metrics} if helper is h else {}
            rows = helper.ninja_graph(build,logs,deadline,generated,**args)
            if helper is h:
                assert metrics['ninja_calls']==tool.call_count
            return rows, tool.call_count, time.monotonic()-start

    def touch_graph(self, profile=False, tail=''):
        build = self.path/'build'
        source = self.path/'source'
        (build/TOUCH).mkdir(parents=True,exist_ok=True)
        (build/'lib64').mkdir(exist_ok=True)
        (source/'openmp/runtime/src').mkdir(parents=True,exist_ok=True)
        for file in (build/'lib64/libomp.so',source/'openmp/runtime/src/test-touch.c',build/'main.cpp'):
            file.touch()
        with ARCHIVE.open() as stream:
            edge, command = [line.rstrip('\n') for i,line in enumerate(stream,1) if i in (60255,60256)]
        assert edge.startswith('build '+TOUCH+'.success '+TOUCH+'test-touch |')
        assert command.startswith('  COMMAND = cd ') and 'KMP_VERSION=1 test-touch-rt/test-touch' in command
        chunk = '\n'.join((edge,command)).replace(SOURCE_ROOT+'/build',str(build)).replace(SOURCE_ROOT,str(source))
        clang = str(CLANG)
        runtime = clang+' -fprofile-instr-use='+str(PROFILE) if profile else clang
        chunk = chunk.replace('/bin/clang -o test-touch',runtime+' -o test-touch')+tail
        manifest = f"""ninja_required_version = 1.13
cmake_ninja_workdir = {build}/
rule CUSTOM_COMMAND
  command = $COMMAND
rule CXX_COMPILER__main
  command = {clang} -fprofile-instr-use={PROFILE} -c $in -o $out
build main.o: CXX_COMPILER__main main.cpp
build projects/openmp/runtime/src/libomp-needed-headers: phony
build projects/openmp/runtime/src/obj.omp: phony
{chunk}
default main.o
"""
        (build/'build.ninja').write_text(manifest)
        return build,manifest

    def scan(self, helper, build, label):
        logs = self.path/label
        generated = set()
        deadline = time.monotonic()+120
        rows, calls, _ = self.extract(helper,build,logs,deadline,generated)
        return rows,helper.scan_pgo_commands(rows,PROFILE,deadline,generated,logs,build),calls

    def test_openmp_touch_real_rule_both_outputs_and_negative_controls(self):
        build, manifest = self.touch_graph()
        _, old, old_calls = self.scan(before,build,'before')
        rows, new, new_calls = self.scan(h,build,'after')
        self.assertTrue(old['violations'],old)
        self.assertTrue(all('unsupported shell command' in item['reason'] for item in old['violations']),old)
        self.assertEqual(new['violation_count'],0,new)
        for name in ('.success','test-touch'):
            matching = [row for row in rows if row['output']==TOUCH+name]
            self.assertTrue(matching,rows)
            accepted = h.scan_pgo_commands(matching,PROFILE,build=build)
            self.assertTrue(accepted['runtime_compile'],accepted)
            self.assertFalse(accepted['violations'],accepted)
        emit('TOUCH_COMPARISON', {'manifest':manifest,'before':old,'after':new,
                                  'ninja_before':old_calls,'ninja_after':new_calls})
        for label, profile, tail, reason in (
                ('PROFILE',True,'','unexpected PGO option'),
                ('SHELL',False,' && export CHANGE=1','unsupported shell command')):
            changed,_ = self.touch_graph(profile,tail)
            _, rejected, _ = self.scan(h,changed,label)
            self.assertTrue(rejected['violations'],rejected)
            self.assertTrue(all(reason in item['reason'] for item in rejected['violations']),rejected)
            emit('TOUCH_'+label+'_REJECT',rejected)
        for row in rows:
            if row['output']==TOUCH+'test-touch':
                changed = {**row,'output':TOUCH+'not-declared'}
                self.assertGreater(h.scan_pgo_commands([changed],PROFILE,build=build)['violation_count'],0)

    def test_real_cmake_alias_query_reduction(self):
        tool = HERE/'verify/bin'
        source = self.path/'cmake-src'
        source.mkdir()
        (source/'main.c').write_text('int main(void) { return 0; }\n')
        for extra in (0,10):
            with self.subTest(multi_output=extra):
                build = self.path/f'cmake-{extra}'
                text = """cmake_minimum_required(VERSION 3.20)
project(NinjaAliasFixture LANGUAGES C)
add_executable(main main.c)
foreach(i RANGE 1 40)
  add_custom_target(zero${i} COMMAND "${CMAKE_COMMAND}" -E echo "zero${i}")
endforeach()
"""
                if extra:
                    text += """foreach(i RANGE 1 10)
  add_custom_command(OUTPUT a${i} b${i} c${i}
    COMMAND "${CMAKE_COMMAND}" -E touch a${i} b${i} c${i})
  add_custom_target(multi${i} DEPENDS a${i} b${i} c${i})
endforeach()
"""
                (source/'CMakeLists.txt').write_text(text)
                subprocess.run([str(tool/'cmake'),'-S',str(source),'-B',str(build),'-G','Ninja',
                                '-DCMAKE_MAKE_PROGRAM='+str(tool/'ninja'),'-DCMAKE_C_COMPILER=/usr/bin/cc'],
                               cwd=self.path,check=True,capture_output=True,timeout=150)
                combined = []
                for helper in (before,h):
                    name = 'before' if helper is before else 'after'
                    rows,calls,seconds = self.extract(helper,build,self.path/(f'{extra}-{name}'),
                                                     time.monotonic()+120,set())
                    logical = {os.path.abspath(os.path.join(build,item))
                               for row in rows for item in row.get('outputs',())}
                    combined.append((calls,seconds,logical))
                old, new = combined
                self.assertEqual(old[2],new[2])
                self.assertLess(new[0],old[0])
                self.assertLessEqual(new[0],40+extra*3)
                if not extra:
                    self.assertEqual(new[0],3)
                emit('ALIAS_QUERY_COMPARISON',{'zero_input_custom_targets':40,
                     'three_output_custom_commands':extra,'before_calls':old[0],
                     'after_calls':new[0],'before_seconds':round(old[1],3),
                     'after_seconds':round(new[1],3),'supplemental_outputs':len(new[2])})

    def test_timing_reports_observed_ninja_calls(self):
        build,_ = self.touch_graph()
        (build/'pgo-profiles').mkdir()
        state = {'profdata':{'path':str(PROFILE),'bytes':PROFILE.stat().st_size,'sha256':h.digest(PROFILE)}}
        captured = io.StringIO()
        with patch.object(h,'pgo_tool',wraps=h.pgo_tool) as tool,redirect_stdout(captured):
            status = h.verify_pgo_ninja(build,state)
        row, = [json.loads(line.split(' ',1)[1]) for line in captured.getvalue().splitlines()
                if line.startswith('PGO_NINJA_TIMING ')]
        self.assertEqual(row['ninja_calls'],tool.call_count)
        self.assertGreaterEqual(row['ninja_calls'],3)
        self.assertFalse(status['violation_count'])
        emit('TOUCH_TIMING',row)


if __name__=='__main__':
    unittest.main(verbosity=2)
