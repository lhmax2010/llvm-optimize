from run import *
def legacy():
    for version in ['base','s0','v4']:
        for std in [11,14,17,20]:
            for h in ['vector','string']:
                yield f'feature-{version}-{std}-{h}',P('tests/macro.cc'),version,std,['-DHEADER=<'+h+'>'],'compile'
        for case in suite():
            name,f,_,std,flags,kind=case
            if name in ('p02-0-98','p08-0-17','p25-0-98','p25-1-11'):
                yield 'legacy-'+version+'-'+name,f,version,std,flags,kind
    for version in ['s0','v4']:
        yield 'debug-regression-'+version,P('tests/debug-invalidation.cc'),version,23,['-D_GLIBCXX_DEBUG'],'run'
launch(legacy())
