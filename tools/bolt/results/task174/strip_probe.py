import hashlib
import importlib.util
import json
import mmap
from pathlib import Path
import re
import shutil
import subprocess
import sys

A=Path(__file__).resolve().parent
W=A.parents[1]
META=json.loads((W/"archive/task166/C/variants.json").read_text())
V3=W/"archive/task160/run/G-profiles/clang-bolt-qualified"
TOOL=A/"tools/g4/llvm-strip"
def digest(p):
    with p.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

spec=importlib.util.spec_from_file_location('product',A/'clang-bolt-helper.py')
module=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=module
spec.loader.exec_module(module)

def inspect(path,folder,side):
    for opt,key in [('-lW','program'),('-SW','sections')]:
        x=subprocess.run(['/usr/bin/readelf', opt,str(path)],capture_output=True,text=True, check=True)
        (folder/f'{side}-{key}.txt').write_text(x.stdout+x.stderr)
    elf=module.ELF(path)
    with path.open('rb') as handle, mmap.mmap(handle.fileno(),0,access=mmap.ACCESS_READ) as mm:
        loads=[dict(index=i,header=list(p),file_sha256=hashlib.sha256(mm[p[2]:p[2]+p[5]]).hexdigest())
               for i,p in enumerate(elf.phdrs) if p[0]==1]
        sections={name: {'header': list(sec),'sha256': hashlib.sha256(mm[sec[4]:sec[4]+sec[5]]).hexdigest() if sec[1]!=8 else None}
                  for name,sec in zip(elf.names,elf.sections)}
    elf.close()
    return {'sha256':digest(path),'bytes':path.stat().st_size,'loads':loads,'sections':sections,
            'gate_layout':module.strip_layout(path)}

def byte_ranges(a,b):
    start=None
    for lo in range(0,len(a),65536):
        aa,bb=a[lo:lo+65536],b[lo:lo+65536]
        if aa==bb:
            if start is not None:
                yield start,lo
                start=None
            continue
        for i,(x,y) in enumerate(zip(aa,bb),lo):
            if x!=y and start is None:
                start=i
            elif x==y and start is not None:
                yield start,i
                start=None
    if start is not None:
        yield start,len(a)

def compare_bytes(before,after,m,n):
    changes=[]
    with before.open('rb') as f, after.open('rb') as g, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as a, mmap.mmap(g.fileno(),0,access=mmap.ACCESS_READ) as b:
        for p,q in zip(m['loads'],n['loads']):
            if p['file_sha256']==q['file_sha256']:
                continue
            _,_,po,pva,_,psz,_,_=p['header']
            _,_,qo,qva,_,qsz,_,_=q['header']
            if pva!=qva:
                changes.append({'load':p['index'],'before_header':p['header'],'after_header':q['header'],'alignment':'different virtual bases'})
                continue
            left,right=a[po:po+min(psz,qsz)],b[qo:qo+min(psz,qsz)]
            def sections(ent,lo,hi):
                result=[]
                for name,s in ent['sections'].items():
                    h=s['header']
                    if h[1]!=8 and lo<h[4]+h[5] and hi>h[4]:
                        result.append(name)
                return result
            count=0
            ranges=[]
            for x,y in byte_ranges(left,right):
                count+=y-x
                ranges.append({'before_file':[po+x,po+y],'after_file':[qo+x,qo+y],'virtual':[pva+x,pva+y],
                  'before_hex_prefix':left[x:min(y,x+32)].hex(),'after_hex_prefix':right[x:min(y,x+32)].hex(),
                  'before_sections':sections(m,po+x,po+y),'after_sections':sections(n,qo+x,qo+y)})
            row={'load':p['index'],'before_header':p['header'],'after_header':q['header'],
                 'mismatched_overlap_bytes':count,'changed_ranges':ranges}
            if psz!=qsz:
                old_tail=a[po+min(psz,qsz):po+psz]; new_tail=b[qo+min(psz,qsz):qo+qsz]
                row['unmatched_tail']={'before_bytes':len(old_tail),'after_bytes':len(new_tail),
                    'before_sha256':hashlib.sha256(old_tail).hexdigest(),'after_sha256':hashlib.sha256(new_tail).hexdigest(),
                    'before_sections':sections(m,po+min(psz,qsz),po+psz),'after_sections':sections(n,qo+min(psz,qsz),qo+qsz)}
            changes.append(row)
    return changes

def main():
    identity={}
    loader=META['V3']['loader']
    libpath=':'.join([*META['V3']['library_path'],str(TOOL.parent)])
    driver=[loader,'--inhibit-cache','--library-path',libpath,'--argv0',str(TOOL),str(TOOL)]
    proc=subprocess.run([*driver,'--version'],capture_output=True,text=True,check=True)
    for name,p in [('V3',V3),('V1',Path(META['V1']['clang']))]:
        f=A/name
        f.mkdir(exist_ok=False)
        assert digest(p)==META[name]['sha256']
        r=inspect(p,f,'before')
        try:
            e=module.ELF(p)
            e.audit()
            precheck='PASS'
        except module.GateError as err:
            precheck=str(err)
        finally:
            e.close()
        cand=f/'clang.candidate'
        shutil.copy2(p,cand)
        argv=[*driver,'--strip-all',str(cand)]
        child=subprocess.run(argv,capture_output=True,text=True)
        (f/'strip.txt').write_text(child.stdout+child.stderr)
        child.check_returncode()
        s=inspect(cand,f,'after')
        try:
            module.verify_strip_layout(p,cand)
            verdict='PASS'
        except module.GateError as err:
            verdict=str(err)
        delta=compare_bytes(p,cand,r,s)
        identity[name]={'input':str(p),'strip_argv':argv,'prestrip_audit':precheck,
          'before':r,'after':s,'gate':verdict,'changes':delta}
        (f/'comparison.json').write_text(json.dumps(identity[name],indent=2)+'\n')
        print(name,precheck,verdict,[(d['load'],d.get('mismatched_overlap_bytes')) for d in delta],flush=True)
    (A/'strip-probe.json').write_text(json.dumps({'tool':str(TOOL),'sha256':digest(TOOL),
      'version':proc.stdout,'qb_tool_sha256':'722d80ef5cf3201d5a91e642fb8b5038998228a2dea45d1e77d952df6ea099f9',
      'variants':{k:{f:v[f] for f in ('prestrip_audit','gate','input')} for k,v in identity.items()}},indent=2)+'\n')

if __name__=='__main__':
    main()
