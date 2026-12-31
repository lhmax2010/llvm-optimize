"""Apply the proposed guard in disposable headers and run positive/negative controls."""
from run import *
fix = (log/'guard').resolve()
(fix/'bits').mkdir(parents=True,exist_ok=True)
for name in ['bits/basic_string.h','bits/cow_string.h']:
    text=(includes['v4']/name).read_text()
    old='requires ranges::contiguous_range<_Rg>;'
    assert text.count(old)==1
    (fix/name).write_text(text.replace(old,old+'\n\t      requires is_same_v<ranges::range_value_t<_Rg>, _CharT>;'))
asan=(log/'negative').resolve()
(asan/'bits').mkdir(parents=True,exist_ok=True)
lines=(includes['v4']/'bits/stl_vector.h').read_text().splitlines(True)
assert '_GLIBCXX_ASAN_ANNOTATE_REINIT' in lines[1717]
lines[1717]='\n'
(asan/'bits/stl_vector.h').write_text(''.join(lines))
def cases():
    for abi in (0,1):
        flags=['-I'+str(fix),'-D_GLIBCXX_USE_CXX11_ABI='+str(abi)]
        yield f'fix-{abi}', P('tests/string-stride.cc'),'v4',23,flags,'run'
        yield f'positive-{abi}', v4/'testsuite/21_strings/basic_string/cons/char/rvalue-range.cc','v4',23,flags,'run'
    f=v4/'testsuite/23_containers/vector/modifiers/asan-append.cc'
    for sanitizer in (0,1):
        flags=['-I'+str(asan),'-D_GLIBCXX_SANITIZE_VECTOR','-no-pie']
        if sanitizer:flags+=['-fsanitize=address']
        yield f'negative-{sanitizer}', f,'v4',23,flags,'run'
    for std in (11,17,23):
        for name in ('vector','string'):
            yield f'baseline-{std}-{name}',P('tests/macro.cc'),'base',std,[f'-DHEADER=<{name}>'],'compile'
    yield 'control-insert',P('tests/debug-invalidation.cc'),'v4',23,['-D_GLIBCXX_DEBUG','-DCLASSIC_INSERT'],'run'
launch(cases())
