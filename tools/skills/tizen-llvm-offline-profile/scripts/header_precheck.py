#!/usr/bin/env python3
"""Replay the fixed task246 Clang panel before QB. No linked BOLT estimate."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess as sp
import tempfile

from libstdcxx_headers import header_identity, include_tree


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load(path):
    return json.loads(path.read_text())


def unpack(package, dest):
    dest.mkdir()
    # Extract a trusted, locally supplied devel RPM without installing it.
    with sp.Popen(['rpm2cpio', package], stdout=sp.PIPE) as proc:
        sp.run(['bwrap', '--unshare-net', '--die-with-parent', '--ro-bind', '/', '/',
                '--bind', dest, dest, '--chdir', dest, 'cpio', '-idmu', '--quiet',
                '--no-absolute-filenames'], stdin=proc.stdout, check=True)
        if proc.wait():
            raise ValueError('Cannot decode RPM')
    return include_tree(dest)


def normalize(raw):
    sym=raw.rsplit(";",1)[-1]
    sym=re.sub(r"/[0-9]+$","",sym)
    sym=re.sub(r"\.llvm\.[0-9]+$","",sym)
    return sym

# ELF64, x86_64. Relocated immediate fields are masked; unknown types are
# excluded along with their section's symbols rather than scored as changes.
WIDTH={0:0,1:8,2:4,3:4,4:4,9:4,10:4,11:4,12:2,13:2,14:1,15:1,16:8,
       17:8,18:8,19:4,20:4,21:4,22:4,23:4,24:8,25:8,26:4,27:8,28:8,
       29:8,30:8,31:8,32:4,33:8,34:4,35:0,36:8,37:8,38:8,41:4,42:4,43:4}

def codehashes(path):
    blob=path.read_bytes()
    if blob[:6]!=b"\x7fELF\x02\x01" or struct.unpack_from("<H",blob,18)[0]!=62:
        raise ValueError("Expected little-endian x86_64 ELF object")
    shoff=struct.unpack_from("<Q",blob,40)[0]
    size,count=struct.unpack_from("<HH",blob,58)
    if not count:
        count=struct.unpack_from("<Q",blob,shoff+32)[0]
    sections=[struct.unpack_from("<IIQQQQIIQQ",blob,shoff+i*size) for i in range(count)]
    exe={i:bytearray(blob[s[4]:s[4]+s[5]]) for i,s in enumerate(sections) if s[2]&4 and s[1]==1}
    unknown=set()
    for section in sections:
        if section[1] not in (4,9) or section[7] not in exe:
            continue
        target=exe[section[7]]
        for off in range(section[4],section[4]+section[5],section[9]):
            address,info=struct.unpack_from("<QQ",blob,off)
            n=WIDTH.get(info&0xffffffff)
            if n is None or address+n>len(target):
                unknown.add(section[7])
                continue
            target[address:address+n]=bytes(n)
    result=defaultdict(set)
    for section in sections:
        if section[1]!=2:continue
        names=sections[section[6]]
        for off in range(section[4],section[4]+section[5],section[9]):
            index,info,_,section_idx,start,length=struct.unpack_from("<IBBHQQ",blob,off)
            if (info&15)!=2 or not length or section_idx not in exe or section_idx in unknown:
                continue
            begin=names[4]+index
            name=blob[begin:blob.index(b"\0",begin)].decode(errors="replace")
            function=exe[section_idx][start:start+length]
            if name and len(function)==length:
                result[normalize(name)].add(hashlib.sha256(function).hexdigest())
    return {name:sorted(value) for name,value in result.items()}


def compare(before, after, weights, full, threshold):
    if not 0 <= threshold <= 1 or not full or not before or before.keys() != after.keys():
        raise ValueError('Invalid threshold, denominator or panel')
    totals = [0] * 5
    for path, x in before.items():
        y = after[path]
        if not x or not y:
            raise ValueError('Missing native code for ' + path)
        common = x.keys() & y.keys()
        changed = {n for n in common if x[n] != y[n]}
        counts = [len(common), len(changed), len(x.keys() ^ y.keys()),
                  sum(weights.get((path, n), 0) for n in common),
                  sum(weights.get((path, n), 0) for n in changed)]
        totals = [a + b for a, b in zip(totals, counts)]
    names, changed, unpaired, scored, delta = totals
    if not scored:
        raise ValueError('No comparable D weight')
    return dict(common_functions=names, changed_functions=changed,
                unpaired_functions=unpaired, comparable_weight=scored,
                changed_weight=delta, full_D_weight=full,
                changed_share_comparable=delta/scored, changed_share_full_D=delta/full,
                threshold=threshold, recommendation='REFRESH' if delta/scored > threshold
                else 'REVIEW_IDENTITY_AND_RUN_GATES')


def replay(args, scratch):
    task = args.task246.resolve()
    root = task.parent
    rec = task/'report/tools/bolt/results/task246'
    base = load(rec/'replay-inputs.json')
    selected = load(rec/'tu-selection.json')
    source = root/base['source']
    here = task/'data/replay'
    driver = here/'g4-bootstrap/usr/bin/clang-22'
    gen = scratch/'build-pgo'
    shutil.copytree(here/'build-pgo', gen, symlinks=True, ignore=shutil.ignore_patterns('artifacts'))
    (gen/'artifacts').mkdir()
    plan = root/base['historical_archive']
    for field, path in [('driver', driver), ('historical_argv', plan),
                        ('profile', gen/'pgo-profiles/clang.profdata')]:
        if sha(path) != base[field+'_sha256']:
            raise ValueError('Changed replay input: ' + field)
    records = {t['index']:t for t in load(plan)}
    panel = [records[t['g4_index']] for t in selected['selected']]
    if len(panel) != 60 or len({t['source'] for t in panel}) != 60:
        raise ValueError('Expected 60 distinct sources')
    with (rec/'tu-weighted-functions.tsv').open() as f:
        weights = {(r['source'],r['normalized_function']):int(r['branch_weight'])
                   for r in csv.DictReader(f, delimiter='\t')}
    canonical = str(Path(base['build_namespace']).parent)
    prefix = base['header_bind']
    launcher = ['bwrap','--unshare-net','--die-with-parent','--ro-bind',root/base['base_runtime'],'/',
                '--ro-bind',here/'anchor',canonical]
    for name in ('llvm','clang','mlgo_verify_assets','compiler-rt','lld','lldb','openmp','clang-tools-extra'):
        if (source/name).is_dir():
            launcher += ['--ro-bind',source/name,canonical+'/'+name]
    launcher += ['--bind',gen,base['build_namespace'],'--ro-bind',driver,'/usr/bin/clang-22',
                 '--dev','/dev','--proc','/proc','--chdir',base['build_namespace']]
    trees = {'R':include_tree(task/'data/R/root'/prefix)}
    for i, arg in enumerate(args.headers):
        path = arg.resolve(strict=True)
        trees[f'candidate{i+1}'] = (include_tree(path) if path.is_dir()
                                    else unpack(path,scratch/f'rpm{i}'))
    results = {}
    for tag, tree in trees.items():
        def compile_one(tu):
            name = f"{tag}-{tu['index']:05}"
            obj = gen/'artifacts'/(name+'.o')
            argv = tu['argv'].copy()
            argv[argv.index('-o')+1] = 'artifacts/'+obj.name
            argv.append('-ffat-lto-objects')
            if '-ffunction-sections' not in argv:
                argv.append('-ffunction-sections')
            log = args.log_dir/(name+'.log')
            with log.open('wb') as stream:
                sp.run([*launcher,'--ro-bind',tree,'/'+prefix,*argv],stdout=stream,
                       stderr=stream,timeout=360,check=True)
            warnings = set(re.findall(r'hash mismatch\) (.+?) Hash =',log.read_text(errors='replace')))
            code = codehashes(obj)
            obj.unlink()
            return tu['source'].removeprefix(canonical+'/'),code,warnings

        with ThreadPoolExecutor(args.jobs) as pool:
            rows = list(pool.map(compile_one,panel))
        code = {p:h for p,h,_ in rows}
        names = set().union(*(w for _,_,w in rows))
        if tag == 'R':
            reference = code
            reference_names = names
        result = compare(reference,code,weights,selected['denominator_all_branch_record_weight'],
                         args.threshold)
        result.update(header_identity(tree))
        result.update(tus=len(rows), pgo_mismatch_unique=len(names),
                      pgo_new=len(names-reference_names), pgo_lost=len(reference_names-names))
        results[tag] = result
    return dict(inputs=base, candidates=[str(p) for p in args.headers], results=results)


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task246',type=Path,required=True)
    parser.add_argument('--headers',type=Path,action='append',required=True,
                        help='C++ include directory, sysroot or trusted local RPM. Repeat for more sets.')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--log-dir',type=Path,required=True)
    parser.add_argument('--jobs',type=int,choices=range(1,5),default=1)
    parser.add_argument('--threshold',type=float,default=.05)
    return parser


def main():
    parser = argument_parser()
    args = parser.parse_args()
    if not 0 <= args.threshold <= 1 or args.output.exists():
        parser.error('Use a threshold in [0,1] and a new output path')
    args.log_dir = args.log_dir.resolve()
    args.log_dir.mkdir(parents=True,exist_ok=True)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.log_dir) as scratch:
        result = replay(args,Path(scratch))
    with args.output.open('x') as stream:
        json.dump(result,stream,indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
