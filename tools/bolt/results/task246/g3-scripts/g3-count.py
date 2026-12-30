import os,csv,pathlib,collections,sys
o=pathlib.Path(os.environ['O'])
for f in sorted(o.glob('g3-*.tsv')):
 if sys.argv[1:] and not any(s in f.name for s in sys.argv[1:]):continue
 d=collections.Counter()
 for r in csv.DictReader(f.open(),delimiter='\t'):
  status=r.get('result',r.get('status'))
  if not status:continue
  name='' if 'g3-am-' in f.name else r.get('tree','')
  if 'intermediate' in f.name:name=r['mode']
  d[name+' '+status]+=1
 if d:print(f.stem,dict(d))
