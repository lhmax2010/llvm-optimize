#!/usr/bin/env python3
"""Create and verify a paired profile manifest without loading profiles into memory."""
import argparse
import hashlib
import json
import lzma
from pathlib import Path
import re
import shutil


def file_identity(path):
    path = Path(path)
    with path.open("rb") as stream:
        return {"bytes": path.stat().st_size, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def asset_fields(info, expected=None):
    if not isinstance(info, dict) or info.keys() != {"file", "sha256", "xz_sha256", "bytes", "xz_bytes"}:
        raise ValueError("invalid profile asset fields")
    name = info["file"]
    if (not isinstance(name, str) or Path(name).name != name or not name.endswith(".xz")
            or (expected is not None and name != expected)):
        raise ValueError("invalid profile asset filename")
    for key in ("sha256", "xz_sha256"):
        if not isinstance(info[key], str) or not re.fullmatch(r"[0-9a-f]{64}", info[key]):
            raise ValueError(f"invalid asset digest: {key}")
    for key in ("bytes", "xz_bytes"):
        if type(info[key]) is not int or info[key] <= 0:
            raise ValueError(f"invalid asset size: {key}")
    return name


def verify_asset(info, root):
    root = Path(root).resolve(strict=True)
    name = asset_fields(info)
    source = root / name
    if source.is_symlink():
        raise ValueError(f"asset is a symbolic link: {name}")
    if file_identity(source) != {"bytes": info["xz_bytes"], "sha256": info["xz_sha256"]}:
        raise ValueError(f"compressed profile identity mismatch: {name}")
    total = 0
    sha = hashlib.sha256()
    marker = b"PLACEHOLDER"
    tail = b""
    with lzma.open(source, "rb") as stream:
        while block := stream.read(1 << 20):
            search = tail + block
            if marker in search:
                raise ValueError(f"placeholder profile: {name}")
            tail = search[-(len(marker) - 1):]
            total += len(block)
            if total > info["bytes"]:
                raise ValueError(f"uncompressed profile exceeds declared size: {name}")
            sha.update(block)
    if (total, sha.hexdigest()) != (info["bytes"], info["sha256"]):
        raise ValueError(f"uncompressed profile identity mismatch: {name}")


def version_value(value):
    return isinstance(value, str) and bool(value)


def spec_version(path):
    match = re.search(r"(?m)^Version:[ \t]+([^\s%]+)[ \t]*$", path.read_text())
    if not match:
        raise ValueError("LLVM spec needs a literal Version field")
    return match[1]


def select(doc, project, pgo, bolt, *, llvm_version):
    if project not in ("T", "D") or type(pgo) is not bool or type(bolt) is not bool:
        raise ValueError("invalid project or switch value")
    if not pgo:
        return {"baseline": True} if bolt else None
    if not isinstance(doc, dict) or not version_value(doc.get("llvm_version")):
        raise ValueError("missing or invalid llvm_version in llvm-profiles.manifest")
    if not version_value(llvm_version):
        raise ValueError("missing or invalid package LLVM version")
    if doc["llvm_version"] != llvm_version:
        raise ValueError(f"manifest LLVM {doc['llvm_version']} does not match package LLVM {llvm_version}")
    if doc.keys() != {"format", "llvm_version", "profiles"}:
        raise ValueError("unexpected profile manifest fields")
    if type(doc["format"]) is not int or doc["format"] != 1 or not isinstance(doc["profiles"], list):
        raise ValueError("unsupported manifest format or profile list")
    rows = {}
    for row in doc["profiles"]:
        if (not isinstance(row, dict) or row.get("project") not in ("T", "D")
                or row.get("pgo") is not True or type(row.get("bolt")) is not bool):
            raise ValueError("invalid mapping key")
        key = row["project"], True, row["bolt"]
        if key in rows:
            raise ValueError("duplicate profile mapping")
        fields = {"project", "pgo", "bolt", "profdata"} | ({"bolt_profile"} if row["bolt"] else set())
        if row.keys() != fields:
            raise ValueError("unexpected profile mapping fields")
        asset_fields(row["profdata"], f"{row['project']}-clang.profdata.xz")
        if row["bolt"]:
            asset_fields(row["bolt_profile"], f"{row['project']}-clang.fdata.xz")
        rows[key] = row
    if (project, pgo, bolt) not in rows:
        raise ValueError("missing profile mapping")
    return rows[project, pgo, bolt]


def validate(doc, root, project, pgo, bolt, *, llvm_version):
    row = select(doc, project, pgo, bolt, llvm_version=llvm_version)
    if pgo:
        for field in ("profdata", "bolt_profile"):
            if field in row:
                verify_asset(row[field], root)
    return row


def pack(source, dest):
    original = file_identity(source)
    with source.open("rb") as stream, dest.open("xb") as raw_output:
        with lzma.LZMAFile(raw_output, "w", format=lzma.FORMAT_XZ, preset=6) as output:
            shutil.copyfileobj(stream, output, length=1 << 20)
    compressed = file_identity(dest)
    result = {"file": dest.name, **original, "xz_bytes": compressed["bytes"],
              "xz_sha256": compressed["sha256"]}
    verify_asset(result, dest.parent)
    return result


def generate(root, project, llvm_version, profdata, fdata):
    if project not in ("T", "D"):
        raise ValueError("invalid project")
    if not version_value(llvm_version):
        raise ValueError("invalid LLVM version")
    pg = pack(Path(profdata), root / (project + "-clang.profdata.xz"))
    bolt = pack(Path(fdata), root / (project + "-clang.fdata.xz"))
    doc = {
        "format": 1, "llvm_version": llvm_version,
        "profiles": [
            {"project": project, "pgo": True, "bolt": False, "profdata": pg},
            {"project": project, "pgo": True, "bolt": True, "profdata": pg, "bolt_profile": bolt},
        ],
    }
    validate(doc, root, project, True, True, llvm_version=llvm_version)
    with (root / "llvm-profiles.manifest").open("x", encoding="utf-8") as stream:
        json.dump(doc, stream, indent=2)
        stream.write("\n")
    return doc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    check = sub.add_parser("check")
    check.add_argument("--manifest", type=Path, required=True)
    check.add_argument("--project", choices=["T", "D"], required=True)
    for switch in ("pgo", "bolt"):
        check.add_argument("--" + switch, choices=["on", "off"], required=True)
    check.add_argument("--llvm-version", required=True)
    create = sub.add_parser("generate")
    create.add_argument("--output", type=Path, required=True)
    create.add_argument("--project", choices=["T", "D"], required=True)
    create.add_argument("--llvm-version", required=True)
    for field in ("profdata", "fdata"):
        create.add_argument("--" + field, type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == "generate":
            doc = generate(args.output, args.project, args.llvm_version, args.profdata,
                           args.fdata)
        else:
            doc = validate(json.loads(args.manifest.read_text(encoding="utf-8")),
                           args.manifest.parent, args.project, args.pgo == "on", args.bolt == "on",
                           llvm_version=args.llvm_version)
        print(json.dumps(doc, indent=2))
    except (KeyError, TypeError, ValueError, OSError, lzma.LZMAError) as error:
        parser.exit(1, f"STOP: {error}\n")


if __name__ == "__main__":
    main()
