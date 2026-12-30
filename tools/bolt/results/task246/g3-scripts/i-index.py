from pathlib import Path
import os,sys,subprocess as sp,re
D=Path(os.environ["D"])
os.environ['GIT_INDEX_FILE']=str(D/"index")
os.chdir('data/gcc')
def git(*a,**kw):return sp.check_output(['git',*a],**kw)
def seq(r):return git('rev-list','--reverse',r).decode().splitlines()
l1=seq('S0..refs/g2/l1')
l2=seq('refs/g2/l1..refs/g2/l2')
def delta(c):return git('diff',c+'^',c)
