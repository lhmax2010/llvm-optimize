from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import pgo_match


def profile_output(records):
    return ['Counters:', *(line
        for name, hash_value, counts in records
        for line in (f'  {name}:', f'    Hash: 0x{hash_value:x}',
                     f'    Block counts: [{", ".join(map(str, counts))}]')),
        'Instrumentation level: IR  entry_first = 0']


def tu(source, definitions, *warnings):
    return '\n'.join((*warnings,
        '; *** IR Dump After PGOInstrumentationUse on [module] ***',
        f'source_filename = "{source}"', *definitions,
        '!1 = !{!"function_entry_count", i64 0}',
        '!2 = !{!"function_entry_count", i64 4}',
    ))+'\n'


def warning(name, count):
    return (f'warning: TU: function control flow change detected (hash mismatch) {name} '
            f'Hash = 42 up to {count} count discarded [-Wbackend-plugin]')


class PgoMatchTests(unittest.TestCase):
    def test_counter_sum_and_hash_deduplication(self):
        data = profile_output([('hot', 1, [2, 5]), ('hot', 2, [3, 8]),
                               ('a/a.cpp;twin', 1, [4]), ('b/a.cpp;twin', 1, [99]),
                               ('cold', 1, [0])])
        self.assertEqual(pgo_match.profile_weights(data),
                         {'hot': 11, 'a/a.cpp;twin': 4, 'b/a.cpp;twin': 99, 'cold': 0})

    def test_invalid_and_partial_profile_is_rejected(self):
        data = profile_output([('h', 1, [4])])
        for bad in (data[:-1], data[:3]+data[4:],
                    profile_output([('h', 1, [4]), ('h', 1, [5])])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pgo_match.profile_weights(bad)

    def test_llvm_ir_names_and_escaped_symbols(self):
        data = tu('one/a.cc', [
            r'define internal i32 @"static\2esymbol"() !prof !2 {',
            'define i32 @newly_added() {',
        ], 'warning: one/a.cc: no profile data available for function newly_added Hash = 1 up to 0 count discarded')
        source, found, rejected = pgo_match.parse_tu(data.splitlines(), {'one/a.cc;static.symbol': 4})
        self.assertEqual(source, 'one/a.cc')
        self.assertEqual(found, {'one/a.cc;static.symbol': 'matched', 'newly_added': 'missing'})
        self.assertFalse(rejected)

    def test_match_mismatch_and_profile_only_are_disjoint_and_deduplicated(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            data = tu('one/a.cc', ['define linkonce_odr i32 @shared() comdat {',
                                 'define internal i32 @twin() !prof !2 {'], warning('shared', 70))
            a = root/'a.log'
            a.write_text(data)
            b = root/'b.log'
            b.write_text(data.replace('one/a.cc','two/a.cc'))
            profile = {'shared':70,'one/a.cc;twin':4,'two/a.cc;twin':6,'removed':20}
            result = pgo_match.measure(profile,[a,b])
        self.assertTrue(result['complete'])
        self.assertEqual(result['functions']['mismatch'], ['shared'])
        self.assertEqual(result['functions']['matched'], ['one/a.cc;twin','two/a.cc;twin'])
        self.assertEqual(result['mismatch_weight']['fraction'], '7/10')
        self.assertEqual(result['profile_only']['functions'], ['removed'])
        self.assertEqual(result['profile_only']['weight']['fraction'], '1/5')

    def test_a_zero_count_match_requires_real_metadata(self):
        source = tu('cold.cc', ['define i32 @cold() !prof !1 {'])
        _, found, rejected = pgo_match.parse_tu(source.splitlines(), {'cold':0})
        self.assertEqual(found, {'cold':'matched'})
        self.assertFalse(rejected)

    def test_no_lookup_metadata_and_mismatched_accounting_fail_closed(self):
        no_evidence = tu('one.cpp', ['define i32 @f() {'])
        discrepant = tu('one.cpp', ['define i32 @f() {'], warning('f', 6))
        profile = {'f':5}
        with TemporaryDirectory() as temp:
            path = Path(temp)/'tu.log'
            for case in (no_evidence, discrepant):
                with self.subTest(case=case):
                    path.write_text(case)
                    rec = pgo_match.measure(profile,[path])
                    self.assertFalse(rec['complete'])
                    self.assertIsNone(rec['mismatch_weight'])
                    self.assertIsNone(rec['profile_only']['functions'])
                    self.assertIn('f', rec['unclassified'][str(path)])

    def test_many_logs_can_use_a_list_without_expanding_the_command_line(self):
        args = pgo_match.argument_parser().parse_args(
            ['--llvm-profdata', 'llvm-profdata', '--profdata', 'run.profdata',
             '--log-list', 'build/logs.txt', '--output', 'report.json'])
        self.assertEqual(args.log_list, Path('build/logs.txt'))
        self.assertIsNone(args.log)

    def test_incomplete_log_is_not_a_clean_build(self):
        for text in ('warning only', tu('a.cc', ['define i32 @f() {'])*2):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'one complete'):
                pgo_match.parse_tu(text.splitlines(), {'f':4})
