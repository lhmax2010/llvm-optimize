exec(open("scripts/i-index.py").read().split("if __name__")[0])
import csv
O=Path(os.environ['O']);out=O/'g3-patches'
opt={21,24,25,26,27,29}
rows=[]
def emit(name,base,commits):
    git('read-tree',base)
    parent=git('rev-parse',base).strip().decode()
    for j,(i,c) in enumerate(commits,1):
        msg=git('show','-s','--format=%B',c).decode().rstrip()
        ts=re.findall('^([0-9a-f]{40}) (.+)$',msg,re.M)
        an,ae,ad=git('show','-s','--format=%an%n%ae%n%aI',c).decode().splitlines()
        title=old=msg.splitlines()[0];sha=''
        if an!='Hao Lin':
            sha,title=ts[1 if name=='l1' and i==11 else 0]
            for s,t in ts:
                original=git('-C','../g/tree','show','-s','--format=%s',s).decode().strip()
                assert t==original,(t,original)
        git('apply','--cached','--whitespace=nowarn',input=delta(c))
        env=dict(os.environ,GIT_AUTHOR_NAME=an,GIT_AUTHOR_EMAIL=ae,GIT_AUTHOR_DATE=ad)
        parent=git('commit-tree',git('write-tree').strip().decode(),'-p',parent,input=(title+msg[len(old):]+'\n').encode(),env=env).strip().decode()
        rows.append(('l2' if name=='l2' else 'l1',f'{i:04}',c,old,name,f'{j:04}',parent,title,sha or 'local'))
    ref='refs/g3/'+name
    git('update-ref',ref,parent)
    git('format-patch','--no-stat','--no-signature','--subject-prefix=PATCH v3','--no-renames','-o',str(out/name),base+'..'+ref)
emit('l1','S0',[(i,c) for i,c in enumerate(l1,1) if i not in opt])
emit('l1-opt','refs/g3/l1',[(i,c) for i,c in enumerate(l1,1) if i in opt])
assert git('rev-parse','refs/g3/l1-opt^{tree}')==git('rev-parse','refs/g2/l1^{tree}')
emit('l2','refs/g3/l1',enumerate(l2,1))
with (O/'g3-titles.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow('v2_layer v2_no v2_commit v2_subject v3_layer v3_no v3_commit v3_subject primary'.split())
 w.writerows(sorted(rows))
