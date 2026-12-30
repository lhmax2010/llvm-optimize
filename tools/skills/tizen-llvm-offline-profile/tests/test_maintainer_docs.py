import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import unquote, urlsplit

SKILL = Path(__file__).resolve().parents[1]
REPO = SKILL.parents[2]
sys.path.insert(0, str(SKILL/'scripts'))
import g5_native
import header_precheck
import host_verify
import manifest
import pgo_match
import prepare_host
import refresh

DOCS = [SKILL/'SKILL.md', *sorted((SKILL/'references').glob('*.md')),
        REPO/'docs/workflow/llvm-pgo-bolt-refresh.md']
PARSERS = {'header_precheck.py': header_precheck.argument_parser,
           'refresh.py': refresh.argument_parser, 'prepare_host.py': prepare_host.argument_parser,
           'pgo_match.py': pgo_match.argument_parser}
LINK = re.compile(r'!?\[[^\]]+\]\(([^)]+)\)')
COMMAND = re.compile(r'^\s*python3 -B "\$SKILL/scripts/([a-z_]+\.py)" (.+)$', re.M)


class MaintainerDocsTests(unittest.TestCase):
    def test_local_links_and_documented_commands(self):
        parsed = set()
        for path in DOCS:
            content = path.read_text()
            for link in LINK.findall(content):
                target = urlsplit(link)
                if target.scheme or target.netloc or not target.path:
                    continue
                with self.subTest(doc=path.name, link=link):
                    self.assertTrue((path.parent/unquote(target.path)).exists())
            shell = re.findall(r'```sh\n(.*?)```', content, re.S)
            for block in shell:
                for script, argv in COMMAND.findall(re.sub(r'\\\n\s*', ' ', block)):
                    with self.subTest(doc=path.name, script=script, argv=argv):
                        self.assertTrue((SKILL/'scripts'/script).is_file())
                        for project in ('T','D'):
                            tokens = shlex.split(argv.replace('$project',project))
                            opts = PARSERS[script]().parse_args(tokens)
                            parsed.add((script, getattr(opts,'action',getattr(opts,'command',None))))
        self.assertEqual({action for script,action in parsed if script=='refresh.py'},
                         {'check','preflight','generate','integrate','verify','report','export'})
        self.assertEqual({action for script,action in parsed if script=='prepare_host.py'},
                         {'training','snapshot','configure'})

    def test_quick_path_is_the_same_and_has_three_parseable_commands(self):
        excerpts = []
        for doc in (SKILL/'SKILL.md', SKILL/'references/new-host.md'):
            quick = re.search(r'## Quick path\n\n```sh\n(.*?)```', doc.read_text(), re.S)[1]
            lines = quick.strip().splitlines()
            self.assertEqual(len(lines), 3)
            commands = [re.search(r'python3 -B "\$WORKSPACE/host_verify.py" (.*)', line)[1] for line in lines]
            parsed = [host_verify.argument_parser().parse_args(shlex.split(command.replace('$PROJECT', 'T')))
                      for command in commands]
            self.assertEqual([args.command for args in parsed], ['setup', 'dryrun', 'run'])
            excerpts.append(quick)
        self.assertEqual(excerpts[0], excerpts[1])

    def test_examples_render_both_native_plans(self):
        with TemporaryDirectory() as directory:
            workspace=Path(directory).resolve()
            source=workspace/'source'
            (source/'packaging').mkdir(parents=True)
            (source/'packaging/llvm.spec').write_text('Name: llvm\nVersion: 22.1.8\n')
            git=['git','-C',str(source)]
            subprocess.run(git+['init','-q'],check=True)
            subprocess.run(git+['add','packaging'],check=True)
            subprocess.run(git+['-c','user.name=Test','-c','user.email=test@example.invalid',
                                'commit','--quiet','-m','Example recipe'],check=True)
            snapshots = {'T':'tizen-base-toolchain_20261127.122133', 'D':'tizen-base-dev_20261127.025007'}
            for project,snapshot in snapshots.items():
                root=workspace/'projects'/project
                root.mkdir(parents=True)
                conf=root/'build.conf'
                conf.write_text('Macros:\n:Macros\n')
                prepare_host.write_json(root/'snapshot.json', {
                    'project':project,'snapshot':snapshot,'build_conf_sha256':prepare_host.digest(conf)})
            cfg=Path(prepare_host.configure(workspace,'Test','test@example.invalid',**{
                key.lower():value for key,value in snapshots.items()})['config'])
            self.assertNotIn('evidence',json.loads(cfg.read_text()))
            for project,snapshot in snapshots.items():
                flow=refresh.Workflow(cfg,project)
                plan=flow.plan()
                self.assertEqual(flow.config['snapshot'],snapshot)
                self.assertEqual(len(plan['training']),23)
                self.assertFalse(plan['executes_builds'])
                self.assertEqual(plan['preflight']['admission']['write-manifest']['memory_floor'],8*refresh.GIB)
                self.assertEqual(len(plan['native_preflight']),2)
                self.assertTrue(all(stage['commands'] for stage in plan['stages']))
                g1=plan['stages'][0]['commands']
                self.assertEqual(prepare_host.argument_parser().parse_args(g1[0]['argv'][3:]).command,
                                 'stage-ir')
                g4=plan['stages'][3]['commands']
                args=prepare_host.argument_parser().parse_args(g4[0]['argv'][3:])
                self.assertEqual((args.command,args.project),('stage-pgo',project))
                self.assertIn('--style=tar',g4[1]['argv'])
                self.assertNotIn('--noinit',g4[1]['argv'])
                self.assertNotIn('runtime_dep_check.py',json.dumps(g4))
                g5=plan['stages'][4]['commands']
                build=g5_native.argument_parser().parse_args(g5[0]['argv'][3:])
                relink=g5_native.argument_parser().parse_args(g5[1]['argv'][3:])
                self.assertEqual((build.action,build.project,build.link_jobs),('build',project,1))
                self.assertEqual((relink.action,relink.thinlto_jobs),('relink',2))
                self.assertEqual(flow.memory_ceiling,20)

    def test_git_download_corpus_sizes_and_sha(self):
        with TemporaryDirectory() as directory:
            out=Path(directory)/'training'
            result=prepare_host.train_inputs(out)
            self.assertEqual(result['verified'],23)
            subprocess.run(['sha256sum','-c','SHA256SUMS'],cwd=out,check=True,capture_output=True)

    def test_gate_receipt_requires_driver_and_nonempty_payload(self):
        with TemporaryDirectory() as directory:
            log=Path(directory)/'build.log'
            before=('[ 12s] PGO_NINJA_CHECK {"violation_count":0,"profile_use":24,"runtime_compile":5}\n'
                    '[ 12s] PGO_NINJA_TIMING {"seconds":43.125,"workers":4,"ninja_calls":60}\n')
            log.write_text(before+'PGO_RUNTIME_CHECK {"status":"PASS","archives":2}\n')
            self.assertEqual(refresh.product_gate_receipt(log,payload=True)['PGO_RUNTIME_CHECK'][0]['archives'],2)
            log.write_text(before+'PGO_RUNTIME_CHECK {"status":"PASS","objects":0}\n')
            with self.assertRaisesRegex(RuntimeError,'runtime audit'):
                refresh.product_gate_receipt(log,payload=True)
            log.write_text(before.replace('43.125','120.125'))
            with self.assertRaisesRegex(RuntimeError,'driver gate'):
                refresh.product_gate_receipt(log)
            extended = before.replace('"seconds":43.125', '"seconds":250,"budget_seconds":300')
            log.write_text(extended)
            self.assertEqual(refresh.product_gate_receipt(log)['PGO_NINJA_TIMING'][0]['seconds'], 250)
            log.write_text(extended.replace('250', '301'))
            with self.assertRaisesRegex(RuntimeError,'driver gate'):
                refresh.product_gate_receipt(log)

    def test_native_reconfigure_preserves_configured_projects(self):
        seed={'LLVM_ENABLE_PROJECTS':'clang;lld;openmp','CMAKE_HOME_DIRECTORY':'/pinned/llvm'}
        flags=g5_native.reconfigure_flags(seed)
        self.assertIn('-DLLVM_ENABLE_PROJECTS=clang;lld;openmp;bolt',flags)
        self.assertIn('-DBOLT_ENABLE_RUNTIME=ON',flags)
        seed['LLVM_ENABLE_PROJECTS'] += ';bolt'
        self.assertEqual(g5_native.reconfigure_flags(seed),flags)
        with self.assertRaises(ValueError):
            g5_native.reconfigure_flags({**seed,'LLVM_ENABLE_PROJECTS':'lld'})

    def test_native_relink_changes_only_the_job_count(self):
        link="cd /root && clang 'object.o' '-Wl,--thinlto-jobs=4' -o clang"
        self.assertEqual(g5_native.schedule_link(link,2),link.replace('jobs=4','jobs=2'))
        for invalid in ('clang a.o', link+' -Wl,--thinlto-jobs=1'):
            with self.assertRaises(RuntimeError):
                g5_native.schedule_link(invalid,2)

    def test_staging_recipe_adds_instrumentation_and_scheduling_in_private_copy(self):
        with TemporaryDirectory() as directory:
            package=Path(directory)
            spec=package/'llvm.spec'
            original='Name: llvm\nSource1299: retained\n%description\nLLVM\n%build\ncmake '+chr(92)+'\n'
            spec.write_text(original)
            prepare_host.schedule_recipe(package,instrument=True)
            result=spec.read_text()
            self.assertIn('Source1300: offline-build-jobs.py',result)
            self.assertIn('export PROFILE_LINK_JOBS=1',result)
            self.assertIn('-DLLVM_BUILD_INSTRUMENTED=IR',result)
            self.assertEqual((package/'offline-build-jobs.py').read_bytes(),
                             (SKILL/'scripts/build_jobs.py').read_bytes())
            with self.assertRaises(ValueError):
                prepare_host.schedule_recipe(package,instrument=True)

    def test_manifest_rejects_development_rows_and_embedded_placeholders(self):
        pair={'format':1,'llvm_version':'22.1.8','profiles':[
            {'project':'T','pgo':True,'bolt':False,'status':'READY','profdata':{'file':'T-clang.profdata.xz'}}]}
        with self.assertRaisesRegex(ValueError,'unexpected profile mapping fields'):
            manifest.select(pair,'T',True,False,llvm_version='22.1.8')
        with TemporaryDirectory() as directory:
            work=Path(directory)
            raw=(work/'fdata')
            raw.write_bytes(b'x'*(2**20-4)+b'PLACEHOLDER')
            with self.assertRaisesRegex(ValueError,'placeholder'):
                manifest.pack(raw,work/'fdata.xz')
