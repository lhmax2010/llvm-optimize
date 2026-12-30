import g2_log,os
from acquire import DATA,OUT
import probe,sys,json,shutil,subprocess,re
from pathlib import Path
out=DATA/'g3'
r=OUT/'r-codex'
def execute(group,h,suite):
    root=out/('run-'+group)
    root.mkdir(exist_ok=True)
    def case(tag,source,std=23,opts=(),run=False):
        probe.admit()
        if isinstance(source,Path):
            text=source.read_text()
        else:text=source
        (root/'probe.cc').write_text(text)
        args=['-std=c++'+str(std),'-I/test/util','-ftemplate-backtrace-limit=2','-fmax-errors=3',*opts,'probe.cc']
        args+=['-fsanitize=address,undefined','-g1','-no-pie','-o','probe'] if run else ['-fsyntax-only']
        result=probe.compiler('R',args,root,extra=('--ro-bind',str(h),'/'+probe.PREFIX,'--ro-bind',str(suite/'util'),'/test/util'))
        outcome=probe.command('R',['./probe'],root,extra=('--setenv','ASAN_OPTIONS','detect_leaks=1:halt_on_error=1','--setenv','UBSAN_OPTIONS','halt_on_error=1')) if run and result['rc']==0 else None
        record={'id':tag,'cmd':args,'file':source.name if isinstance(source,Path) else text,'compile':result,'execution':outcome}
        print(group,tag,std,opts,result['rc'],outcome and outcome['rc'],flush=True)
        rows.append(record)
    rows=[]
    if group.startswith('up'):
        for k in ['MULTI','UNIQUE']:case('R4',r/'rehash.cc',17,['-D'+k],True)
    else:
        ref=DATA/'e/fix-s1/libstdc++-v3/testsuite'
        case('R1',ref/'25_algorithms/sort/118209.cc',23,[],True)
        if (h/'flat_map').exists():case('R1-flat',r/'flat.cc',23,['-DMOVEONLY'],True)
        for m in ('unordered_map','unordered_multimap'):
            for std in (17,20):case('R2-'+m,ref/('23_containers/'+m+'/cons/deduction.cc'),std)
        if (h/'mdspan').exists():
            for t in ['char16_t','wchar_t','int']:case('R3',r/'stride.cc',23,['-DSTRIDE='+t])
            case('R10','#include <mdspan>\n#ifdef __glibcxx_submdspan\n#error active\n#endif\n')
            rows[-1]['dormant']=[s.strip() for s in (h/'mdspan').read_text().splitlines() if re.search('__glibcxx_submdspan|__suboffset|__subextents|__substrides',s)]
        for k in ['MULTI','UNIQUE']:case('R4',r/'rehash.cc',17,['-D'+k],True)
        case('R5',r/'diag.cc',17)
        for std in [20,23,26]:case('R6','#include <bits/ranges_base.h>\n__int128 after_include;',std,['-Wall','-Wextra','-Wpedantic','-Wsystem-headers'])
        case('R7',r/'socket.cc',17)
        if group!='R':
            for m in ('','bool/'):
                path=suite/('23_containers/vector/'+m+'modifiers/insert/insert_range.cc')
                case('R8-'+(m or 'int'),path,23,[],True)
        for std in [17,20]:
            case('R9',r/'live.cc',std,[],True)
            case('R9-allocator',r/'map.cc',std,['-DOLDALLOC'])
    (OUT/f'g3-probes-{group}.json').write_text(json.dumps(g2_log.clean(rows),indent=2)+'\n')
for g in sys.argv[1:]:
    headers={'R':DATA/'R/root'/probe.PREFIX,'S0':DATA/'d/headers'}
    suite=DATA/'e'/('fix-s1' if g in ['L2F3','R'] else 'fix-s0')/'libstdc++-v3/testsuite'
    if g in ('L1F3','L2F3'):suite=out/g/'libstdc++-v3/testsuite'
    execute(g,headers.get(g,out/'headers'/g),suite)
