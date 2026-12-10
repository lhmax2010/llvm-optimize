#!/usr/bin/env python3
"""Measure ordinary LLVM IR PGO lookups from per-TU Clang diagnostics."""
import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryFile


SYMBOL = r'(?:"(?:[^"\\]|\\[0-9a-fA-F]{2})*"|[-.$\w]+)'
DEFINITION = re.compile(rf'^define (?P<linkage>.*?)@(?P<name>{SYMBOL})\(')
DUMP = re.compile(r'^; \*\*\* IR Dump After PGOInstrumentationUse')
WARNING = re.compile(
    r'\b(?P<kind>function control flow change detected \(hash mismatch\)|'
    r'no profile data available for function) (?P<name>.+?) '
    r'Hash = \d+ up to (?P<discarded>\d+) count discarded')
PROFILE_NAME = re.compile(r'^  (\S.*):$')
PROFILE_HASH = re.compile(r'^    Hash: (0x[0-9a-fA-F]+)$')
PROFILE_BLOCKS = re.compile(r'^    Block counts: \[(.*)\]$')
MAX_COUNTER = (1 << 64) - 1


def profile_weights(lines):
    """Return one weight per IR PGO name, using LLVM's maximum over CFG hashes."""
    records = defaultdict(dict)
    name = hash_value = None
    ir_profile = False
    for raw in lines:
        line = raw.rstrip()
        if line.startswith('Instrumentation level:'):
            ir_profile = bool(re.match(r'Instrumentation level: IR(?:\s|$)', line))
        elif match := PROFILE_NAME.fullmatch(line):
            if name is not None:
                raise ValueError(f'Incomplete profile counter record for {name}')
            name = match[1]
        elif match := PROFILE_HASH.fullmatch(line):
            hash_value = int(match[1], 16)
        elif match := PROFILE_BLOCKS.fullmatch(line):
            if name is None or hash_value is None or hash_value in records[name]:
                raise ValueError(f'Missing or duplicated profile identity: {line}')
            counters = [int(value) for value in match[1].split(',')] if match[1] else []
            if not counters or any(value < 0 or value > MAX_COUNTER for value in counters):
                raise ValueError(f'Invalid IR block counters for {name}')
            records[name][hash_value] = min(MAX_COUNTER, sum(
                count for count in counters if count != MAX_COUNTER))
            name = hash_value = None
    if not ir_profile or not records or name is not None:
        raise ValueError('Expected a complete ordinary IR llvm-profdata show --all-functions --counts dump')
    return {name: max(counts.values()) for name, counts in records.items()}


def ir_string(value):
    if value.startswith('"') and value.endswith('"'):
        value = value[1:-1]
    encoded = re.sub(rb'\\([0-9a-fA-F]{2})', lambda match: bytes([int(match[1], 16)]),
                     value.encode('utf-8'))
    return encoded.decode('utf-8')


def local_names(source, symbol):
    return f'{source};{symbol}', f'{source}:{symbol}'


def parse_tu(lines, profile):
    """Resolve warnings against the definitions in exactly one post-lookup IR dump."""
    definitions = {}
    diagnostics = {}
    entry_counts = set()
    canonical_names = {}
    source = None
    dumps = 0
    for raw in lines:
        line = raw.rstrip()
        if found := WARNING.search(line):
            original = found['name']
            result = ('mismatch' if found['kind'].endswith('(hash mismatch)') else 'missing',
                      int(found['discarded']))
            if original in diagnostics and diagnostics[original] != result:
                raise ValueError(f'Conflicting lookup warnings in one TU: {original}')
            diagnostics[original] = result
        if DUMP.match(line):
            dumps += 1
            continue
        if dumps != 1:
            continue
        if line.startswith('source_filename = '):
            source = ir_string(line.split(' = ', 1)[1])
        elif match := DEFINITION.match(line):
            name = ir_string(match['name'])
            local = bool({'internal', 'private'} & set(match['linkage'].split()))
            prof = re.search(r'!prof !(\d+)', line)
            pgo = re.search(r'!PGOFuncName !(\d+)', line)
            definitions[name] = (local, prof[1] if prof else None, pgo[1] if pgo else None)
        elif match := re.match(r'^!(\d+) = !\{!"function_entry_count", i64 \d+', line):
            entry_counts.add(match[1])
        elif match := re.fullmatch(r'!(\d+) = !\{!(' + SYMBOL + r')\}', line):
            canonical_names[match[1]] = ir_string(match[2])
    if dumps != 1 or source is None:
        raise ValueError('Expected one complete post-PGOInstrumentationUse IR dump per translation unit')
    unresolved = {name: 'warning symbol absent from IR' for name in diagnostics.keys()-definitions.keys()}
    observed = {}
    for original, (local, entry, pgo) in definitions.items():
        symbol = original.removeprefix('\x01')
        candidates = local_names(source or '<unknown>', symbol) if local else (symbol,)
        if pgo in canonical_names:
            canonical = canonical_names[pgo]
            if canonical != candidates[0]:
                unresolved[canonical] = 'IR PGO name uses an unsupported source prefix'
                continue
        name = next((item for item in candidates if item in profile), candidates[0])
        diagnostic = diagnostics.get(original)
        if diagnostic and diagnostic[0] == 'mismatch':
            if name not in profile or diagnostic[1] != profile[name]:
                unresolved[name] = 'discarded count does not agree with the indexed profile'
                continue
            outcome = 'mismatch'
        elif diagnostic and diagnostic[0] == 'missing':
            if name in profile:
                unresolved[name] = 'lookup reported missing for a name in the indexed profile'
                continue
            outcome = 'missing'
        elif entry in entry_counts and name in profile:
            outcome = 'matched'
        else:
            unresolved[name] = 'no lookup warning or real function-entry metadata'
            continue
        if name in observed and observed[name] != outcome:
            raise ValueError(f'Multiple definitions with distinct outcomes in one TU: {name}')
        observed[name] = outcome
    return source, observed, unresolved


def measure(profile, logs):
    outcomes = defaultdict(set)
    kept_unresolved = {}
    sources = []
    for path in logs:
        try:
            with path.open(encoding='utf-8') as stream:
                source, found, unresolved = parse_tu(stream, profile)
        except ValueError as error:
            raise ValueError(f'{path}: {error}') from error
        sources.append(source)
        for name, state in found.items():
            outcomes[name].add(state)
        if unresolved:
            kept_unresolved[str(path)] = unresolved

    groups = {'matched': [], 'mismatch': [], 'missing': []}
    mixed = {}
    for name, states in sorted(outcomes.items()):
        if len(states) != 1:
            mixed[name] = sorted(states)
        key = 'mismatch' if 'mismatch' in states else 'matched' if 'matched' in states else 'missing'
        groups[key].append(name)
    unresolved_names = {name for items in kept_unresolved.values() for name in items}
    absent = sorted(profile.keys()-outcomes.keys()-unresolved_names)
    total = sum(profile.values())
    mismatch = sum(profile[name] for name in groups['mismatch'])
    absent_count = sum(profile[name] for name in absent)
    complete = bool(total and outcomes) and not kept_unresolved

    def ratio(count):
        return {'count': count, 'total': total, 'fraction': str(Fraction(count, total)) if total else None,
                'ratio': count/total if total else None}

    return {'complete': complete, 'translation_units': sources, 'profile_functions': len(profile),
            'profile_total_count': total, 'counts': {key: len(names) for key, names in groups.items()},
            'functions': groups, 'mixed_outcomes': mixed, 'unclassified': kept_unresolved,
            'mismatch_weight': ratio(mismatch) if complete else None,
            'observed_mismatch_weight': ratio(mismatch),
            'profile_only': {'functions': absent if complete else None,
                             'function_count': len(absent) if complete else None,
                             'weight': ratio(absent_count) if complete else None},
            'count_definition': 'Sum of IR block counters, maximum across CFG hashes for each PGO name.',
            'deduplication': 'One entry per PGO name. Any mismatch takes precedence. '
                             'Local names retain the source filename prefix.'}


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--llvm-profdata', required=True, help='Matching llvm-profdata executable')
    parser.add_argument('--profdata', type=Path, required=True)
    logs = parser.add_mutually_exclusive_group(required=True)
    logs.add_argument('--log', type=Path, action='append', help='One log per successful compile')
    logs.add_argument('--log-list', type=Path, help='UTF-8 file with one successful compile log path per line')
    parser.add_argument('--output', type=Path, required=True)
    return parser


def main():
    parser = argument_parser()
    args = parser.parse_args()
    try:
        logs = args.log if args.log_list is None else [
            args.log_list.parent / name for name in args.log_list.read_text(encoding='utf-8').splitlines()
            if name
        ]
        if not logs or len({path.resolve() for path in logs}) != len(logs):
            raise ValueError('Empty or duplicated translation unit log list')
        with TemporaryFile(mode='w+', encoding='utf-8', dir=args.output.parent) as shown:
            subprocess.run([args.llvm_profdata,'show','--all-functions','--counts',args.profdata],
                           check=True, stdout=shown, text=True, timeout=120)
            shown.seek(0)
            weights = profile_weights(shown)
        result = measure(weights, logs)
        with args.profdata.open('rb') as profile:
            result['profdata_sha256'] = hashlib.file_digest(profile, 'sha256').hexdigest()
        args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f'PGO measurement failed: {error}\n')
    return 0 if result['complete'] else 2


if __name__ == '__main__':
    sys.exit(main())
