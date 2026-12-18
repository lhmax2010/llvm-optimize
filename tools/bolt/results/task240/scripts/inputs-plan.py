"""Pin the previous published LLVM build root by worker NEVR and repository digest."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

work = Path(__file__).resolve().parent
workspace = work.parents[2]
worker = workspace / "archive/task237/local/T3-llvm-worker.log"
prefix = "https://download.tizen.org"
namespaces = [
    ("snapshots", "20261214.053025"),
    ("RBS", "20261214.053025"),
    ("snapshots", "20261213.052019"),
    ("snapshots", "20261211.091752"),
    ("RBS", "20261211.091752"),
    ("snapshots", "latest"),
]
pattern = r"^\[\s*\d+s\] \[\d+/128\] (?:cumulate|keeping) ([^\s]+)$"
wanted = set(re.findall(pattern, worker.read_text(), re.M))
wanted_names = {nevr.rsplit("-", 2)[0] for nevr in wanted}
assert len(wanted) == 128, len(wanted)

def download(url):
    with urllib.request.urlopen(url, timeout=25) as stream:
        return stream.read()

def find_packages(namespace, snapshot):
    suffix = snapshot if snapshot == "latest" else f"tizen-base-dev_{snapshot}"
    base = f"{prefix}/{namespace}/TIZEN/Tizen/Tizen-Base-Dev/{suffix}/repos/standard/packages"
    metadata = ET.fromstring(download(f"{base}/repodata/repomd.xml"))
    entry = next(row for row in metadata if row.get("type") == "primary")
    url = f"{base}/{entry.find('{*}location').get('href')}"
    blob = download(url)
    checksum = entry.find("{*}checksum")
    digest = hashlib.new(checksum.get("type"), blob).hexdigest()
    if digest != checksum.text:
        raise ValueError(f"Primary metadata checksum mismatch: {url}")
    packages = {}
    for row in ET.fromstring(gzip.decompress(blob)):
        name = row.findtext("{*}name")
        arch = row.findtext("{*}arch")
        ver = row.find("{*}version")
        nevr = f"{name}-{ver.get('ver')}-{ver.get('rel')}"
        if arch not in ("x86_64", "noarch") or (name not in wanted_names and name not in {"lld","clang-devel"}):
            continue
        h = row.find("{*}checksum")
        size = row.find("{*}size")
        packages[nevr] = dict(name=name, arch=arch, epoch=ver.get("epoch"),
            url=f"{base}/{row.find('{*}location').get('href')}", algorithm=h.get("type"),
            digest=h.text, download_bytes=int(size.get("package")),
            installed_bytes=int(size.get("installed")), primary=url)
    return packages, dict(primary=url, digest=digest, namespace=namespace, snapshot=snapshot)

if __name__ == "__main__":
    chosen = {}
    target = {}
    alternatives = {}
    metadata = []
    for repo in namespaces:
        try:
            packages, receipt = find_packages(*repo)
        except (OSError, ValueError) as err:
            metadata.append(dict(repository=repo, error=str(err)))
            print(repo, str(err), flush=True)
            continue
        metadata.append(receipt)
        if repo == namespaces[0]:
            target = {entry["name"]: dict(entry, nevr=nevr) for nevr, entry in packages.items()}
        for nevr, entry in packages.items():
            if nevr in wanted:
                chosen.setdefault(nevr, entry)
            elif entry["name"] in {"clang","llvm","libllvm","lld","clang-devel"}:
                alternatives.setdefault(nevr, entry)
        print(repo, len(chosen), flush=True)
    data = dict(requested=sorted(wanted), exact=chosen,
                missing=sorted(wanted - chosen.keys()), tool_alternatives=alternatives,
                target=target, metadata=metadata)
    (work / "inputs-plan.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    print(data["missing"], flush=True)
