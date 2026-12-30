"""Locate and identify an installed GCC C++ include tree independently of its prefix."""
import hashlib
from pathlib import Path


def include_tree(path):
    path = Path(path).resolve(strict=True)
    candidates = [path] if (path / 'vector').is_file() else list(
        path.glob('usr/lib*/gcc/*/*/include/c++'))
    candidates = [p for p in candidates if (p/'vector').is_file() and
                  (p/'bits/stl_vector.h').is_file()]
    if len(candidates) != 1:
        raise ValueError(f'Expected one complete C++ include tree under {path}')
    return candidates[0]


def header_identity(directory):
    root = include_tree(directory)
    digest = hashlib.sha256()
    count = 0
    for entry in sorted(root.rglob('*')):
        if entry.is_symlink() and (not entry.resolve(strict=True).is_relative_to(root)
                                   or not entry.is_file()):
            raise ValueError(f'Unsupported header symlink: {entry}')
        if not entry.is_file():
            continue
        name = entry.relative_to(root).as_posix().encode('utf-8')
        digest.update(len(name).to_bytes(8, 'big'))
        digest.update(name)
        with entry.open('rb') as stream:
            digest.update(hashlib.file_digest(stream, 'sha256').digest())
        count += 1
    return {'headers_sha256': digest.hexdigest(), 'header_count': count}
