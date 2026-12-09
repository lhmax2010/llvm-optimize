"""Check profile selection and production qualification before CMake."""
import hashlib
import json
import lzma
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import validate_rpm as rpm

HERE = Path(os.environ.get('TASK209_DIR', Path(__file__).parent)).resolve()
FLAGS = dict(llvm_speedup=1, hybrid_link=1, clang_bolt=0, clang_pgo=None)


class ToolchainPolicy(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix='selection-',dir=HERE/'verify')
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name)
        self.assets = self.path/'sources with spaces'
        self.assets.mkdir()
        self.work = self.path/'work'
        self.work.mkdir()

    def profile(self, name, payload):
        raw=lzma.compress(payload)
        (self.assets/name).write_bytes(raw)
        return {'file':name,'bytes':len(payload),'xz_bytes':len(raw),
                'sha256':hashlib.sha256(payload).hexdigest(),
                'xz_sha256':hashlib.sha256(raw).hexdigest()}

    def manifest(self, state, projects=('T','D'), *, bolt=False):
        rows=[]
        for project in projects:
            row={'project':project,'pgo':True,'bolt':bool(bolt),
                 'profdata':self.profile(project+'-clang.profdata.xz',project.encode())}
            if bolt:
                row['bolt_profile']=self.profile(project+'-clang.fdata.xz',project.encode()+b'-BOLT')
            rows.append(row)
        self.file=self.assets/'llvm-profiles.manifest'
        self.file.write_text(json.dumps({'format':1,'llvm_version':'22.1.8',
                                         'status':state,'profiles':rows}))
        return rows

    def expanded(self, kind, toolchain, *, bolt=False, pgo=None):
        spec=HERE/kind/'packaging/llvm.spec'
        path=self.assets/'clang-bolt-helper.py'
        path.unlink(missing_ok=True)
        path.symlink_to(spec.with_name('clang-bolt-helper.py'))
        text,_=rpm.expand(spec,'x86_64',toolchain,
                          dict(FLAGS,clang_bolt=int(bolt),clang_pgo=pgo),self.assets)
        return text.split('\n%build\n',1)[1].split('\ncmake ',1)[0]

    def execute(self, line):
        return subprocess.run(['/usr/bin/bash','--noprofile','--norc','-s'],
            input=line+"\nprintf '%s\\n' CMAKE_REACHED\n",cwd=self.work,text=True,
            capture_output=True,timeout=25)

    def check_failure(self, body, why):
        prepare,=(line for line in body.splitlines() if ' pgo-prepare ' in line)
        check=self.execute(prepare)
        self.assertEqual(check.returncode,1,check.stdout+check.stderr)
        self.assertNotIn('CMAKE_REACHED',check.stdout)
        self.assertIn(why,check.stderr)

    def test_unset_uses_d_and_clang_uses_t(self):
        for mode, project in [('unset','D'),('clang','T')]:
            with self.subTest(mode=mode):
                self.work=self.path/mode
                self.work.mkdir()
                self.manifest('READY',bolt=True)
                chosen,=(line for line in self.expanded('upload',mode,bolt=True).splitlines()
                         if ' pgo-prepare ' in line)
                self.assertIn(project+'-clang.profdata.xz',chosen)
                self.assertIn(project+'-clang.fdata.xz',chosen)
                check=self.execute(chosen)
                self.assertEqual(check.returncode,0,check.stdout+check.stderr)
                self.assertIn('CMAKE_REACHED',check.stdout)
                profile=self.work/'pgo-profiles'
                self.assertEqual((profile/'clang.profdata').read_bytes(),project.encode())
                self.assertEqual((profile/'clang.fdata').read_bytes(),project.encode()+b'-BOLT')

    def test_other_values_print_one_fallback_notice(self):
        for value in ('gcc','unexpected','%{nil}'):
            with self.subTest(value=value):
                body=self.expanded('release',value)
                self.assertNotIn('pgo-prepare',body)
                line,=(line for line in body.splitlines() if rpm.NOTICE==line)
                check=self.execute(line)
                self.assertEqual(check.returncode,0,check.stderr)
                self.assertEqual(check.stdout.count('PGO_PROFILE_FALLBACK:'),1)

    def test_explicit_disable_skips_prepare_and_notice(self):
        for value in ('unset','clang','gcc'):
            body=self.expanded('release',value,pgo=0)
            self.assertNotIn('pgo-prepare',body)
            self.assertNotIn('PGO_PROFILE_FALLBACK:',body)

    def test_unqualified_fails_in_release_and_passes_in_qb(self):
        for mode,project in [('unset','D'),('clang','T')]:
            with self.subTest(mode=mode):
                self.work=self.path/mode
                self.work.mkdir()
                self.manifest('UNQUALIFIED')
                self.check_failure(self.expanded('release',mode),'profile manifest status is UNQUALIFIED')
                line,=(line for line in self.expanded('qb',mode).splitlines() if ' pgo-prepare ' in line)
                check=self.execute(line)
                self.assertEqual(check.returncode,0,check.stdout+check.stderr)
                self.assertIn('CMAKE_REACHED',check.stdout)
                self.assertEqual((self.work/'pgo-profiles/clang.profdata').read_bytes(),project.encode())

    def test_bad_mappings_stop_before_cmake(self):
        for mode,project in [('unset','D'),('clang','T')]:
            with self.subTest(mode=mode):
                foreign='D' if project=='T' else 'T'
                self.manifest('READY',(foreign,))
                self.check_failure(self.expanded('release',mode),'missing profile mapping')
                self.manifest('READY',(project,project))
                self.check_failure(self.expanded('release',mode),'duplicate profile mapping')
                self.manifest('READY',(project,))
                payload=json.loads(self.file.read_text())
                del payload['profiles'][0]['profdata']
                self.file.write_text(json.dumps(payload))
                self.check_failure(self.expanded('release',mode),'missing profile mapping fields')
                self.manifest('READY',(project,))
                (self.assets/(project+'-clang.profdata.xz')).write_bytes(b'wrong input')
                self.check_failure(self.expanded('release',mode),'compressed profile identity mismatch')
                self.assertFalse((self.work/'pgo-profiles/state.json').exists())


if __name__=='__main__':
    unittest.main()
