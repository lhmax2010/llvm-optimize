"""Check out the original Chromium timing revisions from the local object store."""
from pathlib import Path
import shutil

from shared import run, t240

source=t240/"chromium"
baseline="93b0402cf7960845e1696727c4f23e8eee712a6f"
revisions={
    "G":"d51652eb47a2e10766135ae5bc6e4e3df2304a34",
    "T":"1724232c54a704e69fbc7e321d81f5cd5deaac23",
}


def git(repo,*args):
    return run("git","-C",repo,*args,text=True,capture_output=True).stdout.strip()


def git_path(repo,name):
    return Path(git(repo,"rev-parse","--path-format=absolute","--git-path",name))


def checkout(tree,revision,sparse=False,repo=source):
    root_tree=git(repo,"rev-parse","--verify",revision+"^{tree}")
    git(repo,"cat-file","-e",root_tree)
    run("git","init","--quiet",tree)
    alternates=git_path(tree,"objects")/"info/alternates"
    alternates.write_text(str(git_path(repo,"objects"))+"\n")
    shallow=git_path(repo,"shallow")
    if shallow.is_file():
        shutil.copyfile(shallow,git_path(tree,"shallow"))
    if sparse:
        run("git","-C",tree,"sparse-checkout","set","packaging")
    run("git","-C",tree,"-c","gc.auto=0","-c","maintenance.auto=false",
        "checkout","--quiet","--detach",revision)
    if git(tree,"rev-parse","HEAD^{tree}")!=root_tree:
        raise ValueError("Chromium checkout tree identity differs")
    return root_tree
