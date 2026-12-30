"""Read public build metadata, verify x86_64 RPM payloads, and record provenance."""
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess as sp
from urllib.parse import urljoin
from urllib.request import urlopen
import xml.etree.ElementTree as ET

WORK = Path(__file__).resolve().parents[1]
OUT = WORK / "report/tools/bolt/results/task246"
DATA = WORK / "data"
RPM_ROOT = "https://download.tizen.org/{kind}/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_{stamp}/"
SOURCES = {"R": ("snapshots", "20261214.053025"), "S0": ("RBS", "20261227.083443"),
           "S2": ("RBS", "20261228.051931")}
PINNED_GCC = {"R": "49c5060508ce8a6ed6beca375233688a6bdd9140",
              "S0": "0d24f8c06f5fdd7a6b87b832dc3afacf07328fb4",
              "S2": "090cb030967de14b272e35af9102feaae48045cc"}
WANTED = set("gcc gcc-c++ cpp libstdc++ libstdc++-devel glibc glibc-devel glibc-headers "
             "glibc-extra-nss glibc-common linux-glibc-devel libgcc libasan libubsan "
             "libgomp libatomic binutils-libs libzstd1 libmpc libmpfr libgmp libz libzstd zlib binutils libisl".split())
REQ = set("gcc gcc-c++ cpp libstdc++ libstdc++-devel glibc glibc-devel linux-glibc-devel "
          "libgcc libasan binutils".split())

def git(*argv):
    return sp.check_output(["git", "-C", DATA/"gcc", *argv], text=True)

def write_json(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, ensure_ascii=False)+"\n")

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def fetch(url, path, expected=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.is_file():
        tmp = path.with_suffix(path.suffix+".part")
        with urlopen(url, timeout=60) as source, tmp.open("wb") as target:
            shutil.copyfileobj(source, target)
        if expected is not None and digest(tmp) != expected:
            raise ValueError(f"Checksum mismatch: {url}")
        tmp.replace(path)
    if expected is not None and digest(path) != expected:
        raise ValueError(f"Checksum mismatch: {path}")
    return path

def unpack(path, dest):
    # Run cpio with the RPM payload as stdin and strip ownership claims.
    with sp.Popen(["rpm2cpio", path], stdout=sp.PIPE) as stream:
        proc = sp.run(["cpio", "-idm", "--no-absolute-filenames", "--no-preserve-owner",
                       "--quiet", "--unconditional"], cwd=dest, stdin=stream.stdout,
                      capture_output=True, text=True)
        stream.stdout.close()
        if proc.returncode or stream.wait():
            raise RuntimeError(f"RPM extraction failed: {path.name}: {proc.stderr}")

def metadata(group):
    kind, stamp = SOURCES[group]
    base = RPM_ROOT.format(kind=kind, stamp=stamp)
    cache = DATA/group
    manifest_url = urljoin(base, f"builddata/manifest/tizen-base-dev_{stamp}_standard.xml")
    manifest = fetch(manifest_url, cache/"manifest.xml")
    projects = {name: [row.attrib["revision"] for row in ET.parse(manifest).iter("project")
                       if row.attrib["name"] == "platform/upstream/"+name] for name in ("gcc", "llvm")}
    repo = urljoin(base, "repos/standard/packages/")
    repomd = fetch(urljoin(repo, "repodata/repomd.xml"), cache/"repomd.xml")
    rec = next(row for row in ET.parse(repomd).getroot() if row.get("type") == "primary")
    primary = fetch(urljoin(repo, rec.find("{*}location").get("href")), cache/"primary.xml.gz",
                    rec.findtext("{*}checksum"))
    packages = {}
    with gzip.open(primary) as stream:
        for row in ET.parse(stream).getroot():
            name = row.findtext("{*}name")
            arch = row.findtext("{*}arch")
            if name not in WANTED or arch not in ("x86_64","noarch"):
                continue
            if name in packages and packages[name]["arch"] == "x86_64":
                continue
            ver = row.find("{*}version")
            packages[name] = {"name":name,"arch":arch,"version":ver.get("ver"),
                              "release":ver.get("rel"),"sha256":row.findtext("{*}checksum"),
                              "url":urljoin(repo,row.find("{*}location").get("href"))}
    return projects, manifest_url, packages

def group(group):
    projects, manifest, packages = metadata(group)
    dest = DATA/group/"root"
    dest.mkdir(exist_ok=True)
    rows=[]
    for name, receipt in sorted(packages.items()):
        url=receipt["url"]
        try:
            path=fetch(url, DATA/group/"rpm"/url.rsplit("/",1)[-1], receipt["sha256"])
            header=sp.check_output(["rpm","-qp","--qf","%{VCS}\n%{SOURCERPM}\n",path],
                                   text=True, stderr=sp.DEVNULL).splitlines()
            unpack(path,dest)
            rows.append({"status":"PASS",**receipt,"vcs":header[0],"sourcerpm":header[1]})
        except (OSError,sp.SubprocessError,RuntimeError) as error:
            rows.append({"status":"MISSING",**receipt,"error":str(error)})
    for name in sorted(REQ-set(packages)):
        rows.append({"status":"MISSING","name":name,"error":"not in primary metadata"})
    verified=all(any(row["name"]==name and row.get("vcs","").endswith(PINNED_GCC[group])
                  for row in rows) for name in ("gcc","gcc-c++","libstdc++","libstdc++-devel"))
    return {"group":group,"status":"PASS" if verified else "MISSING",
            "required_gcc_revision":PINNED_GCC[group],"project_revisions":projects,
            "manifest_url":manifest,"packages":rows}

def source_diff():
    layers={}
    with (OUT/"commits.tsv").open("w",newline="") as stream:
        writer=csv.writer(stream,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
        writer.writerow(("layer","hash","author","date","title","classification","upstream"))
        for old,new in zip(("base","S0","S1"),("S0","S1","S2")):
            label=old+"-"+new
            stats=git("diff","--stat",f"{old}..{new}")
            names=git("diff","--name-only",f"{old}..{new}").splitlines()
            commits=git("rev-list","--reverse",f"{old}..{new}").splitlines()
            (OUT/f"{label}-diffstat.txt").write_text(stats)
            (OUT/f"{label}-paths.txt").write_text("\n".join(names)+"\n")
            for commit in commits:
                ident,author,date,title,body=git("show","-s","--format=%H%x00%an%x00%aI%x00%s%x00%b",commit).split("\0")
                import re
                upstream=re.search(r"cherry picked from commit ([0-9a-f]+)",body,re.I)
                adaptation=bool(re.search(r"(?m)^Adaptation|not a cherry.pick|^Conflict",body,re.I))
                kind="adapted" if adaptation else "cherry-pick recorded" if upstream else "no trailer"
                writer.writerow((label,ident,author,date,title,kind,upstream[1] if upstream else ""))
            layers[label]={"commit_count":len(commits),"paths":len(names),
                     "outside_libstdcxx":[x for x in names if not x.startswith("libstdc++-v3/")],
                     "src_abi":[x for x in names if x.startswith(("libstdc++-v3/src/","libstdc++-v3/config/abi/"))],
                     "merge_base":git("merge-base",old,new).strip()}
    write_json("layers.json",layers)

if __name__ == "__main__":
    import sys
    if sys.argv[-1]=="source":
        source_diff()
    else:
        results={}
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures={name:pool.submit(group,name) for name in SOURCES}
            for name,future in futures.items():
                try:
                    results[name]=future.result()
                except (OSError,ValueError) as error:
                    results[name]={"status":"MISSING","error":str(error)}
        write_json("rpm-manifest.json",results)
