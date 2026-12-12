from collections import Counter
import json

from repository import local

out=local.parent/'report/tools/bolt/results/task230'
results={}
totals=Counter()
for package in sorted((out/'correctness').glob('*')):
    if not package.is_dir():
        continue
    counts=Counter()
    differing={}
    for path in sorted(package.glob('round-*.json')):
        for variant,receipt in json.loads(path.read_text()).items():
            counts['only_one_side_rpm']+=len(receipt['only_left_rpms'])+len(receipt['only_right_rpms'])
            for name,value in receipt['outputs'].items():
                counts['rpm_pairs']+=1
                counts['different_complete_rpm_sha256']+=not value['same_rpm_sha256']
                counts['only_one_side_path']+=len(value['only_left'])+len(value['only_right'])
                counts['elf_objects']+=value['left_elfs']
                counts['elf_object_difference']+=len(value['elf_changes'])
                for f,change in value['file_record_changes'].items():
                    counts.update(change.keys())
                    if change.keys()!={'mtime'}:
                        differing[f'{path.stem} {variant} {name} {f}']=change
    results[package.name]={'counts':dict(counts),'changes_other_than_file_mtime':differing}
    totals.update(counts)
(out/'rpm-payload-summary.json').write_text(json.dumps({'packages':results,'total':dict(totals)},indent=2)+'\n')
