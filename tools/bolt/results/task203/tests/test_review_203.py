"""Paired regressions for the confirmed review, using the original commands."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import select
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import test_driver_gate as driver_fixtures
from test_driver_gate import CLANG, PROFILE, h


def counts(report):
    return tuple(report[k] for k in ('profile_use', 'runtime_compile', 'violation_count'))


def cc1(result):
    return [job for line in result.stderr.splitlines() if line.startswith(' "')
            for job in [shlex.split(line)] if job[1:2] == ['-cc1']]


class ReviewRegressions(unittest.TestCase):
    setUpClass = classmethod(driver_fixtures.DriverCases.setUpClass.__func__)

    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix='review-203-')
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        (self.work/'a.cpp').touch()
        (self.work/'pgo-profiles').mkdir()
        (self.work/'compiler-rt').mkdir()
        self.profile = '-fprofile-instr-use='+str(PROFILE)
        self.cc1path = '-fprofile-instrument-use-path='+str(PROFILE)
        self.base = ['-c', 'a.cpp', '-o', 'main.o']

    def command(self, *args):
        return shlex.join([str(CLANG), *args])

    def row(self, command):
        return dict(command=command, directory=str(self.work), output='main.o', rule='CXX_COMPILER__main')

    def scan(self, command):
        return h.scan_pgo_commands([self.row(command)],PROFILE)

    def plan(self, args):
        return subprocess.run([str(CLANG),'-###',*args], cwd=self.work, capture_output=True,
                              text=True, timeout=15)

    def show(self, case, command, outcome):
        print('REVIEW_CASE',json.dumps({'case':case,'command':command,'outcome':outcome}),flush=True)

    def test_1_optional_runtime_target_with_and_without_pgo(self):
        ninja = self.work/'build.ninja'
        text = f"""rule main
  command = {CLANG} {self.profile} -c a.cpp -o main.o
rule rt
  command = {CLANG} -c a.cpp -o compiler-rt/good.o
rule optional
  command = {CLANG} {{flag}}-c a.cpp -o compiler-rt/bad.o
build main.o: main a.cpp
build compiler-rt/good.o: rt a.cpp
build compiler-rt/bad.o{{extra}}: optional
default main.o compiler-rt/good.o
"""
        for flag, extra, expected in ((self.profile+' ', '', (1,2,1)),
                                      ('','',(1,2,0)),
                                      (self.profile+' ',' compiler-rt/bad.d',(1,2,1))):
            with self.subTest(flag=flag, extra=extra):
                ninja.write_text(text.format(flag=flag,extra=extra))
                generated = set()
                deadline = time.monotonic()+30
                rows = h.ninja_graph(self.work,self.work,deadline,generated)
                report = h.scan_pgo_commands(rows,PROFILE,deadline,generated,self.work,self.work)
                self.assertEqual(counts(report), expected)
                self.assertEqual({output for r in rows if r.get('rule')=='optional' for output in r['outputs']},
                                 {'compiler-rt/bad.o','compiler-rt/bad.d'} if extra else {'compiler-rt/bad.o'})
                self.show('1',ninja.read_text(),report)

    def test_2_export_and_changed_directories(self):
        prefix = 'export '+shlex.quote('CCC_OVERRIDE_OPTIONS=x'+self.profile)+' && '
        real = subprocess.run(['/bin/sh','-c',prefix+self.command('-###',self.profile,*self.base)],
                              cwd=self.work,text=True,capture_output=True,timeout=15)
        jobs = cc1(real)
        self.assertEqual((real.returncode,len(jobs),self.cc1path in jobs[0]),(0,1,False))
        command = prefix+self.command(self.profile,*self.base)
        report = self.scan(command)
        self.assertEqual(counts(report),(0,0,1))
        self.assertIn('unsupported shell command',report['violations'][0]['reason'])
        self.show('2a',command,{'actual_driver_exit':real.returncode,'cc1_uses_profile':False,'gate':report})

        command = 'cd compiler-rt && cd .. && '+self.command(*self.base)
        report = self.scan(command)
        self.assertEqual(counts(report),(0,0,1))
        self.assertIn('main compile',report['violations'][0]['reason'])
        self.show('2b',command,report)
        self.assertEqual(counts(self.scan('cd compiler-rt && cd .. && '+self.command(self.profile,*self.base))),
                         (1,0,0))

    def test_shell_structure_fail_closed(self):
        good = self.command(self.profile,*self.base)
        invalid = ('( '+good+' )', ': ; '+good, 'false || '+good, good+' >/dev/null',
                   'V=1 && '+good, good+' "$(printf hello)"', good+' `printf hello`',
                   good+' "$HOME"', good+' *', good+' # hidden trailing option',
                   'sh -c '+shlex.quote(good), good+' | cat',
                   "ccache 'SHOULD_NOT_ASSIGN=value' "+good,
                   "cmake -E __run_co_compile --launcher=other -- "+good)
        for command in invalid:
            with self.subTest(command=command):
                report = self.scan(command)
                self.assertEqual(counts(report),(0,0,1))
                self.show('2-shell-extra',command,report)
        runtime_rows = [
            dict(command=self.command('-c','../a.cpp','-o','good.o'),
                 directory=str(self.work/'compiler-rt'),output='compiler-rt/good.o'),
            self.row(good),
        ]
        report = h.scan_pgo_commands(runtime_rows,PROFILE,build=self.work)
        self.assertEqual(counts(report),(1,1,0))

    def test_literal_shell_words_and_environment(self):
        real = h.clang_dry_run
        values = []

        def record(compiler,args,cwd,env,deadline):
            values.append((tuple(args),cwd,env['AUDIT_LITERAL'],env['PWD'],env['OLDPWD']))
            return real(compiler,args,cwd,env,deadline)

        command = 'cd compiler-rt && cd .. && cmake -E env AUDIT_LITERAL="quoted value" ' + (
            self.command(self.profile,*self.base)+r' -DVALUE="escaped\$literal"')
        with patch.object(h,'clang_dry_run',side_effect=record):
            report = self.scan(command)
        self.assertEqual(counts(report),(1,0,0))
        self.assertEqual(values, [(tuple([self.profile,*self.base,'-DVALUE=escaped$literal']),
                                   str(self.work),'quoted value',str(self.work),str(self.work/'compiler-rt'))])
        self.show('2-literal',command,report)

    def test_3_default_and_ignored_sigchld(self):
        args = ['-stdlib=invalid',self.profile,*self.base]
        saved = signal.signal(signal.SIGCHLD,signal.SIG_DFL)
        try:
            real = self.plan(args)
            ordinary = self.scan(self.command(*args))
            signal.signal(signal.SIGCHLD,signal.SIG_IGN)
            ignored = self.scan(self.command(*args))
            self.assertIs(signal.getsignal(signal.SIGCHLD),signal.SIG_IGN)
            (self.work/'a.o').touch()
            link_command = self.command('a.o',self.profile,'-o','main')
            link_row = {**self.row(link_command), 'output':'main', 'rule':'CXX_EXECUTABLE_LINKER__main'}
            link = h.scan_pgo_commands([link_row],PROFILE)
            self.assertIs(signal.getsignal(signal.SIGCHLD),signal.SIG_IGN)
        finally:
            signal.signal(signal.SIGCHLD,saved)
        self.assertEqual((real.returncode,len(cc1(real))),(1,1))
        self.assertIn('error: invalid library name',real.stderr)
        self.assertEqual((counts(ordinary),counts(ignored),counts(link)),((0,0,1),(0,0,1),(0,0,0)))
        self.show('3',self.command(*args),
                  {'actual_driver_exit':real.returncode,'cc1_jobs':1,'default':ordinary,'ignored':ignored,
                   'valid_link_command':link_command, 'ignored_valid_link':link, 'restored':True,
                   'diagnostic':next(line for line in real.stderr.splitlines() if 'error:' in line)})

    def write_driver(self, body):
        driver = self.work/'clang'
        driver.write_text('#!'+sys.executable+'\n'+body)
        driver.chmod(0o700)
        return driver

    def test_4a_inflight_first_signal(self):
        driver = self.write_driver('import pathlib,time\npathlib.Path("started").touch()\ntime.sleep(.35)\n')
        watched = self.work/'started'
        def cancel():
            until = time.monotonic()+3
            while not watched.exists() and time.monotonic()<until:
                time.sleep(.005)
            if watched.exists():
                h.record_cancel(signal.SIGTERM,None)
        worker = threading.Thread(target=cancel)
        worker.start()
        try:
            with self.assertRaisesRegex(h.GateError,'CANCELLED') as error:
                h.clang_dry_run(str(driver),(),self.work,None,time.monotonic()+4)
            self.assertTrue(error.exception.cancel_originated)
            self.assertEqual(h._CANCEL_SIGNAL,signal.SIGTERM)
            self.show('4a',[str(driver),'-###'],{'error':str(error.exception),'marker':watched.exists()})
        finally:
            worker.join()
            h._CANCEL_SIGNAL = None

    def test_4b_timeout_has_no_live_descendant(self):
        child = 'import pathlib,time;time.sleep(.60);pathlib.Path("finished-later").touch()'
        driver = self.write_driver('import pathlib,subprocess,sys,time\n'
                                   'proc=subprocess.Popen([sys.executable,"-c",'+repr(child)+'])\n'
                                   'pathlib.Path("driver.pid").write_text(str(__import__("os").getpid()))\n'
                                   'pathlib.Path("child.pid").write_text(str(proc.pid))\n'
                                   'time.sleep(1.5)\n')
        with self.assertRaises(subprocess.TimeoutExpired):
            h.clang_dry_run(str(driver),(),self.work,None,time.monotonic()+.3)
        # Let the descendant's original .60-second marker deadline elapse.
        time.sleep(.65)
        leader = int((self.work/'driver.pid').read_text())
        descendant = int((self.work/'child.pid').read_text())
        self.assertFalse(Path(f'/proc/{leader}').exists())
        try:
            fd = os.pidfd_open(descendant)
        except ProcessLookupError:
            exited = True
        else:
            try:
                poller = select.poll()
                poller.register(fd,select.POLLIN)
                exited = bool(poller.poll(100))
            finally:
                os.close(fd)
        self.assertTrue(exited)
        self.assertFalse((self.work/'finished-later').exists())
        self.show('4b',[str(driver),'-###'],{'timeout':True,'leader_reaped':True,
                   'descendant_exited':exited,'finished_later':False})

    def test_cancel_pool_with_second_signal_has_no_violation_dump(self):
        driver = self.write_driver('import pathlib,time\npathlib.Path("started").touch()\ntime.sleep(3)\n')
        graph = self.work/'build.ninja'
        graph.touch()
        profile = self.work/'unused.profdata'
        profile.write_bytes(b'fixture')
        state = {'profdata':{'path':str(profile),'sha256':h.digest(profile),'bytes':profile.stat().st_size}}
        rows = [self.row(shlex.join([str(driver),i,*self.base])) for i in map(str,range(40))]
        def cancel():
            until = time.monotonic()+5
            while not (self.work/'started').exists() and time.monotonic()<until:
                time.sleep(.005)
            if (self.work/'started').exists():
                h.record_cancel(signal.SIGTERM,None)
                h.record_cancel(signal.SIGTERM,None)
        worker = threading.Thread(target=cancel)
        out = io.StringIO()
        worker.start()
        try:
            with patch.object(h,'ninja_graph',return_value=rows), redirect_stdout(out):
                with self.assertRaisesRegex(h.GateError,'CANCELLED'):
                    h.verify_pgo_ninja(self.work,state)
        finally:
            worker.join()
            h._CANCEL_SIGNAL = None
        self.assertNotIn('PGO_NINJA_REPORT',out.getvalue())
        self.assertIn('PGO_NINJA_TIMING',out.getvalue())
        self.assertFalse(h._PGO_SCAN_ACTIVE)
        self.show('4/6-second-signal',str(driver),out.getvalue())

    def test_bounded_report_retains_full_diagnostics(self):
        (self.work/'build.ninja').touch()
        profile = self.work/'unused.profdata'
        profile.write_bytes(b'fixture')
        state = {'profdata':{'path':str(profile),'sha256':h.digest(profile),'bytes':profile.stat().st_size}}
        rows = [self.row(self.command(*self.base)) for _ in range(53)]
        out = io.StringIO()
        with patch.object(h,'ninja_graph',return_value=rows), redirect_stdout(out):
            with self.assertRaisesRegex(h.GateError,'53 violation'):
                h.verify_pgo_ninja(self.work,state)
        lines = out.getvalue().splitlines()
        summary = json.loads(next(line.split(' ',1)[1] for line in lines if line.startswith('PGO_NINJA_REPORT ')))
        directory = Path(next(line.split(' ',1)[1] for line in lines if line.startswith('PGO_NINJA_DIAGNOSTICS ')))
        full = json.loads((directory/'violations.json').read_text())
        self.assertEqual((summary['violation_count'], len(summary['violations']),
                          summary['violations_omitted'],len(full['violations'])),(53,50,3,53))
        self.assertIn('PGO_NINJA_TIMING',out.getvalue())
        self.show('6/8-report',self.command(*self.base),{'total':53,'shown':50,'omitted':3,
                  'timing':next(line for line in lines if line.startswith('PGO_NINJA_TIMING '))})

    def test_5_profile_spelled_dependency_target_and_real_profile(self):
        args = ['-MD','-MT',self.profile,self.profile,*self.base]
        real = self.plan(args)
        jobs = cc1(real)
        self.assertEqual((real.returncode,len(jobs),jobs[0].count(self.cc1path)),(0,1,1))
        self.assertEqual(jobs[0][jobs[0].index('-MT')+1],self.profile)
        report = self.scan(self.command(*args))
        self.assertEqual(counts(report),(1,0,0))
        self.show('5',self.command(*args),{'actual_driver_exit':real.returncode,
                  'cc1_paths':jobs[0].count(self.cc1path),'dependency_target':self.profile,'gate':report})
        rejected = self.scan(self.command('-MD','-MT',self.profile,*self.base))
        self.assertEqual(counts(rejected),(0,0,1))
        self.show('5-consumed-only',self.command('-MD','-MT',self.profile,*self.base),rejected)


if __name__ == '__main__':
    unittest.main(verbosity=2)
