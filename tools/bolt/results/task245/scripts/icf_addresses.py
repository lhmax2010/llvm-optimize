"""Verify All-only folds of functions referenced by input data relocations."""
from collections import defaultdict
import re
import subprocess as sp

from ablation import e5, options
from shared import load, old, phases, run, save, sha, work

evidence=phases[243]
data_relocations={".rela.data",".rela.data.rel.ro",".rela.rodata",
                  ".rela.init_array",".rela.fini_array"}


def symbol_addresses(lines):
    symbols={}
    ambiguous=set()
    for line in lines:
        fields=line.split()
        if len(fields)!=8 or fields[3]!="FUNC" or not fields[6].isdecimal():
            continue
        addr=int(fields[1],16)
        name=fields[7]
        if symbols.setdefault(name,addr)!=addr:
            ambiguous.add(name)
    return {name:addr for name,addr in symbols.items() if name not in ambiguous}


def symbols(path):
    with sp.Popen(["readelf","-sW",str(path)],stdout=sp.PIPE,text=True) as command:
        result=symbol_addresses(command.stdout)
        if command.wait():
            raise RuntimeError(f"readelf symbol inspection failed on {path.name}")
        return result


def relocation_targets(lines,names_by_addr,targets):
    section=None
    discovered={}
    for line in lines:
        if line.startswith("Relocation section"):
            section=line.split("'")[1]
            continue
        if section not in data_relocations and section!=".rela.dyn":
            continue
        row=line.split()
        if len(row)==4 and section==".rela.dyn" and row[2]=="R_X86_64_RELATIVE":
            address=int(row[3],16)
            names=names_by_addr.get(address,())
        elif len(row)==7 and row[2]=="R_X86_64_64" and row[-2:]==["+","0"]:
            address=int(row[3],16)
            names=(row[4],) if row[4] in names_by_addr.get(address,()) else ()
        else:
            continue
        for name in names:
            if name in targets:
                discovered.setdefault(name,{"section":section,"offset":"0x"+row[0],
                                           "type":row[2],"target_address":hex(address),
                                           "readelf":line.strip()})
    return discovered


def fold_pairs(original,all_mode,safe_mode,relocations,limit=20):
    folded=defaultdict(list)
    for name in original.keys() & all_mode.keys() & safe_mode.keys():
        folded[all_mode[name]].append(name)
    samples=[]
    for taken,ref in sorted(relocations.items()):
        for other in sorted(folded[all_mode[taken]]):
            if original[taken]==original[other] or safe_mode[taken]==safe_mode[other]:
                continue
            samples.append({"address_taken":taken,"folded_with":other,"relocation":ref,
                            "input_addresses":[hex(original[name]) for name in (taken,other)],
                            "all_address":hex(all_mode[taken]),
                            "safe_addresses":[hex(safe_mode[name]) for name in (taken,other)]})
            break
        if len(samples)>=limit:
            break
    return samples


def main():
    original=old/"preserved/L3-clang-with-relocs"
    e5.exp=work/"ablation"
    e5.evidence=evidence
    e5.save=lambda name,data: save(evidence/name,data)
    all_path,all_proof=e5.rewrite(options("B"),"B-symbol-replay")
    b=load(evidence/"B-compiler.json")
    if all_proof["elf_sha256"]!=b["sha256"]:
        raise ValueError("B symbol replay does not reproduce the tested stripped compiler")
    safe_path=e5.exp/"E.prestrip"
    safe_proof=load(evidence/"E-rewrite.json")
    if (sha(e5.exp/"E.clang")!=safe_proof["elf_sha256"]
            or sha(safe_path)!=load(evidence/"E-compiler.json")["prestrip_sha256"]):
        raise ValueError("The tested Safe compiler or its pre-strip symbol evidence changed")
    original_syms=symbols(original)
    all_syms=symbols(e5.exp/"B-symbol-replay.prestrip")
    safe_syms=symbols(safe_path)
    by_addr=defaultdict(list)
    targets=original_syms.keys() & all_syms.keys() & safe_syms.keys()
    for name in targets:
        by_addr[original_syms[name]].append(name)
    with sp.Popen(["readelf","-rW",str(original)],stdout=sp.PIPE,text=True) as command:
        refs=relocation_targets(command.stdout,by_addr,targets)
        if command.wait():
            raise RuntimeError("Could not read the input relocs")
    examples=fold_pairs(original_syms,all_syms,safe_syms,refs)
    for row in examples:
        row["demangled"]=run("c++filt",row["address_taken"],row["folded_with"],
                             capture_output=True,text=True).stdout.splitlines()
    save(evidence/"all-only-address-taken.json",{
        "examples":examples,"input_sha256":sha(original),"B_sha256":b["sha256"],
        "E_sha256":safe_proof["elf_sha256"],"input_reference_count":len(refs),
        "method":"Require a direct data relocation to a named function or a dynamic RELATIVE "
                 "relocation to its original address. Require distinct entries in input and E, "
                 "and equal entry addresses in B. This samples visible ELF symbols, without "
                 "claiming completeness or equating a relocation with a pointer equality comparison."})
    for path in (all_path,e5.exp/"B-symbol-replay.prestrip"):
        try:
            path.unlink()
        except OSError as error:
            print(f"Cleanup warning: {error}",flush=True)


if __name__=="__main__":
    main()
