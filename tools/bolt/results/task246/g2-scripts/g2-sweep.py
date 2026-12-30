from acquire import DATA,git,OUT
import json,subprocess as sp,re
from probe import admit
g=DATA/'g'
paths={json.loads(l)['path'] for l in (g/'hits-master').read_text().splitlines()}
paths.update(git('diff','--name-only','base','refs/g/l2','--','libstdc++-v3/include').splitlines())
paths.update('libstdc++-v3/include/'+x for x in ('bits/stl_heap.h','bits/ranges_util.h','bits/stl_algobase.h','std/span'))
paths=sorted(x for x in paths if not re.search(r'Makefile|version\.|stdc\+\+.h',x))
pat='from_range|insert_range|append_range|assign_range|push_range|prepend_range|uninitialized|_M_insert|__index_type_cast|_M_requested_size|__unique_fn|__shuffle_fn|__stable_sort_fn|_M_try_emplace|_M_rehash|__mdspan|_M_hash_code|_Local_iterator|_M_set_length|__adjust_heap|iter_move|_Flat_|layout_stride|__sample_fn|__inplace_merge|_UninitDestroyGuard|_Scoped_node|__heap|_M_assign'
with (OUT/'g2-sweep.tsv').open('w') as f:
 print('branch\tcommit\tdate\ttitle',file=f)
 for b in ['gcc15','gcc16','master']:
  admit()
  out=sp.check_output(['git','-C',g/'tree','log','--since=2024-01-01','--format=%H%x09%as%x09%s','-G'+pat,'refs/g2/'+b,'--',*paths],text=True,errors='replace')
  for l in out.splitlines(): print(b,l,sep='\t',file=f,flush=True)
