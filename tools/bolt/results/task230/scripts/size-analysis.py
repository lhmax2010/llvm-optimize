import hashlib
import json
from pathlib import Path
import re
import subprocess as sp
import urllib.parse
import gzip
import xml.etree.ElementTree as ET
from repository import local, url, curl

workspace = local.parents[2]
output = local.parent / "report/tools/bolt/results/task230"
output.mkdir(exist_ok=True, parents=True)
size = local / "size"
previous = json.loads((local.parent / "report/tools/bolt/results/task229/manifest.json").read_text())
projects = {
    "T-qb": ("RBS", "Tizen-Base-Toolchain", "tizen-base-toolchain_20261210.124421"),
    "D-qb": ("RBS", "Tizen-Base-Dev", "tizen-base-dev_20261210.124334"),
    "T-batch1": ("snapshots", "Tizen-Base-Toolchain", "tizen-base-toolchain_20261127.122133"),
    "D-batch1": ("snapshots", "Tizen-Base-Dev", "tizen-base-dev_20261127.025007"),
}
def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def run(*argv):
    return sp.check_output([str(x) for x in argv], text=True)

def elf(path, name):
    sw = run("readelf", "-SW", path)
    lw = run("readelf", "-lW", path)
    (output / f"{name}.readelf-SW.txt").write_text(sw)
    (output / f"{name}.readelf-lW.txt").write_text(lw)
    sections = {}
    intervals = []
    for ln in sw.splitlines():
        m = re.match(r"\s*\[\s*[1-9]\d*\]\s+(\S+)\s+(\S+)\s+([a-f0-9]+)\s+([a-f0-9]+)\s+([a-f0-9]+)\b", ln)
        if not m:
            continue
        section, kind, address, start, length = m.groups()
        start, length, address = int(start, 16), int(length, 16), int(address, 16)
        sections[section] = dict(size=length, disk_bytes=length if kind != "NOBITS" else 0, type=kind,
                                 address=hex(address), file_offset=hex(start))
        if length and kind != "NOBITS":
            intervals.append((start, start + length))
    assert len(sections) > 20
    assert all(x[1] <= y[0] for x, y in zip(sorted(intervals), sorted(intervals)[1:]))
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": sha(path),
            "load_segment_count": sum(x.strip().startswith("LOAD ") for x in lw.splitlines()),
            "sections": sections, "outside_sections_bytes": path.stat().st_size - sum(x-y for y,x in intervals)}

def primary(base):
    if tag == "D-batch1":
        frozen = workspace / "archive/task215/native-dryrun/projects/D"
        repomd = (frozen/"repomd.xml").read_bytes()
    else:
        repomd = curl(base + "repodata/repomd.xml")
    root = ET.fromstring(repomd)
    rd = "{http://linux.duke.edu/metadata/repo}"
    row = next(r for r in root.findall(rd+"data") if r.get("type")=="primary")
    digest = row.find(rd+"checksum")
    blob = ((frozen/"primary.xml.gz").read_bytes() if tag == "D-batch1" else
            curl(urllib.parse.urljoin(base, row.find(rd+"location").get("href"))))
    assert hashlib.new(digest.get("type"), blob).hexdigest() == digest.text
    ns = "{http://linux.duke.edu/metadata/common}"
    rows = []
    for entry in ET.fromstring(gzip.decompress(blob)).findall(ns+"package"):
        name = entry.findtext(ns+"name")
        arch = entry.findtext(ns+"arch")
        if name not in {"clang","clang-accel","clang-accel-aarch64", "clang-accel-armv7l",
                        "clang-accel-x86_64-aarch64", "clang-accel-x86_64-armv7l"}:
            continue
        checksum = entry.find(ns+"checksum")
        location = urllib.parse.urljoin(base, entry.find(ns+"location").get("href"))
        row = {"name":name, "arch":arch,"url":location, "checksum_algorithm":checksum.get("type"),
               "sha256":checksum.text, **{k:int(v) for k,v in entry.find(ns+"size").attrib.items()}}
        file = size / tag / location.rsplit("/",1)[1]
        if file.is_file() and file.stat().st_size == row["package"]:
            assert sha(file) == checksum.text
            row["local_artifact"] = str(file)
        rows.append(row)
    return rows

def find_logs(path):
    evidence = {}
    for lineno, text in enumerate(path.open(errors="replace"),1):
        if '"input_sha256":' in text and '"tool_sha256"' in text:
            j = json.loads(text[text.index("{"):])
            evidence["bolt_receipt"] = dict(line=lineno, **{k:j.get(k) for k in
                                              ("input_sha256","output_sha256","input_policy","argv","counts")})
            evidence["strip_layout"] = j.get("identity",{}).get("strip_layout")
            evidence["post_strip_sha256"] = j.get("identity",{}).get("after_sha256")
        if "BOLT_DISK_REPORT " in text:
            j = json.loads(text[text.index("{"):])
            evidence.setdefault("disk_reports", []).append(
                {"line":lineno, "stage":j["stage"], "reported_paths":j["owned_paths"]})
        if ' -lh ' in text or re.search(r"out of space|new text section|original text section|not enough space",text,re.I):
            if len(text) < 500:
                evidence.setdefault("other_lines",[]).append((lineno,text.rstrip()))
    return {"log_path":str(path), **evidence}

elfs = {}
rpms = {}
for name,variant in previous["variants"].items():
    elfs[name] = elf(Path(variant["clang"]), name)
    assert elfs[name]["sha256"] == variant["clang_sha256"]
    p = Path(variant["rpms"]["clang"]["path"])
    rpms[name] = dict(path=str(p), bytes=p.stat().st_size, sha256=sha(p),
                     installed_payload_bytes=int(run("rpm","-qp","--qf","%{SIZE}",p)))
p = next((size / "T-qb").glob("clang-22*.rpm"))
binary = size / "T-qb/clang-22"
if not binary.exists():
    with binary.with_suffix(".part").open("wb") as out:
        first = sp.Popen(["rpm2cpio",str(p)],stdout=sp.PIPE)
        second = sp.run(["cpio","--quiet","-i","--to-stdout","./usr/bin/clang-22"],stdin=first.stdout,stdout=out)
        first.stdout.close()
        assert first.wait() == second.returncode == 0
    binary.with_suffix(".part").rename(binary)
elfs["T-B3"] = elf(binary,"T-B3")
elfs["D-G4"] = elf(size/"D-G4/clang-22","D-G4")
rpms["T-B3"] = dict(path=str(p), bytes=p.stat().st_size, sha256=sha(p),
                     installed_payload_bytes=int(run("rpm","-qp","--qf","%{SIZE}",p)))
rpm_set = {}
for tag, location in projects.items():
    try:
        rpm_set[tag] = primary(url(*location))
    except (OSError,sp.CalledProcessError) as exc:
        rpm_set[tag] = {"unavailable": str(exc)}
log_evidence = {tag:find_logs(p) for tag,p in {
    "B1":workspace/"archive/task228/local/only-bolt/gbs.log",
    "B3":workspace/"archive/task222/local/qb/1255391/x86_64-llvm.buildlog.txt",
    "T-B3":workspace/"archive/task222/local/qb/1255392/x86_64-llvm.buildlog.txt",
}.items()}
names = sorted(set().union(*(r["sections"] for r in elfs.values())))
deltas = {}
for section in names:
    deltas[section] = {name:row["sections"].get(section,{}).get("disk_bytes",0) for name,row in elfs.items()}
deltas["<outside sections>"] = {name:r["outside_sections_bytes"] for name,r in elfs.items()}
for section,row in deltas.items():
    row["B3-B1"] = row["B3"] - row["B1"]
assert sum(row["B3-B1"] for row in deltas.values()) == elfs["B3"]["bytes"]-elfs["B1"]["bytes"]
assert log_evidence["T-B3"]["post_strip_sha256"] == elfs["T-B3"]["sha256"]
with (output/"elf-size.tsv").open("w") as out:
    cols = ["B0","B1","D-G4","B3","T-B3","B3-B1"]
    print("section",*cols,sep="\t",file=out)
    for section,row in sorted(deltas.items(),key=lambda kv:abs(kv[1]["B3-B1"]),reverse=True):
        print(section,*[row[name] for name in cols],sep="\t",file=out)
(output/"size-analysis.json").write_text(json.dumps({"elf":elfs,"primary_metadata":rpm_set,"clang_rpms":rpms,
                                                   "build_log":log_evidence,"install_time":"not measured"},indent=2)+"\n")

def digest_section(key, section):
    item=elfs[key]
    info=item["sections"][section]
    with Path(item["path"]).open("rb") as stream:
        stream.seek(int(info["file_offset"],16))
        return hashlib.sha256(stream.read(info["size"])).hexdigest()

g4_text=digest_section("D-G4",".text")
b3_old_text=digest_section("B3",".bolt.org.text")
values={key:elfs[key]["bytes"] for key in ("B0","B1","B3","D-G4")}
(output/"original-text-identity.json").write_text(json.dumps({
    "G4 historical source commit":"36986ea8fb29d0a85fb48ff99494e4a060c30ed6",
    "D-G4 .text":g4_text,"B3 .bolt.org.text":b3_old_text,
    "equal_original_text":g4_text==b3_old_text,
    "reconciliation_bytes":{"B3_minus_B1":values["B3"]-values["B1"],
                            "D_G4_minus_B0":values["D-G4"]-values["B0"],
                            "B3_minus_D_G4":values["B3"]-values["D-G4"],
                            "B1_minus_B0":values["B1"]-values["B0"]}},indent=2)+"\n")
