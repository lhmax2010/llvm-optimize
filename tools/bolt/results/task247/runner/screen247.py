from train_e6 import *
import prepare
prepare.source=source
prepare.work=work
def install(core):
 original=core.preprocess
 def checked(label,folder,tree,env,mount,row,index):
  if Path(row['source']).suffix not in ('.c','.cc','.cpp','.cxx','.C'):return None
  trial=original(label,folder,tree,env,mount,row,index)
  if trial is None:return None
  lang='cpp-output' if trial['language']=='c' else 'c++-cpp-output'
  if label=='emulator-kernel':trial['flags'].append('-Wno-unused-value')
  logs=evidence.parent/'logs'/'screen'
  logs.mkdir(parents=True,exist_ok=True)
  log=logs/(label+'-'+trial['source_sha256']+'.log')
  with log.open('wb') as err:
   status=sp.run([*prepare.sandbox(prepare.inside,'--tmpfs','/experiment','--ro-bind',trial['path'],'/experiment/input'),'/usr/bin/clang-22',*trial['flags'],'-x',lang,'-c','/experiment/input','-o','/dev/null'],stdout=err,stderr=err).returncode
  with (logs/(label+'.jsonl')).open('a') as f:
   import json
   print(json.dumps(dict(source=trial['source'],sha256=trial['source_sha256'],exit=status)),file=f)
  if status==0:return trial
 return setattr(core,'preprocess',checked)
