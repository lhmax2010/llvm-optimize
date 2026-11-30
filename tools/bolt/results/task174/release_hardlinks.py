"""Close the old G4 RPM cleanup on its identical build-root hardlinks."""
import json
from pathlib import Path
import subprocess

from clean_support import A,W,checked,df,identity,log,mounts,open_paths,save

base=W/"archive/task160/run/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0/home/abuild/rpmbuild"
primary=json.loads((A/"C-layer3.json").read_text())["targets"]
before=df()
rows=[]
for record in primary:
    if record["result"]!="DELETED" or record["links"]<=1:
        continue
    original=Path(record["path"])
    p=base/original.parent.name
    if original.parent.name=="RPMS":
        p=p/"x86_64"
    p=p/original.name
    try:
        observed=checked(p,open_paths(),mounts())
        if (observed.st_dev,observed.st_ino)!=(record["device"],record["inode"]):
            raise ValueError("Path is not the original package inode")
        row=identity(p)
        if (row["bytes"],row["sha256"])!=(record["bytes"],record["sha256"]):
            raise ValueError("Alias digest differs")
        fresh=subprocess.run(["/usr/bin/lsof","-nP","-Fn","--",str(p)],capture_output=True,text=True,timeout=45)
        if fresh.returncode!=1 or fresh.stdout or fresh.stderr:
            raise ValueError("Alias opened or lsof check inconclusive")
        row.update(rebuild=record["rebuild"],original_repository_name=record["path"])
        log("C-layer3-aliases-verified.jsonl",row)
        s=p.lstat()
        if (s.st_dev,s.st_ino,s.st_nlink)!=(row["device"],row["inode"],row["links"]):
            raise ValueError("Alias inode or link count changed")
        p.unlink()
        row["result"]="DELETED"
    except (OSError,ValueError,subprocess.SubprocessError) as error:
        row={"path":str(p),"result":"RETAINED","reason":str(error)}
    rows.append(row)
    log("C-layer3-aliases-progress.jsonl",row)
after=df()
save("C-layer3-aliases.json",{"targets":rows,"before":before,"after":after,
     "df_delta":after["available"]-before["available"]})
subprocess.run(["/usr/bin/df","-B1","/home"],stdout=(A/"df-after.txt").open("w"),check=True)
print(len(rows),"aliases",after["available"]-before["available"],flush=True)
