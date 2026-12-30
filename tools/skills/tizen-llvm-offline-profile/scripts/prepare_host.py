#!/usr/bin/env python3
"""Stage the reference corpus and pinned repository inputs for a refresh host."""

import argparse
import gzip
import hashlib
import json
import lzma
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import quote, urljoin
from urllib.request import urlopen
import xml.etree.ElementTree as ET

import generate_synthetic
import manifest

SKILL = Path(__file__).resolve().parents[1]
REPOSITORY = SKILL.parents[2]
EXAMPLE_ROOT = '/srv/native-server/llvm-profile'
PROJECTS = {
    'T': ('Tizen-Base-Toolchain', 'tizen-base-toolchain'),
    'D': ('Tizen-Base-Dev', 'tizen-base-dev'),
}
CORPORA = {'armv7l': 'real_tu', 'aarch64': 'real_tu_aarch64'}
LARGE_TU = 'llvm_sema_SemaExprCXX.ii'
SNAPSHOTS = 'https://download.tizen.org/snapshots/TIZEN/Tizen/'
REPO_NS = '{http://linux.duke.edu/metadata/repo}'
PKG_NS = '{http://linux.duke.edu/metadata/common}'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def snapshot_url(project, snapshot):
    name, stem = PROJECTS[project]
    if not re.fullmatch(re.escape(stem) + r'_\d{8}\.\d{6}', snapshot):
        raise ValueError(f'Invalid snapshot ID for {name}: {snapshot}')
    return f'{SNAPSHOTS}{name}/{snapshot}/repos/standard/'


def train_inputs(output):
    rows = json.loads((SKILL/'references/training-set.json').read_text())
    if output.exists():
        raise ValueError(f'Training output already exists: {output}')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix='.training-') as directory:
        scratch = Path(directory)
        staged = scratch/'training'
        synthetic = staged/'synthetic'
        synthetic.mkdir(parents=True)
        for scale, names in ((1, ('A',)), (2, ('B', 'C'))):
            target = scratch/f'scale-{scale}'
            subprocess.run(['/usr/bin/python3', '-B', generate_synthetic.__file__, str(target),
                            '--seed', '73419', '--scale', str(scale)], check=True, stdout=subprocess.DEVNULL)
            for name in names:
                shutil.copy2(target/f'{name}.cpp', synthetic/f'{name}.cpp')
        for target, folder in CORPORA.items():
            destination = staged/target
            destination.mkdir()
            source = REPOSITORY/'tools/bench_inputs'/folder
            for row in rows:
                parts = row['file'].split('/')
                if parts[:2] != ['{inputs}', target]:
                    continue
                name = parts[-1]
                if name == LARGE_TU:
                    with lzma.open(SKILL/'assets/training'/target/(name+'.xz'), 'rb') as src:
                        with (destination/name).open('xb') as dst:
                            shutil.copyfileobj(src, dst)
                else:
                    shutil.copy2(source/name, destination/name)
        receipt = []
        for row in rows:
            path = Path(row['file'].format(inputs=staged, synthetic_dir=synthetic))
            if path.stat().st_size != row['bytes'] or digest(path) != row['sha256']:
                raise ValueError(f'Training input changed: {row["name"]}')
            receipt.append({'file':str(path.relative_to(staged)), 'bytes':row['bytes'], 'sha256':row['sha256']})
        (staged/'SHA256SUMS').write_text(''.join(f'{r["sha256"]}  {r["file"]}\n' for r in receipt))
        write_json(staged/'receipt.json', receipt)
        staged.rename(output)
    return {'verified':len(receipt), 'output':str(output)}


def fetch(base, href, output, expected=None, algorithm='sha256'):
    url = urljoin(base, quote(href, safe='/%:+@'))
    if not url.startswith(base):
        raise ValueError(f'Repository metadata escaped the pinned snapshot: {href}')
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as temp:
        downloaded = Path(temp.name)
        try:
            with urlopen(url, timeout=90) as src:
                shutil.copyfileobj(src, temp, 1024*1024)
            temp.flush()
            with downloaded.open('rb') as stream:
                actual = hashlib.file_digest(stream, algorithm).hexdigest()
            if expected and actual != expected:
                raise ValueError(f'Repository digest mismatch: {url}')
            downloaded.replace(output)
        finally:
            downloaded.unlink(missing_ok=True)
    return {'url':url, algorithm:actual}


def repodata(build_base, root):
    base = build_base+'packages/'
    metadata = root/'repomd.xml'
    fetch(base, 'repodata/repomd.xml', metadata)
    doc = ET.parse(metadata)
    results = {}
    for kind in ('build', 'primary'):
        record = doc.find(f'{REPO_NS}data[@type="{kind}"]')
        href = record.find(f'{REPO_NS}location').attrib['href']
        sha = record.find(f'{REPO_NS}checksum')
        if not href.endswith('.gz'):
            raise ValueError(f'Expected gzip compressed repository metadata: {href}')
        output = root/('build.conf.gz' if kind=='build' else 'primary.xml.gz')
        results[kind]=fetch(base, href, output, sha.text, sha.attrib['type'])
    with gzip.open(root/'build.conf.gz','rb') as src:
        with (root/'build.conf').open('wb') as dst:
            shutil.copyfileobj(src,dst)
    results['build_conf_sha256']=digest(root/'build.conf')
    return results


def extract_rpm(path, sysroot):
    sysroot.mkdir(parents=True,exist_ok=True)
    with subprocess.Popen(['rpm2cpio',str(path)],stdout=subprocess.PIPE) as package:
        try:
            subprocess.run(['cpio','-idmu','--quiet','--no-absolute-filenames'],
                           stdin=package.stdout,cwd=sysroot,check=True)
        finally:
            package.stdout.close()
        if package.wait():
            raise RuntimeError(f'Cannot read RPM {path}')


def snapshot_inputs(workspace, project, snapshot, metadata_only):
    base=snapshot_url(project,snapshot)
    root=workspace/'projects'/project
    root.mkdir(parents=True,exist_ok=True)
    existing=root/'snapshot.json'
    if existing.is_file() and json.loads(existing.read_text())['snapshot']!=snapshot:
        raise ValueError(f'Use a new project directory for snapshot {snapshot}')
    receipt=repodata(base,root)
    receipt.update(project=project,snapshot=snapshot)
    if not metadata_only:
        with gzip.open(root/'primary.xml.gz','rb') as stream:
            repos=ET.parse(stream)
        lookup={}
        for package in repos.findall(f'{PKG_NS}package'):
            ident=tuple(package.findtext(f'{PKG_NS}{k}') for k in ('name','arch'))
            if ident in lookup:
                lookup[ident]=None
            else:
                lookup[ident]=package
        required={
            'armv7l':('libstdc++-devel','libstdc++','libgcc','glibc-devel','glibc'),
            'aarch64':('libstdc++-devel','libstdc++','libgcc','glibc-devel','glibc'),
            'x86_64':('clang', 'libstdc++-devel'),
        }
        downloads=root/'rpms'
        downloads.mkdir(exist_ok=True)
        receipt['packages']=[]
        for arch,names in required.items():
            for name in names:
                package=lookup.get((name,arch))
                if package is None:
                    raise ValueError(f'Expected one {name}.{arch} in {snapshot}')
                href=package.find(f'{PKG_NS}location').attrib['href']
                sha=package.find(f'{PKG_NS}checksum')
                output=downloads/Path(href).name
                result=fetch(base+'packages/',href,output,sha.text,sha.attrib['type'])
                extract_rpm(output,root/'sysroots'/arch)
                receipt['packages'].append({'name':name,'arch':arch,**result})
    write_json(root/'snapshot.json',receipt)
    return receipt


def substitute(value, workspace):
    if isinstance(value, dict):
        return {k:substitute(v,workspace) for k,v in value.items()}
    if isinstance(value, list):
        return [substitute(v,workspace) for v in value]
    if isinstance(value, str):
        return value.replace(EXAMPLE_ROOT,str(workspace)).replace('$SKILL',str(SKILL))
    return value


def configure(workspace, name, email, t, d):
    source=workspace/'source'
    sha=subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()
    version=manifest.spec_version(source/'packaging/llvm.spec')
    site=substitute(json.loads((SKILL/'refresh.example.json').read_text()),workspace)
    site['identity']=[name,email]
    for project,snapshot in (('T',t),('D',d)):
        root=workspace/'projects'/project
        contract=site['projects'][project]
        stored=json.loads((root/'snapshot.json').read_text())
        if stored['snapshot']!=snapshot or stored['project']!=project:
            raise ValueError(f'Snapshot receipt mismatch for {project}')
        conf=root/'build.conf'
        sha256=digest(conf)
        if sha256!=stored['build_conf_sha256']:
            raise ValueError(f'Local build.conf differs from the pinned metadata for {project}')
        base=snapshot_url(project,snapshot)
        (root/'tmp').mkdir(exist_ok=True)
        (root/'gbs.conf').write_text(
            '[general]\nprofile = profile.offline_standard\n'
            f'buildroot = {root}/gbs-driver\ntmpdir = {root}/tmp\n\n'
            f'[profile.offline_standard]\nbuildconf = {conf}\nrepos = repo.packages,repo.debug\n\n'
            f'[repo.packages]\nurl = {base}packages/\n\n[repo.debug]\nurl = {base}debug/\n')
        contract.update(qb_snapshot=snapshot,build_conf_sha256=sha256)
        for native in contract['native'].values():
            tag_version = version.replace('~', '%7E').replace('^', '%5E')
            native['upstream_tag']=f'upstream/{tag_version}'
            native['package_nvr']=f'llvm-{version}-1'
        layout=json.loads((SKILL/'config.example.json').read_text())
        layout=substitute(layout,workspace)
        layout=json.loads(json.dumps(layout).replace('/projects/T/','/projects/'+project+'/')
                          .replace('22.1.8',version).replace('/clang/22','/clang/'+version.split('.')[0])
                          .replace('clang-22','clang-'+version.split('.')[0]))
        layout.update(project=project,snapshot=snapshot,llvm_version=version,source_commit=sha)
        layout['paths']['skill_scripts']=str(SKILL/'scripts')
        for arch in ('armv7l','aarch64'):
            assert layout['paths']['sysroot_'+arch]==str(root/'sysroots'/arch)
        write_json(Path(contract['pipeline_config']),layout)
    write_json(workspace/'refresh.json',site)
    return {'workspace':str(workspace),'source_commit':sha,'llvm_version':version,'config':str(workspace/'refresh.json')}


def scratch_git(checkout, stage):
    expected=f'{stage}-source'
    if checkout.name!=expected or not (checkout/'.git').exists():
        raise ValueError(f'Use the separate {expected} checkout for staging')
    git=['git','-C',str(checkout)]
    if subprocess.check_output(git+['status','--porcelain'],text=True).strip():
        raise ValueError('The staging checkout has uncommitted changes')
    return git


def schedule_recipe(package, *, instrument=False):
    path=package/'llvm.spec'
    text=path.read_text()
    cmake='\ncmake '+chr(92)+'\n'
    if text.count(cmake)!=1 or '\n%description\n' not in text or 'LLVM_BUILD_INSTRUMENTED=IR' in text:
        raise ValueError('Review the changed packaging recipe before preparing offline stages')
    adapter=package/'offline-build-jobs.py'
    if adapter.exists():
        raise ValueError('A staging scheduling adapter is already present')
    number=next((i for i in range(1299,1400) if not re.search(rf'(?i)\bsource{i}\b',text)),None)
    if number is None:
        raise ValueError('No unused Source number for the staging scheduling adapter')
    files = [str(path), str(adapter)]
    preview = ''
    if instrument:
        remaining = [i for i in range(number + 1, 1400) if not re.search(rf'(?i)\bsource{i}\b', text)]
        if len(remaining) < 2:
            raise ValueError('No unused Source numbers for the G4 flag preview')
        reference = package / 'offline-g4-reference.txt'
        checker = package / 'profile_flags.py'
        reference.write_text(text)
        shutil.copy2(SKILL / 'scripts' / checker.name, checker)
        files.extend((str(reference), str(checker)))
        reference_no, checker_no = remaining[:2]
        text = text.replace('\n%description\n',
                            f'\nSource{reference_no}: {reference.name}\n'
                            f'Source{checker_no}: {checker.name}\n'
                            'BuildRequires: compiler-rt\n\n%description\n', 1)
        preview = (f'\ninstall -m 0644 "%{{SOURCE{checker_no}}}" "$PWD/offline-schedule/{checker.name}" || exit 1'
                   f'\nexport PROFILE_G4_SPEC="%{{SOURCE{reference_no}}}"'
                   '\nexport PROFILE_G4_DEFINES="%{?_offline_g4_preview_defines}"')
    # RPM's environment can already contain CFLAGS. Both offline stages
    # deliberately take the starting flags from the same project RPM macros.
    text = text.replace('\n%build\n',
                        '\n%build\nexport PROFILE_RPM_OPTFLAGS="%{optflags}"\n'
                        'export CFLAGS="$PROFILE_RPM_OPTFLAGS" CXXFLAGS="$PROFILE_RPM_OPTFLAGS" '
                        'FFLAGS="$PROFILE_RPM_OPTFLAGS"\n', 1)
    text=text.replace('\n%description\n', f'\nSource{number}: {adapter.name}\n\n%description\n',1)
    wrapper=(
        '\nmkdir -p "$PWD/offline-schedule" || exit 1\n'
        f'install -m 0755 "%{{SOURCE{number}}}" "$PWD/offline-schedule/cmake" || exit 1\n'
        'export PATH="$PWD/offline-schedule:$PATH"\n'
        'export PROFILE_JOBS=%{mlgo_build_jobs}\n'
        'export PROFILE_THINLTO_JOBS=%{mlgo_build_jobs}\n'
        'export PROFILE_LINK_JOBS=1' + preview
    )
    ir='    -DLLVM_BUILD_INSTRUMENTED=IR '+chr(92)+'\n' if instrument else ''
    path.write_text(text.replace(cmake,wrapper+cmake+ir))
    shutil.copy2(SKILL/'scripts/build_jobs.py',adapter)
    return files


def stage_ir(checkout):
    git=scratch_git(checkout,'g1')
    files=schedule_recipe(checkout/'packaging',instrument=True)
    subprocess.run(git+['add','--',*files],check=True)
    subprocess.run(git+['commit','-m','Prepare the local IR instrumentation build'],check=True,stdout=subprocess.DEVNULL)
    return {'checkout':str(checkout),'instrumentation':'IR'}


def stage_profile(checkout, project, profdata, llvm_version=None):
    """Install one temporary PGO-only Source in the private G4 checkout."""
    git=scratch_git(checkout,'g4')
    package=checkout/'packaging'
    selection=package/'llvm-profiles.manifest'
    version=manifest.spec_version(package/'llvm.spec')
    if llvm_version is not None and version != llvm_version:
        raise ValueError('G4 recipe Version differs from the generation version')
    with tempfile.TemporaryDirectory(dir=package,prefix='.g4-profile-') as tmp:
        staged=Path(tmp)/f'{project}-clang.profdata.xz'
        identity=manifest.pack(profdata,staged)
        files=schedule_recipe(package)
        doc={'format':1, 'llvm_version':version,
             'profiles':[{'project':project,'pgo':True,'bolt':False,'profdata':identity}]}
        staged.replace(package/staged.name)
    write_json(selection,doc)
    subprocess.run(git+['add','--',*files,str(selection),str(package/identity['file'])],check=True)
    subprocess.run(git+['commit','-m','Stage the local PGO-only build input'],check=True,stdout=subprocess.DEVNULL)
    return identity


def argument_parser():
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest='command',required=True)
    train=sub.add_parser('training')
    train.add_argument('--output',type=Path,required=True)
    snap=sub.add_parser('snapshot')
    snap.add_argument('--workspace',type=Path,required=True)
    snap.add_argument('--project',choices=PROJECTS,required=True)
    snap.add_argument('--snapshot',required=True)
    snap.add_argument('--metadata-only',action='store_true')
    config=sub.add_parser('configure')
    config.add_argument('--workspace',type=Path,required=True)
    config.add_argument('--name',required=True)
    config.add_argument('--email',required=True)
    config.add_argument('--t-snapshot',required=True)
    config.add_argument('--d-snapshot',required=True)
    ir=sub.add_parser('stage-ir')
    ir.add_argument('--checkout',type=Path,required=True)
    profile=sub.add_parser('stage-pgo')
    profile.add_argument('--checkout',type=Path,required=True)
    profile.add_argument('--project',choices=PROJECTS,required=True)
    profile.add_argument('--profdata',type=Path,required=True)
    profile.add_argument('--llvm-version')
    return cli


def main():
    parser=argument_parser()
    args=parser.parse_args()
    try:
        if args.command=='training':
            result=train_inputs(args.output.resolve())
        elif args.command=='snapshot':
            result=snapshot_inputs(args.workspace.resolve(),args.project,args.snapshot,args.metadata_only)
        elif args.command=='configure':
            result=configure(args.workspace.resolve(),args.name,args.email,args.t_snapshot,args.d_snapshot)
        elif args.command=='stage-ir':
            result=stage_ir(args.checkout.resolve())
        else:
            result=stage_profile(args.checkout.resolve(),args.project,args.profdata.resolve(),args.llvm_version)
        print(json.dumps(result,indent=2))
    except (RuntimeError,OSError,ValueError,KeyError,subprocess.SubprocessError) as error:
        parser.exit(1,f'STOP: {error}\n')


if __name__=='__main__':
    main()
