"""Compare the RPM inventories and ELF bytes of completed package builds."""
import argparse
import hashlib
import json
import mmap
from pathlib import Path
from itertools import combinations
import shutil
import struct
import subprocess as sp
import tempfile

from repository import local

out=local.parent/'report/tools/bolt/results/task230'
checks=out/'correctness'
variants=('T-B0','T-B1','T-B3')
compiler_packages={'llvm','llvm-devel','libllvm','llvm-static-devel','clang','clang-devel','lldb','lldb-devel',
                   'libomp','libomp-devel','compiler-rt','python-clang'}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def bounds(data, off, count):
    if off>len(data) or count>len(data)-off:
        raise ValueError('ELF range exceeds the file')
    return data[off:off+count]

def elf(data):
    if bytes(data[:4])!=b'\x7fELF':return None
    kind,encoding=data[4],data[5]
    assert kind in (1,2) and encoding in (1,2)
    endian='<' if encoding==1 else '>'
    wide=kind==2
    shape=endian+('HHIQQQIHHHHHH' if wide else 'HHIIIIIHHHHHH')
    typ,machine,version,entry,phoff,shoff,flags,ehsize,phsize,phnum,shsize,shnum,shstr=struct.unpack_from(shape,data,16)
    secshape=endian+('IIQQQQIIQQ' if wide else 'IIIIIIIIII')
    def read_section(i):
        return struct.unpack_from(secshape,data,shoff+shsize*i)
    if shoff and shnum==0:shnum=read_section(0)[5]
    if shoff and shstr==65535:shstr=read_section(0)[6]
    if phnum==65535:phnum=read_section(0)[7]
    sections={}
    if shnum:
        strings=read_section(shstr)
        names=bytes(bounds(data,strings[4],strings[5]))
        for i in range(1,shnum):
            start,ident,attr,addr,off,size,*_=read_section(i)
            if not attr & 2:continue
            end=names.find(b'\0',start)
            name=names[start:end].decode('ascii',errors='backslashreplace')
            if name in sections:name=f'{name}#{i}'
            # NOBITS is a zero-filled memory extent, with no file payload.
            sections[name]=dict(address=addr,size=size,flags=attr,type=ident,
                                sha256=None if ident==8 else sha(bounds(data,off,size)))
    segments=[]
    for i in range(phnum):
        shape=endian+('IIQQQQQQ' if wide else 'IIIIIIII')
        hdr=struct.unpack_from(shape,data,phoff+i*phsize)
        if wide:tag,perm,off,addr,_,filesz,memsz,align=hdr
        else:tag,off,addr,_,filesz,memsz,perm,align=hdr
        if tag==1:segments.append(dict(address=addr,filesz=filesz,memsz=memsz,permissions=perm,
                                      alignment=align,sha256=sha(bounds(data,off,filesz))))
    return dict(entry=entry,elf_class=kind,machine=machine,segments=segments,alloc_sections=sections)

def extract(path,target):
    with sp.Popen(['rpm2cpio',path],stdout=sp.PIPE) as rpm:
        sp.run(['cpio','-idm','--quiet','--no-absolute-filenames'],stdin=rpm.stdout,cwd=target,check=True)
        rpm.stdout.close()
        assert rpm.wait()==0

def ar(data):
    if bytes(data[:8]) != b'!<arch>\n':return {}
    at=8
    names=b''
    counts={}
    entries={}
    while at+60 <= len(data):
        header=bytes(data[at:at+60]); at+=60
        assert header[-2:]==b'`\n'
        label=header[:16].decode('ascii').rstrip()
        size=int(header[48:58])
        member=bounds(data,at,size)
        at+=size + size%2
        if label=='//':
            names=bytes(member)
            continue
        if label.startswith('#1/'):
            n=int(label[3:])
            label=bytes(member[:n]).rstrip(b'\0').decode('utf-8','backslashreplace')
            member=member[n:]
        elif label.startswith('/') and label[1:].isdigit():
            start=int(label[1:])
            stop=names.find(b'/\n',start)
            label=names[start:stop].decode('utf-8','backslashreplace')
        else:label=label.removesuffix('/')
        parsed=elf(member)
        if parsed is not None:
            counts[label]=counts.get(label,0)+1
            entries[f'{label}#{counts[label]}']=parsed
    assert at==len(data) or at==len(data)+1
    return entries

def inventory(row,target):
    p=row['path']
    raw=sp.check_output(['rpm','-qp','--qf',
        '[%{FILENAMES}\t%{FILEMODES}\t%{FILEDIGESTS}\t%{FILELINKTOS}\t%{FILEMTIMES}\n]',p],text=True)
    files={}
    for ln in raw.splitlines():
        path,mode,digest,link,modified=ln.split('\t',4)
        files[path]={'mode':int(mode),'digest':digest,'link':link,'mtime':int(modified)}
    extract(p,target)
    items={}
    for path in sorted(files):
        f=target/path.lstrip('/')
        if f.is_symlink() or not f.is_file() or not f.stat().st_size or not f.resolve().is_relative_to(target):
            continue
        with f.open('rb') as file:
            with mmap.mmap(file.fileno(),0,access=mmap.ACCESS_READ) as data:
                parsed=elf(data)
                if parsed is not None:items[path]=parsed
                for name,v in ar(data).items():
                    items[f'{path}({name})']=v
                if data[:8]==b'!<thin>\n':
                    raise RuntimeError(f'References from thin archive were not resolved: {path}')
    return files,items

def compare_packages(left,right):
    a=left['packages']; b=right['packages']
    unexpected={}
    compiler={}
    for key in sorted(a.keys() | b.keys()):
        x=a.get(key); y=b.get(key)
        if x==y:continue
        target=compiler if (x or y)['name'] in compiler_packages else unexpected
        target[key]=[x,y]
    return dict(non_llvm_changes=unexpected, llvm_changes=compiler, same_non_llvm=not unexpected,
                identical_build_config=left['config_sha256']==right['config_sha256'],
                identical_source=left['source_sha256']==right['source_sha256'])

def compare_elf(a,b):
    result={}
    for name in sorted(a.keys()|b.keys()):
        x,y=a.get(name),b.get(name)
        if x==y:continue
        if not x or not y:
            result[name]=dict(kind='ELF path mismatch', left_present=bool(x),right_present=bool(y))
            continue
        xs=x['alloc_sections'];ys=y['alloc_sections']
        changes={sec:[xs.get(sec),ys.get(sec)] for sec in sorted(xs.keys()|ys.keys()) if xs.get(sec)!=ys.get(sec)}
        seg_change=x['segments']!=y['segments']
        entry=x['entry']!=y['entry']
        if set(changes)=={'.note.gnu.build-id'} and not entry and len(x['segments'])==len(y['segments']):
            kind='only loaded section difference is the build ID'
        elif not changes and seg_change:
            kind='load segment differs outside named allocated sections'
        else:kind='allocated ELF content or layout difference'
        result[name]=dict(kind=kind,changed_sections=changes,entry_changed=entry,
                          segment_delta={'left':x['segments'],'right':y['segments']} if seg_change else None)
    return result

def compare(left,right):
    a=left['rpm_outputs'];b=right['rpm_outputs']
    ret=compare_packages(left,right)
    ret.update(only_left_rpms=sorted(a.keys()-b.keys()),only_right_rpms=sorted(b.keys()-a.keys()),
               outputs={})
    for pkg in sorted(a.keys()&b.keys()):
        with tempfile.TemporaryDirectory(dir=local/'packages') as tmp:
            r=Path(tmp)
            (r/'left').mkdir();(r/'right').mkdir()
            aa,ea=inventory(a[pkg],r/'left')
            ab,eb=inventory(b[pkg],r/'right')
        delta={}
        for k in sorted(aa.keys()&ab.keys()):
            mm={s:[aa[k][s],ab[k][s]] for s in aa[k] if aa[k][s]!=ab[k][s]}
            if mm:delta[k]=mm
        ret['outputs'][pkg]=dict(paths_left=len(aa),paths_right=len(ab),left_elfs=len(ea),right_elfs=len(eb),
            same_rpm_sha256=a[pkg]['sha256']==b[pkg]['sha256'],only_left=sorted(aa.keys()-ab.keys()),
            only_right=sorted(ab.keys()-aa.keys()), file_record_changes=delta, elf_changes=compare_elf(ea,eb))
    return ret

def main():
    p=argparse.ArgumentParser()
    p.add_argument('package')
    p.add_argument('round',type=int)
    p.add_argument('--with-bolt',action='store_true')
    args=p.parse_args()
    names=variants if args.with_bolt else (variants[0],variants[-1])
    rows={v:json.loads((out/'builds'/args.package/f'{args.round:02d}-{v}.json').read_text()) for v in names}
    assert all(r['status']=='PASS' for r in rows.values())
    result={}
    for baseline,candidate in combinations(names,2):
        d=compare(rows[baseline],rows[candidate])
        label=f'{candidate}/{baseline}'
        result[label]=d
        print(args.package,args.round,label, 'non-LLVM difference',len(d['non_llvm_changes']), 'ELF differences',
              sum(len(info['elf_changes']) for info in d['outputs'].values()))
    target=checks/args.package/f'round-{args.round:02d}.json'
    target.parent.mkdir(exist_ok=True,parents=True)
    target.write_text(json.dumps(result,indent=2)+'\n')
    return int(any(not r['same_non_llvm'] or not r['identical_build_config'] or not r['identical_source']
                   for r in result.values()))

if __name__=='__main__':
    raise SystemExit(main())
