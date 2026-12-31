from pathlib import Path
source=Path('scripts/m-focus.py').read_text()
exec(source[:source.index('with ThreadPoolExecutor')].replace('root,extra=extra)','root,extra=extra,timeout=600)').replace('timeout=15','timeout=180'))
f=OUT/'m-focus.tsv'
rows=list(csv.reader(f.open(),delimiter='\t'))
assert len(rows)==len(jobs)+1
first=L.parent/'focus-first'
first.mkdir(exist_ok=True)
shutil.copyfile(f,first/'original.tsv')
retry=[i for i,row in enumerate(rows[1:],1) if '124' in row[5:7]]
print('Timeout rows',retry,flush=True)
for i in retry:
 shutil.copyfile(L/rows[i][-1],first/rows[i][-1])
with ThreadPoolExecutor(4) as pool:
 for i,row in zip(retry,pool.map(execute,[(i,jobs[i-1]) for i in retry])):
  assert rows[i][:5]==list(map(str,row[:5]))
  rows[i]=row
  print(row,flush=True)
with f.open('w') as fp:csv.writer(fp,delimiter='\t',lineterminator='\n').writerows(rows)
