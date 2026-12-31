from run import *
def probes():
    for version in ('v4','s0'):
        for abi in [0,1]:
            yield f'stride-{version}-{abi}',P('tests/string-stride.cc'),version,23,[f'-D_GLIBCXX_USE_CXX11_ABI={abi}'],'run'
        yield 'inv-'+version,P('tests/debug-invalidation.cc'),version,23,['-D_GLIBCXX_DEBUG'],'run'
        yield 'sent-'+version,P('tests/vector-sentinel.cc'),version,23,[],'run'
        for std in (11,17,23):
            for h in ('vector','string'):
                yield f'macro-{version}-{std}-{h}',P('tests/macro.cc'),version,std,['-DHEADER=<'+h+'>'],'compile'
    for std in (11,17,20,23):
        for d in (0,1):
            yield f'alloc-{std}-{d}',P('tests/stateful.cc'),'v4',std,['-D_GLIBCXX_DEBUG']*d,'run'
    asan=v4/'testsuite/23_containers/vector/modifiers/asan-append.cc'
    yield 'real-asan',asan,'v4',23,['-fsanitize=address','-fno-omit-frame-pointer','-D_GLIBCXX_SANITIZE_VECTOR','-no-pie'],'run'
    for std in (11,17,23):
        for abi in (0,1):
            for version in ('v4','s0','base'):
                for role in ('caller','provider'):
                    flags=[f'-D_GLIBCXX_USE_CXX11_ABI={abi}']
                    if role=='provider': flags+=['-DPROVIDER']
                    yield f'{role}-{version}-{std}-{abi}',P('tests/abi.cc'),version,std,flags,'compile'
def link():
    for std in (11,17,23):
        for abi in (0,1):
            for a,b in [('v4','s0'),('s0','v4'),('v4','base'),('base','v4')]:
                wait_timing()
                tag=f'mix-{a}-{b}-{std}-{abi}'
                args=[cc,*host,log/f'caller-{a}-{std}-{abi}',log/f'provider-{b}-{std}-{abi}','-o',log/tag]
                with (log/(tag+'.log')).open('w') as out:
                    r=sp.run(args,stdout=out,stderr=sp.STDOUT)
                    if r.returncode: print(tag,'link failed');continue
                    r=sp.run([log/tag],stdout=out,stderr=sp.STDOUT)
                lines=(log/(tag+'.log')).read_text().splitlines()
                print(tag, 'pass' if r.returncode==0 and len(lines)==2 and lines[0]==lines[1] else 'failed',flush=True)
if __name__=='__main__':
    launch(probes())
    link()
