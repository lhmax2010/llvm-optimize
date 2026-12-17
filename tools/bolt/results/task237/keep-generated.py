"""Retain only generated inputs referenced by the fixed .ii corpus."""
from pathlib import Path
import hashlib
import json
import re
import shutil

root = Path.cwd()
out = root / 'chromium/out.chrome.tz_v11.0.standard.x86_64'
report = root.parent / 'report/tools/bolt/results/task237'
inputs = json.loads((root / 'chromium-inputs.json').read_text())
keep = root / 'generated-headers'
paths = set()
for row in inputs:
    with Path(row['path']).open('rb') as stream:
        for line in stream:
            if not line.startswith(b'# '):
                continue
            marker = re.match(rb'# \d+ "(?:[^"]*?/out\.chrome\.tz_v11\.0\.standard\.x86_64/)?(gen/[^"]+)"', line)
            if marker:
                paths.add(marker[1].decode())
assert paths, 'No generated headers found in the fixed .ii corpus'

rows = []
for name in sorted(paths):
    source = (out / name).resolve()
    assert source.is_relative_to(out.parent.resolve()) and source.is_file(), name
    if not source.is_relative_to((out / 'gen').resolve()):
        continue
    name = str(source.relative_to(out.resolve()))
    dest = keep / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest)
    with dest.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    rows.append({'path': name, 'bytes': dest.stat().st_size, 'sha256': sha})

shutil.copyfile(out / 'args.gn', report / 'a1-args.gn')
(report / 'generated-headers.json').write_text(json.dumps(rows, indent=2) + '\n')
shutil.copyfile(root / 'chromium-inputs.json', report / 'chromium-inputs.json')
assert out.parent == root / 'chromium' and not out.is_symlink()
shutil.rmtree(out)
print(f'Retained {len(rows)} generated input files, removed temporary GN build output.')
