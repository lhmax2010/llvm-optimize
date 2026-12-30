import json
from exact247 import *
import corpus_e6 as core
import traceback,sys
orig_compile=core.compile_db
orig_configure=core.configure
def run_graph(env,tree,mount,folder,cfg):
 label=folder.name
 (env/mount.lstrip("/")).mkdir(parents=True,exist_ok=True)
 log=worker_log(1258156 if label=='coreclr' else 1258155,label).read_text(errors='replace')
 def cmd(index,*words,here=mount):
  proc=launch(env,tree,mount,here,folder,['--setenv','TMPDIR','/tmp','--setenv','HOME','/tmp','--setenv','LLVM','1','--setenv','PYTHONDONTWRITEBYTECODE','1'])
  return captured([*proc,*words],folder/(index+'.log'))
 if label=='fluoride':
  (tree/'.floss/staging/external').mkdir(exist_ok=True,parents=True)
  (tree/'.floss/output').mkdir(exist_ok=True,parents=True)
  for raw in log.splitlines():
   if '] + ln -sf ' in raw and '.floss/staging/' in raw:
    _,_,src,dst=shlex.split(raw.split('] + ')[1])
    assert src.startswith(mount) and dst.startswith('.floss/staging/') and '..' not in dst
    link=tree/dst
    if not link.is_symlink():link.symlink_to(posixpath.relpath(src,posixpath.dirname(mount+'/'+dst)))
  gn=next(shlex.split(raw.split('] + ')[1]) for raw in log.splitlines() if '] + gn gen ' in raw)
  cmd('gn',*gn)
  build=gn[-1]
  data=cmd('compdb','ninja','-t','compdb',here=build)
  save(folder/'db.json',json.loads(data))
 elif label=='emulator-kernel':
  file=tree/'Makefile'
  file.write_text(re.sub(r'^EXTRAVERSION.*','EXTRAVERSION = -x86_64',file.read_text(),count=1,flags=re.M))
  make=['make','-j2','ARCH=x86_64']
  cmd('defconfig',*make,'tizen_emul_defconfig')
  cmd('prepare',*make,'prepare')
  db=[]
  for part in ("kernel","mm","fs","lib"):
   src=[x.relative_to(tree).as_posix() for x in sorted((tree/part).glob('*.c')) if x.stat().st_size>1024 and 'test' not in x.stem]
   text=(folder/("kbuild-"+part+".log")).read_text() if (folder/("kbuild-"+part+".log")).is_file() else cmd("kbuild-"+part,*make,'-n','V=1',*[s[:-1]+'o' for s in src])
   for line in text.splitlines():
    for item in re.findall(r'(?:^|;|&&)\s*(clang\s+[^;]+?\.c)(?:\s*;|$)',line):
     args=shlex.split(item)
     if '-c' in args and args[-1] in src:
      db.append(dict(directory=mount,arguments=args,file=args[-1]))
  save(folder/'db.json',db)
 else:
  if label=="coreclr":
   cfg=cfg[:1]
   (tree/"artifacts/obj").mkdir(parents=True,exist_ok=True)
   cmd("copy-version","bash","eng/native/version/copy_version_files.sh")
   cfg[0][1][:]=["-DCDAC_BUILD_TOOL_BINARY_PATH=" if arg.startswith("-DCDAC_BUILD_TOOL_BINARY_PATH=") else arg for arg in cfg[0][1]]
  if label=="grpc" and not (folder/"patched").exists():
   for patch in ("support_lib64_directory.patch","disable_download_archive_sse2_option.patch"):
    guarded("git","-C",tree,"apply","packaging/"+patch)
   (folder/"patched").touch()
  if label=="grpc":cfg[0][1].append("-DgRPC_DOWNLOAD_ARCHIVES=OFF")
  if (tree/"cmake/build/compile_commands.json").is_file():return
  orig_configure(env,tree,mount,folder,cfg)
def rows(tree,mount):
 folder=tree.parent
 if folder.name not in ('fluoride','emulator-kernel'):
  yield from orig_compile(tree,mount)
  return
 for entry in load(folder/'db.json'):
  args=entry.get("arguments") or shlex.split(entry["command"])
  if not args or not re.fullmatch(r'(?:.*/)?(?:g\+\+|gcc|clang\+\+|clang)',args[0]) or '-c' not in args:continue
  cwd=entry['directory']
  src=posixpath.normpath(posixpath.join(cwd,entry['file']))
  if not src.startswith(mount+'/'): continue
  if folder.name=='emulator-kernel':
   args=[x for x in args if not x.startswith(('-Wp,-M','-fplugin','-fpass-plugin'))]
  yield dict(cwd=cwd,source=src,argv=args)
def checkroot(folder,log,n):
 info=load(folder/'root-receipt.json')
 assert info==load(sandbox/(folder.name+'-rpms.json')) and set(info)==set(installed(log))
 return folder/'rpmroot'
def pin(folder,project,revision):
 tree=folder/'source'
 assert run("git","-C",tree,"rev-parse","HEAD",capture_output=True,text=True).stdout.strip()==revision
 return tree
core.exact_root=checkroot
core.source_checkout=pin
core.compile_db=rows
core.configure=run_graph
core.launch_orig=core.launch
def launch247(*args,**kwargs):
 cmd=core.launch_orig(*args,**kwargs)
 return cmd[:-1]+['--setenv','TMPDIR','/tmp','--']
core.launch=launch247
import screen247
screen247.install(core)
if __name__=='__main__':
 plans=load(evidence/'package-selection.json')['rows']
 for plan in plans:
  name=plan['package']
  if len(sys.argv)>1 and name not in sys.argv[1:]:continue
  if (evidence/(name+'-corpus.json')).is_file():continue
  entry=next(x for x in load(evidence/'workload.json')['rank'] if x['package']==name)
  try:
   ready,heldout=core.select(entry,plan['train'])
   print(name,len(ready),len(heldout),flush=True)
  except Exception:traceback.print_exc()
 if all((evidence/(x['package']+'-corpus.json')).exists() for x in plans):core.main()
