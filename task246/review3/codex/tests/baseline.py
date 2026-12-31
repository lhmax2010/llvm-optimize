"""Build a private GCC 14.2 include overlay using the configured S0 headers."""
from pathlib import Path
import os, subprocess
from run import includes, v4

def git(*args):
    return subprocess.check_output(
        ['git', '-C', str(v4.parent), *args],
        env=dict(os.environ,GIT_ALLOW_PROTOCOL='file',GIT_OPTIONAL_LOCKS='0'))

base=includes['base']
s0=includes['s0']
base.mkdir(exist_ok=True)
for d,dirs,files in os.walk(s0):
    for name in files:
        f=Path(d)/name
        dst=base/f.relative_to(s0)
        dst.parent.mkdir(parents=True,exist_ok=True)
        if not dst.exists() and not dst.is_symlink():
            dst.symlink_to(f.resolve())
paths=git('diff','--name-only','49c5060508c','0d24f8c06f5','--','libstdc++-v3/include')
for path in paths.decode().splitlines():
    name=path.split('include/',1)[1].removeprefix('std/')
    dst=base/name
    content=git('show','49c5060508c:'+path)
    if dst.is_symlink():
        dst.unlink()
    dst.parent.mkdir(parents=True,exist_ok=True)
    dst.write_bytes(content)
