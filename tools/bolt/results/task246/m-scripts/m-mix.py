from acquire import DATA,OUT
from probe import compiler,command,PREFIX
import m_log as g2_log,shutil
root=DATA/'m/mix'
root.mkdir(exist_ok=True)
shutil.copyfile('review3/claude/tests/mix.cc',root/'mix.cc')
with (OUT/'m-inline-mix.tsv').open('w') as f:
 print('std\tother_headers\tmain_headers\tfirst\tlink_rc\trun_rc\tcontent',file=f)
 for m in [11,17,23]:
  for other in ['withString','L1F5']:
   flags=['-std=gnu++'+str(m),'-O0']
   for n,h in [('other',other),('main','L1F5')]:
    r=compiler('R',flags+['-DOTHER']*(n=='other')+['-c','mix.cc','-o',n+'.o'],root,extra=['--ro-bind',str(DATA/'m/headers'/h),'/'+PREFIX])
    assert r['rc']==0,r
   for order in (['other.o','main.o'],['main.o','other.o']):
    a=compiler('R',flags+order+['-o','test'],root)
    assert a['rc']==0,a
    b=command('R',['./test'],root)
    print(m,other,'L1F5',order[0],a['rc'],b['rc'],b['stdout'].strip(),sep='\t',file=f,flush=True)
