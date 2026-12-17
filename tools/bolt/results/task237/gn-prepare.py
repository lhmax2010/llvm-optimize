import re,shlex,subprocess,json
from pathlib import Path
p=Path('../../task236/local/1260642/x86_64/chromium.txt')
lines=p.read_text(errors='replace').splitlines()
run=next(s for s in lines if ' + ./tizen_src/build/gn_chromiumefl.sh ' in s)
argv=shlex.split(run.split(' + ',1)[1])
opts={}
for line in lines[:lines.index(run)]:
 m=re.match(r'^\[\s*\d+s\] \+ (.*)$',line)
 if not m:continue
 try:tokens=shlex.split(m[1])
 except ValueError:continue
 for token in tokens:
  if token.startswith(('CFLAGS=','CXXFLAGS=','LDFLAGS=')):
   k,v=token.split('=',1);opts[k]=v
Path('gn-argv.json').write_text(json.dumps(dict(argv=argv,exported=opts),indent=2)+'\n')
with Path('gn.log').open('w') as f:
 subprocess.run(['bash','root-exec.sh','/usr/bin/env',*[f'{k}={v}' for k,v in opts.items()],*argv],stdout=f,stderr=subprocess.STDOUT,check=True)
