#!/usr/bin/env python3
"""Build and relink BOLT in a writable, private GBS workspace."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess

from build_jobs import read_cache
from prepare_host import extract_rpm

SCRIPTS = Path(__file__).resolve().parent
from manifest import spec_version


LINK_JOBS = re.compile(r"(?<![\w-])-Wl,--thinlto-jobs=\d+(?![\w])")


def inside(root, path):
    path = path.resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError(f'Expected a path in the GBS root: {path}')
    return '/' + str(path.relative_to(root))


def reconfigure_flags(cache):
    projects = cache['LLVM_ENABLE_PROJECTS'].split(';')
    if not projects or 'clang' not in projects:
        raise ValueError('The G4 cache does not describe the Clang build')
    if 'bolt' not in projects:
        projects.append('bolt')
    return ['-S',cache['CMAKE_HOME_DIRECTORY'],'-B','.',
            '-DLLVM_ENABLE_PROJECTS='+';'.join(projects), '-DBOLT_BUILD_TOOLS=OFF',
            '-DBOLT_ENABLE_RUNTIME=ON','-DBOLT_INCLUDE_TESTS=OFF','-DBOLT_TARGETS_TO_BUILD=X86']


def runner(args, *extra):
    root = args.root.resolve(strict=True)
    build = inside(root,args.build)
    if not (args.build/'build.ninja').is_file() or not (root/'usr/bin/ninja').is_file():
        raise ValueError('The GBS root and retained G4 graph are required')
    argv=['/usr/bin/bwrap','--unshare-user','--unshare-pid','--unshare-net','--cap-drop','ALL',
          '--clearenv','--setenv','LC_ALL','C','--setenv','PATH','/usr/bin:/bin',
          '--bind',str(root),'/','--dev','/dev','--proc','/proc',
          '--ro-bind',str(SCRIPTS),'/run/offline-scripts',
          '--ro-bind',str(args.packaging.resolve(strict=True)),'/run/offline-packaging',
          *extra,'--chdir',build]
    return argv, build


def execute(argv, *command, **options):
    return subprocess.run([*argv,*map(str,command)],check=True,**options)


def schedule_link(recorded, jobs):
    result, count = LINK_JOBS.subn(f'-Wl,--thinlto-jobs={jobs}',recorded)
    if count != 1:
        raise RuntimeError('The original link must contain exactly one ThinLTO scheduling flag')
    return result


def build_tools(args):
    options=['--ro-bind',str(args.profdata.resolve(strict=True)), '/run/offline-clang.profdata']
    for name,value in (('JOBS',args.jobs),('THINLTO_JOBS',args.thinlto_jobs),('LINK_JOBS',args.link_jobs)):
        options.extend(('--setenv','PROFILE_'+name,str(value)))
    argv,target=runner(args,*options)
    link=args.build/'offline-original-link.txt'
    if not link.exists():
        command=execute(argv,'ninja','-t','commands','-s',f'bin/{args.clang}',capture_output=True)
        with link.open('xb') as output:
            output.write(command.stdout)
    execute(argv,'cp','--','/run/offline-clang.profdata',target+'/pgo-profiles/clang.profdata')
    options=reconfigure_flags(read_cache(args.build))
    execute(argv,'python3','-B','/run/offline-scripts/build_jobs.py','reconfigure',target,'/usr/bin/cmake',*options)
    execute(argv,'python3','-B','/run/offline-packaging/clang-bolt-helper.py','pgo-check-ninja',
            target,'/run/offline-packaging/llvm-profiles.manifest',args.project,
            '--llvm-version',spec_version(args.packaging/'llvm.spec'))
    execute(argv,'ninja','-j',args.jobs,'llvm-bolt','merge-fdata','bolt_rt','llvm-strip')
    runtime=args.build/'lib64/libbolt_rt_instr.a'
    if not runtime.is_file():
        candidates=list((args.build/'bolt').rglob('libbolt_rt_instr.a'))
        if len(candidates)!=1:
            raise RuntimeError('Could not identify the single matching BOLT instrumentation archive')
        shutil.copyfile(candidates[0],runtime)


def relink(args):
    root=args.root.resolve(strict=True)
    argv, target=runner(args)
    recorded=(args.build/'offline-original-link.txt').read_text()
    scheduled=args.build/'offline-scheduled-link.txt'
    scheduled.write_text(schedule_link(recorded,args.thinlto_jobs))
    original=inside(root,scheduled)
    scratch=target+'/offline-relinked-clang'
    script=target+'/offline-relink.sh'
    execute(argv,'python3','-B','/run/offline-packaging/clang-bolt-helper.py','replay',
            original,scratch,scratch+'.d',script)
    execute(argv,'sh',script)
    execute(argv,target+'/bin/llvm-strip','--strip-debug','-o',target+'/bin/clang-with-relocs',scratch)
    shutil.copyfile(args.build/'bin/clang-with-relocs',args.output/'clang-with-relocs')
    args.package_root.mkdir(parents=True,exist_ok=True)
    repo=root.parent.parent/'repos'/args.gbs_profile/'x86_64'
    version = spec_version(args.packaging/'llvm.spec')
    packages = [path for path in repo.rglob('clang-*.x86_64.rpm')
                if path.name.startswith(f'clang-{version}-')]
    if len(packages)!=1:
        raise RuntimeError('Could not identify the G4 Clang RPM in the private GBS repo')
    extract_rpm(packages[0],args.package_root)


def argument_parser():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    for action in ('build','relink'):
        command=sub.add_parser(action)
        for path in ('root','build','packaging'):
            command.add_argument('--'+path,type=Path,required=True)
        if action=='build':
            command.add_argument('--profdata',type=Path,required=True)
            command.add_argument('--project',choices=('T','D'),required=True)
            command.add_argument('--clang',required=True)
            for jobs in ('jobs','thinlto-jobs','link-jobs'):
                command.add_argument('--'+jobs,type=int,required=True)
        else:
            command.add_argument('--output',type=Path,required=True)
            command.add_argument('--package-root',type=Path,required=True)
            command.add_argument('--gbs-profile',required=True)
            command.add_argument('--thinlto-jobs',type=int,required=True)
    return parser


def main():
    parser=argument_parser()
    args=parser.parse_args()
    try:
        if os.getuid()==0:
            raise ValueError('Use the dedicated non-root GBS account')
        action=build_tools if args.action=='build' else relink
        action(args)
    except (KeyError,OSError,ValueError,RuntimeError,subprocess.SubprocessError) as error:
        parser.exit(1,f'STOP: {error}\n')


if __name__=='__main__':
    main()
