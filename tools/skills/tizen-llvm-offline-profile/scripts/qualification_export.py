"""Render the external qualification summary from local, immutable evidence."""

import hashlib
import json
import math
from pathlib import Path
import re
import tempfile

import manifest
from pgo_pair import STAGES


PROJECTS = {'T': 'Tizen-Base-Toolchain', 'D': 'Tizen-Base-Dev'}
FORBIDDEN = re.compile(
    r'github|lhmax|sandbox|codex|claude|kimi|\bai\b|\btask[ ._/#-]*\d+'
    r'|(?:^|[\s`"\x27(=])/(?!/)[a-z0-9_.-]+/'
    r'|(?:^|[\s`"\x27(=])[a-z]:[\\/]|\bfile://',
    re.IGNORECASE | re.MULTILINE,
)
STAGE_STATUS = {
    'PASS': 'pass', 'COMPLETE': 'pass', 'REUSED': 'verified reuse',
    'STOP': 'stopped', 'FAIL': 'failed', 'INTERRUPTED': 'interrupted',
    'SKIPPED': 'pending',
}


def sha256(text):
    if not isinstance(text, str) or not re.fullmatch(r'[a-f0-9]{64}', text):
        raise ValueError('Invalid SHA256 in qualification evidence')
    return text


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError('Invalid numeric qualification evidence')
    return value


def counter(value):
    if type(value) is not int:
        raise ValueError('Expected an integer counter in qualification evidence')
    return number(value)


def status(value):
    return STAGE_STATUS[value] if value else 'recorded'


def bolt_row(label, counts):
    if not all(key in counts for key in ('N', 'M', 'S', 'U', 'Q', 'R', 'S_over_N')):
        return f'| {label} | pending | | | | | | |'
    values = ' | '.join(f'{counter(counts[key]):,}' for key in ('N', 'M', 'S', 'U', 'Q'))
    return f'| {label} | {values} | {number(counts["R"]):.6%} | {number(counts["S_over_N"]):.6%} |'


def check_asset(observed, expected):
    if observed and any(observed.get(key) != expected[key] for key in ('sha256', 'bytes')):
        raise ValueError('Profile asset in qualification evidence does not match the release manifest')


def artifact(receipt, basename):
    details = receipt.get('worker', {}).get('details', {})
    records = [*receipt.get('artifacts', []), *details.get('artifacts', [])]
    for row in (receipt.get('profile'), receipt):
        if isinstance(row, dict) and 'path' in row:
            records.append(row)
    matches = [row for row in records if Path(row['path']).name == basename]
    if any(row != matches[0] for row in matches):
        raise ValueError('Conflicting artifact records in stage receipt')
    return matches[0] if matches else None


class Evidence:
    def __init__(self, index):
        self.index = index.resolve(strict=True)
        self.paths = {self.index}
        self.data = json.loads(self.index.read_bytes())

    def read(self, reference):
        if not reference:
            return {}, None
        if isinstance(reference, str):
            reference = {'path': reference}
        path = (self.index.parent / reference['path']).resolve()
        self.paths.add(path)
        try:
            payload = path.read_bytes()
        except FileNotFoundError:
            return {}, None
        digest = hashlib.sha256(payload).hexdigest()
        if 'sha256' in reference and digest != sha256(reference['sha256']):
            raise ValueError('Qualification receipt SHA256 differs from the evidence index')
        return json.loads(payload), digest

    def training(self, lines):
        lines.extend(('', '## Ordered training inputs', ''))
        rows, _ = self.read(self.data.get('training'))
        if not rows:
            lines.append('Training inputs: pending.')
            return
        if len(rows) != 23 or len({row['name'] for row in rows}) != len(rows):
            raise ValueError('Expected 23 distinct ordered training entries')
        lines.extend((
            'Each project has 23 single-file compiles for IR training and the same ordered inputs for BOLT.',
            'The workload uses ten preprocessed LLVM sources for each of ARMv7 and AArch64, plus three synthetic sources.',
            '', '| # | Target | Input | Bytes | SHA256 |', '| ---: | --- | --- | ---: | --- |',
        ))
        for index, row in enumerate(rows, 1):
            filename = Path(row['file']).name
            if not re.fullmatch(r'[a-zA-Z0-9_.+-]+', filename):
                raise ValueError('Invalid training input name')
            target = {'armv7l-tizen-linux-gnueabi': 'armv7l',
                      'aarch64-tizen-linux-gnu': 'aarch64'}[row['target']]
            lines.append(f'| {index} | {target} | `{filename}` | {counter(row["bytes"]):,} | `{sha256(row["sha256"])}` |')

    def generation(self, lines, project, inputs, pair):
        counts = {}
        for index, stage in enumerate(STAGES, 1):
            label = f'G{index}'
            receipt, digest = self.read(inputs.get('stages', {}).get(label))
            if not receipt:
                lines.append(f'| {project} | {label} | pending | pending | pending |')
                continue
            reported = receipt.get('stage', receipt.get('step'))
            recovery = label == 'G1' and reported == 'G1 recovery preflight'
            if recovery:
                reported = label
            if (receipt.get('project', project) != project or
                    reported not in (None, stage, label, f'{label}-{project}')):
                raise ValueError('Stage or project in qualification receipt does not match its index')
            meaning = status(receipt.get('status') or ('PASS' if receipt.get('identity') else None))
            if recovery:
                meaning += ' at initial handoff, retained compiler recorded'
            seconds = receipt.get('seconds')
            elapsed = f'{number(seconds):.3f}' if seconds is not None else 'pending'
            for field, basename in (('profdata', 'clang.profdata'), ('bolt_profile', 'clang.fdata')):
                check_asset(artifact(receipt, basename), pair[field])
            if label == 'G7':
                counts = receipt.get('counts', receipt)
                if 'N' not in counts:
                    counts, _ = self.read(inputs.get('generation_bolt'))
                    counts = counts.get('counts', counts)
            lines.append(f'| {project} | {label} | {meaning} | {elapsed} | `{digest}` |')
        provenance, _ = self.read(inputs.get('provenance'))
        if provenance:
            selected = provenance['manifest']['pair']
            if selected != pair:
                raise ValueError('Generation provenance refers to a different manifest pair')
            counts = provenance['bolt_match']
        return counts

    @staticmethod
    def audit(lines, audit, project, profile, pair, version, manifest_sha, snapshot=None):
        gates = audit['x86_gates']
        edition = audit['overview']['input_revisions']['platform/upstream/llvm']
        if (not re.fullmatch(r'[a-f0-9]{40}', edition) or not audit.get('verified_input_revision')
                or audit['expected_profile'] != profile):
            raise ValueError('Unexpected revision or project in package audit')
        if snapshot and snapshot != audit['overview']['snapshot']:
            raise ValueError('QB snapshot differs from the generation configuration')
        rows = audit['architectures']
        log = rows['x86_64']['logs']['llvm']
        selection = log.get('profile_selected', [])
        if len(selection) > 1:
            raise ValueError('Conflicting profile selection records in package audit')
        if selection:
            state = selection[0]['state']
            if state['project'] != profile or sha256(state['manifest_sha256']) != manifest_sha:
                raise ValueError('Selected profile pair or manifest identity differs from the release')
            check_asset(state['profdata'], pair['profdata'])
            check_asset(state['bolt'], pair['bolt_profile'])
        versions = log.get('version_prepare', [])
        if any(row['version'] != version for row in versions):
            raise ValueError('LLVM version in package audit differs from the release')
        count = 0
        runtime = gates.get('runtime', [])
        for row in runtime:
            count += sum(counter(row[key]) for key in ('archives', 'objects', 'executables', 'shared_libraries'))
        timelines = gates.get('timeline', [])
        checks = gates.get('ninja', [])
        if len(timelines) != len(checks):
            raise ValueError('Ninja timing and result counts disagree')
        arch_status = ', '.join(
            f'{arch} {dict(succeeded="pass", failed="failed").get(rows.get(arch, {}).get("llvm_status"), "pending")}'
            for arch in ('x86_64', 'aarch64', 'armv7l'))
        build = counter(audit['overview']['build'])
        lines.append(f'- {project} at `{edition}`: {arch_status}. '
                     f'Profile pair {profile if selection else "pending"}. '
                     f'Version check {"pass" if versions and selection else "pending"}. '
                     f'[Build results](https://quickbuild.tizen.org/build/{build})')
        for index, (time, check) in enumerate(zip(timelines, checks), 1):
            budget = time.get('budget_seconds')
            budget_text = f'{counter(budget)} s' if budget is not None else 'missing'
            lines.append(f'  - Ninja {index}: {number(time["seconds"]):.3f} s, budget {budget_text}, '
                         f'{counter(time["workers"])} workers, {counter(time["ninja_calls"])} calls, '
                         f'{counter(check["violation_count"])} violations.')
        if len(checks) < 2:
            lines.append('  - Remaining Ninja checks: pending.')
        strip = gates.get('checks', {}).get('strip_pass')
        strip_text = {True: 'pass', False: 'failed', None: 'pending'}[strip]
        runtime_text = f'{count} files ({status(runtime[-1]["status"])})' if runtime else 'pending'
        retries = gates.get('archive_member_retries')
        lines.append(f'  - Runtime audit: {runtime_text}. Strip: {strip_text}. '
                     f'Archive member retries: {counter(retries) if retries is not None else "pending"}.')
        stale = gates.get('stale', [])
        if len(stale) > 1:
            raise ValueError('Conflicting BOLT match records in package audit')
        if stale and sha256(stale[0]['profile_sha256']) != pair['bolt_profile']['sha256']:
            raise ValueError('BOLT profile identity in package audit differs from the release')
        return stale[0]['values'] if stale else {}, edition

    def benchmarks(self, lines):
        lines.extend(('', '## Compiler benchmarks', '',
                      'CPU ratios use the geometric mean of paired translation-unit ratios. '
                      'Median round totals summarize aggregate CPU time per round.'))
        entries = self.data.get('benchmarks', {})
        for project, name in PROJECTS.items():
            lines.extend(('', f'### {name}', ''))
            if not entries.get(project):
                lines.append('Pending.')
                continue
            entry = entries[project]
            if entry.get('historical') is True:
                lines.extend(('Earlier controlled run. The results apply to the compiler inputs tested in that run.', ''))
            if entry.get('controlled') is False:
                lines.extend(('Measured under uncontrolled conditions. No formal benchmark conclusion.', ''))
            unoptimized, bolt, combined = entry.get('variant_names', ('V0', 'V1', 'V3'))
            compiler_manifest, _ = self.read(entry.get('compiler_manifest'))
            if compiler_manifest:
                lines.extend(('| Compiler | Bytes | SHA256 | BOLT sections |', '| --- | ---: | --- | --- |'))
                for label, key in (('Unoptimized', unoptimized), ('BOLT only', bolt), ('PGO+BOLT', combined)):
                    variant = compiler_manifest['variants'][key]
                    sections = 'yes' if variant['bolt_sections'] else 'no'
                    lines.append(f'| {label} | {counter(variant["clang_bytes"]):,} | '
                                 f'{sha256(variant["clang_sha256"])} | {sections} |')
                lines.append('')
            totals, _ = self.read(entry.get('totals'))
            lines.extend(('| Run | TUs | Rounds | PGO+BOLT / unoptimized [95% CI] | PGO+BOLT / BOLT only [95% CI] |',
                          '| --- | ---: | ---: | --- | --- |'))
            secondary = []
            reductions = []
            for key, label in (('multi', 'Multi-thread'), ('single', 'Single-thread')):
                paired, _ = self.read(entry.get(key))
                if not paired:
                    lines.append(f'| {label} | pending | pending | pending | pending |')
                    continue
                values = [paired['pairs'][f'{combined}/{base}']['groups']['all']
                          for base in (unoptimized, bolt)]
                if values[0]['tus'] != values[1]['tus']:
                    raise ValueError('Paired benchmark populations differ')
                ratios = []
                for val in values:
                    ratio, (low, high) = number(val['ratio']), tuple(map(number, val['ci']))
                    if not low <= ratio <= high:
                        raise ValueError('Invalid benchmark confidence interval')
                    ratios.append(f'{ratio:.4f} [{low:.4f}, {high:.4f}]')
                lines.append(f'| {label} | {counter(values[0]["tus"])} | {counter(paired["rounds"])} | '
                             + ' | '.join(ratios) + ' |')
                reductions.append(f'{label.lower()} {(1-values[0]["ratio"]):.1%} / {(1-values[1]["ratio"]):.1%}')
                if key in totals:
                    total = totals[key]
                    cpu = [number(total['cpu'][variant]['total']['median'])
                           for variant in (unoptimized, bolt, combined)]
                    medians = ' / '.join(f'{value:.3f}' for value in cpu)
                    identical = counter(total['formal_pairs'].get('IDENTICAL', 0))
                    other = sum(counter(value) for label, value in total['formal_pairs'].items()
                                if label != 'IDENTICAL')
                    secondary.append(f'- {label} median CPU seconds (unoptimized / BOLT only / PGO+BOLT): {medians}. '
                                     f'Formal object comparisons: {identical:,} identical, {other:,} other.')
            if reductions:
                lines.extend(('', 'Paired CPU time reductions versus unoptimized / BOLT only: '
                              + ', '.join(reductions) + '.'))
            lines.extend(('', *(secondary or ['Round-total medians and object results: pending.'])))

    @staticmethod
    def published_build(lines, name, row, profile, pair, version, revision):
        url = row['url']
        if not re.fullmatch(
                rf'https://download\.tizen\.org/(?:RBS|snapshots)/TIZEN/Tizen/{re.escape(name)}/'
                r'tizen-[a-z-]+_\d{8}\.\d{6}/', url):
            raise ValueError('Invalid official Tizen build URL')
        if (row['revision'] != revision or row['selected_profile'] != profile or row['version'] != version
                or sha256(row['profdata_sha256']) != pair['profdata']['sha256']
                or sha256(row['fdata_sha256']) != pair['bolt_profile']['sha256']):
            raise ValueError('Official build does not match the release identity')
        states = row['architecture_status']
        labels = {'succeeded': 'pass', 'failed': 'failed', 'unresolvable': 'unresolvable',
                  'blocked': 'blocked', 'excluded': 'excluded'}
        arch_status = ', '.join(f'{arch} {labels.get(states.get(arch), "pending")}'
                                for arch in ('x86_64', 'aarch64', 'armv7l'))
        lines.append(f'- {name}: {arch_status}. Profile pair {profile}. '
                     f'Version check {"pass" if row["version_check_pass"] else "pending"}. [Build results]({url})')
        for index, (timing, violations) in enumerate(
                zip(row['ninja_timings'], row['ninja_violations'], strict=True), 1):
            lines.append(f'  - Ninja {index}: {number(timing["seconds"]):.3f} s, '
                         f'budget {counter(timing["budget_seconds"])} s, {counter(timing["workers"])} workers, '
                         f'{counter(timing["ninja_calls"])} calls, {counter(violations)} violations.')
        lines.append(f'  - Runtime audit: {counter(row["runtime_files"])} files ({status(row["runtime_audit"])}). '
                     f'Strip: {status(row["strip_gate"])}.')
        return row['bolt']

    def render(self, config=None):
        doc, digest = self.read(self.data.get('manifest'))
        lines = ['# LLVM PGO and BOLT profile qualification', '']
        if not doc:
            lines.append('Release manifest and asset-bound qualification: pending.')
            self.training(lines)
            self.benchmarks(lines)
            return '\n'.join(lines) + '\n'
        version = doc['llvm_version']
        if not re.fullmatch(r'[a-zA-Z0-9_.+~^-]+', version):
            raise ValueError('Invalid LLVM release version for qualification export')
        revision = self.data.get('release_revision')
        if revision is not None and not re.fullmatch(r'[a-f0-9]{40}', revision):
            raise ValueError('Invalid release revision for qualification export')
        lines.extend((f'LLVM {version}. Manifest SHA256 `{digest}`.', '', '## Released assets', '',
                      '| Pair | Compressed file | Raw bytes | Raw SHA256 | XZ bytes | XZ SHA256 |',
                      '| --- | --- | ---: | --- | ---: | --- |'))
        pairs = {p: manifest.select(doc, p, True, True, llvm_version=version) for p in PROJECTS}
        for p, pair in pairs.items():
            if manifest.select(doc, p, True, False, llvm_version=version)['profdata'] != pair['profdata']:
                raise ValueError('PGO-only and paired manifest entries disagree')
            for field in ('profdata', 'bolt_profile'):
                f = pair[field]
                lines.append(f'| {p} | `{f["file"]}` | {f["bytes"]:,} | `{f["sha256"]}` | '
                             f'{f["xz_bytes"]:,} | `{f["xz_sha256"]}` |')
        self.training(lines)
        lines.extend(('', '## Generation receipts', '',
                      'G1 builds the instrumented compiler. G2 trains it and G3 merges the raw profiles. '
                      'G4 builds the PGO compiler. G5 relinks it for BOLT and G6 instruments and trains it. '
                      'G7 checks BOLT matching and G8 compresses the assets and writes the manifest.',
                      '',
                      '| Pair | Stage | Receipt status | Seconds | Receipt SHA256 |',
                      '| --- | --- | --- | ---: | --- |'))
        projects = self.data.get('projects', {})
        counts = {f'{p} generation': self.generation(lines, p, projects.get(p, {}), pairs[p]) for p in PROJECTS}
        warnings, _ = self.read(self.data.get('training_warnings'))
        if warnings:
            if (warnings['G3_train_inputs_match_G2_artifacts'] is not True
                    or counter(warnings['training_profraw_count']) != 23):
                raise ValueError('Training warning receipt does not establish which inputs were merged')
            by_stage = warnings['original_warning_provenance']['by_stage']
            lines.extend(('', f'Toolchain static-counter warnings: {counter(by_stage["instrumented-build"])} '
                          f'during the instrumented build and {counter(by_stage["ir-train"])} '
                          f'during training. The merge used {counter(warnings["training_profraw_count"])} training profiles.'))
            if sha256(warnings['published_T_profdata_sha256']) != pairs['T']['profdata']['sha256']:
                raise ValueError('Training diagnostic receipt refers to a different Toolchain profile')
        lines.extend(('', '## Qualification builds', ''))
        for p, name in PROJECTS.items():
            audit, _ = self.read(projects.get(p, {}).get('qb'))
            snapshot = (config or {}).get('projects', {}).get(p, {}).get('qb_snapshot')
            if audit:
                counts[f'{p} qualification build'], edition = self.audit(
                    lines, audit, name, p, pairs[p], version, digest, snapshot)
                if revision and edition != revision:
                    raise ValueError('Qualification builds do not use the same release revision')
                revision = edition
            else:
                counts[f'{p} qualification build'] = {}
                lines.append(f'- {name}: pending.')
        lines.extend(('', '## First official builds after merge', ''))
        official, _ = self.read(self.data.get('official'))
        for name, row in sorted(official.get('projects', {}).items()):
            if not re.fullmatch(r'Tizen-Base(?:-[a-zA-Z]+)*', name):
                raise ValueError('Invalid official project name')
            p = 'T' if name == PROJECTS['T'] else 'D'
            audit, _ = self.read(row.get('audit'))
            published, _ = self.read(row.get('published'))
            if audit:
                counts[f'{name} official build'], _ = self.audit(lines, audit, name, p, pairs[p], version, digest)
            elif published:
                counts[f'{name} official build'] = self.published_build(
                    lines, name, published, p, pairs[p], version, revision)
            else:
                lines.append(f'- {name}: pending.')
        if not official.get('projects'):
            lines.append('Pending.')
        lines.extend(('', '## BOLT matching', '',
                      'BOLT uses `-stale-threshold=5`. Both R and S/N must be at most 5%.',
                      '', '| Measurement | N | M | S | U | Q | R | S/N |',
                      '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |'))
        lines.extend(bolt_row(label, values) for label, values in counts.items())
        self.benchmarks(lines)
        return '\n'.join(lines) + '\n'


def export(index, output, config_path=None):
    evidence = Evidence(index)
    config = None
    if config_path:
        evidence.paths.add(config_path.resolve(strict=True))
        config = json.loads(config_path.read_bytes())
    text = evidence.render(config)
    if FORBIDDEN.search(text):
        raise ValueError('Forbidden text found in external qualification report')
    target = output.resolve()
    if target in evidence.paths:
        raise ValueError('Qualification output would overwrite input evidence')
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=target.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(text)
            stream.close()
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)
