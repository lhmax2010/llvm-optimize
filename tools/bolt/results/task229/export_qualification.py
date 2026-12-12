"""Add the verified Base-Dev benchmark and published builds to the qualification index."""

import json
import re
import subprocess
import sys

from benchmark_driver import EVIDENCE, REPORT, DATA, read, record


def official_rows():
    historical = EVIDENCE.parent/'task227'
    raw = read(historical/'official-builds.json')
    summary = read(historical/'official-summary.json')
    projects = {name: {} for name in read(EVIDENCE/'official-builds.json')['projects']}
    for name in ('Tizen-Base-Toolchain', 'Tizen-Base-Dev'):
        row = dict(summary['projects'][name])
        data = raw['projects'][name]
        build = data['first_matching_build']
        evidence = next(m for s in data['sources'] for scan in s['inspected']
                        if scan['build'] == build['name'] for m in scan['manifests'] if m['contains_merge'])
        revision = re.search(r'revision="([0-9a-f]{40})"', evidence['llvm'][0])[1]
        bolt = next(json.loads(line['text'][line['text'].index('{'):])
                    for line in build['architectures']['x86_64']['lines']['bolt']
                    if '"profile_sha256"' in line['text'])
        filename = name.lower() + '-official-qualification.json'
        record(EVIDENCE/filename, {**row, 'revision': revision, 'fdata_sha256': bolt['profile_sha256']})
        projects[name] = {'published': filename}
    record(EVIDENCE/'official-qualification.json', {'projects': projects})


def main():
    old = read(EVIDENCE.parent/'task225/qualification-inputs.json')
    old['manifest'] = '../task225/' + old['manifest']
    old['official'] = 'official-qualification.json'
    official_rows()
    variant_evidence = {'compiler_manifest': 'manifest.json',
                        'variant_names': ['B0', 'B1', 'B3']}
    old['benchmarks']['D'] = variant_evidence
    if (EVIDENCE/'benchmark-conclusion.json').is_file():
        variant_evidence.update(multi='multi/multi-paired.json', single='single/single-paired.json',
                                totals='aggregate.json',
                                controlled=read(EVIDENCE/'benchmark-conclusion.json')['controlled'])
    index = EVIDENCE/'qualification-inputs.json'
    record(index, old)
    refresh = REPORT/'tools/skills/tizen-llvm-offline-profile/scripts/refresh.py'
    argv = [sys.executable, '-B', refresh, 'export', '--evidence', index, '--output']
    output = EVIDENCE/'qualification.md'
    repeat = DATA/'qualification-repeat.md'
    subprocess.run([*argv, output], check=True)
    subprocess.run([*argv, repeat], check=True)
    if output.read_bytes() != repeat.read_bytes():
        raise RuntimeError('Qualification export is not byte deterministic')


if __name__ == '__main__':
    main()
