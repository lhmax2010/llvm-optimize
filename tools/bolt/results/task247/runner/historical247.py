from shared import *
import re
out=phases[244].parent
p243=root/'archive/task245/report/tools/bolt/results/task243'
p240=t240.parent/'report/tools/bolt/results/task240'
sources={}
def read(f):
 name=str(f).split('/tools/bolt/results/')[-1]
 sources[name]=sha(f)
 return load(f)
scores=read(prior/'benchmark-scores.json')['variants']
summary={}
for label in ['L0','L3','L3b','L4','L4b','L5','L5b','B','D','E','C']:
 folder=p240 if label in ('L0','L3') else prior if label.startswith('L') else p243
 name=label+('-rewrite.json' if label.endswith('b') or len(label)==1 else '-compiler.json')
 doc=read(folder/name)
 r=doc.get('rewrite',doc)
 v=dict(bytes=doc['bytes'],file=folder.name+'/'+name,options=[x for x in r['argv'] if x.startswith(('-icf','-use-gnu','-reorder-func'))],stale=r['counts'],strip=doc['strip']['preserved'],sha256=doc.get('sha256',doc.get('elf_sha256')))
 assert v['stale']['R']<=.05 and v['stale']['S_over_N']<=.05 and v['strip']
 for key in ['stack','phdr','objects']:
  f=folder/f'{label}-{key}.json'
  if f.exists():
   d=read(f)
   if key=='objects':v[key]=d.get('status')
   else:v[key]=[x['pass'] for x in (d if isinstance(d,list) else d.values())]
 if label.startswith('L'):
  row=scores[label]
  assert row['bytes']==v['bytes']
  v['ratios']={k:row[k] for k in ('chromium-single','tizen177')}
 else:
  assert v['sha256']==read(folder/(label+'-compiler.json'))['sha256']
 if label in ['L0','L3','L3b','B','D','E']:
  binary=old/'preserved'/f'{label}-clang' if label in ['L0','L3'] else old/'e5/L3b.clang' if label=='L3b' else work/'ablation'/f'{label}.clang'
  assert sha(binary)==v['sha256']
  v['observed_GNU_STACK']=[line.strip() for line in run('readelf','-lW',binary,text=True,capture_output=True).stdout.splitlines() if 'GNU_STACK' in line]
 summary[label]=v
for suite in ('chromium-G-L3-B-E','tizen177-L0-L3-B-E','chromium-L3-A-D'):
 s=read(p243/suite/'summary.json')
 for label in ['B','D','E']:
  if label in s['variants']:
   assert s['identities'][label]==summary[label]['sha256']
   for k,row in s['pairs'].items():
    if k.startswith(label+'/'):summary[label].setdefault('ratios',{})[suite+'/'+k]={a:row[a] for a in ('geomean','ci95')}
assert summary['B']['sha256']==summary['D']['sha256']
save(out/'historical.json',dict(candidates=summary,selection=read(p243/'be-selection.json'),sources_sha256=sources))
