"""Exercise the exact RPM-expanded selection transitions without building."""
import hashlib
import json
import lzma
from pathlib import Path
import subprocess
import unittest

import test_pgo_review as r
import validate_rpm as rpm


class DefaultPolicy(r.Scratch):
    def setUp(self):
        super().setUp()
        self.source = self.path/'rpm sources'
        self.source.mkdir()
        self.macro_flags = dict(llvm_speedup=1,hybrid_link=1,clang_bolt=0,clang_pgo=None)
        self.marker = 'printf CMAKE_REACHED'
        self.qb = r.HERE/'qb/packaging'

    def prefix(self, packaging, mode, selector, *, bolt=False):
        flags = {**self.macro_flags,'clang_bolt':int(bolt)}
        text,_ = rpm.expand(packaging/'llvm.spec','x86_64',mode,flags,selector=selector,source=self.source)
        source_helper = self.source/'clang-bolt-helper.py'
        source_helper.unlink(missing_ok=True)
        source_helper.symlink_to(packaging/'clang-bolt-helper.py')
        body = text.split('\n%build\n',1)[1].split('\ncmake -G Ninja',1)[0]
        if '\ncmake \\' in body:
            body=body.split('\ncmake \\',1)[0]
        return body

    def run_lines(self, lines):
        return subprocess.run(['/bin/bash','--noprofile','--norc','-s'],input='\n'.join([*lines,self.marker,'']),
                              cwd=self.build,text=True,capture_output=True,timeout=20)

    def asset(self, file, data):
        source = self.source/file
        raw = lzma.compress(data)
        source.write_bytes(raw)
        return {'file':file,'bytes':len(data),'xz_bytes':len(raw),
                'sha256':hashlib.sha256(data).hexdigest(),'xz_sha256':hashlib.sha256(raw).hexdigest()}

    def manifest(self, wanted):
        rows = []
        for project in wanted:
            rows.append({'project':project,'pgo':True,'bolt':False,
                         'profdata':self.asset(f'{project}-clang.profdata.xz',project.encode())})
        manifest = self.source/'llvm-profiles.manifest'
        manifest.write_text(json.dumps({'format':1,'llvm_version':r.h.CERTIFIED['llvm_version'],
                                        'status':'READY','profiles':rows}))

    def test_release_unset_macro_announces_baseline_without_prepare(self):
        for mode in 'TD':
            with self.subTest(mode=mode):
                body=self.prefix(r.PACKAGING,mode,False)
                self.assertNotIn(' pgo-prepare ',body)
                line,=(x for x in body.splitlines() if rpm.NOTICE in x)
                result=self.run_lines([line])
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(result.stdout, 'PGO_PROFILE_FALLBACK: llvm_pgo_project is not set; '
                                                'using baseline build options\nCMAKE_REACHED')
                self.assertFalse(self.work.exists())

    def test_configured_project_cannot_fall_back_when_no_row_or_no_combo(self):
        for packaging in (r.PACKAGING,self.qb):
            for project,foreign in (('T','D'),('D','T')):
                for bolt in (False,True):
                    with self.subTest(packaging=packaging,project=project,bolt=bolt):
                        self.manifest(project if bolt else foreign)
                        body=self.prefix(packaging,foreign,project,bolt=bolt)
                        prep,=(line for line in body.splitlines() if ' pgo-prepare ' in line)
                        state=self.run_lines([prep])
                        self.assertEqual(state.returncode,1,state.stdout+state.stderr)
                        self.assertNotIn('CMAKE_REACHED',state.stdout)
                        self.assertIn(f"missing profile mapping: ('{project}', {bolt})",state.stderr)
                        self.assertFalse(self.work.exists())

    def test_qb_inference_uses_initial_toolchain_and_respects_explicit_macro(self):
        self.manifest('TD')
        for mode,selector,wanted in (('T',False,'T'),('D',False,'D'),('T','D','D'),('D','T','T')):
            with self.subTest(mode=mode,selector=selector):
                self.build = self.path/f'qb-{mode}-{selector}'
                self.build.mkdir()
                self.work = self.build/'pgo-profiles'
                body=self.prefix(self.qb,mode,selector)
                prep,=(line for line in body.splitlines() if ' pgo-prepare ' in line)
                state=self.run_lines([prep])
                self.assertEqual(state.returncode,0,state.stdout+state.stderr)
                self.assertTrue(state.stdout.endswith('CMAKE_REACHED'))
                self.assertEqual((self.work/'clang.profdata').read_bytes(),wanted.encode())


if __name__ == '__main__':
    unittest.main()
