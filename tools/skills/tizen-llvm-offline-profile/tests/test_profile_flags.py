import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import profile_flags


def row(flags, directory, output='lib/core.cpp.o'):
    return {'directory': directory, 'file': 'core.cpp', 'output': output,
            'command': f'clang++ {flags} -c core.cpp -o {output}'}


class FlagTests(unittest.TestCase):
    expected = '-march=nehalem -mtune=generic -msse4.2 -mfpmath=sse -O3 -ffunction-sections -flto=thin'

    def compare(self, flags):
        return profile_flags.compare([row(flags, '/G1')], [row(self.expected, '/G4')], lambda _: False)

    def test_equal_with_different_profile_actions(self):
        result = self.compare(self.expected + ' -fprofile-generate -mllvm -vp-counters-per-site=1.5'
                              ' -Xclang -mllvm -Xclang -vp-counters-per-site=1.5')
        self.assertEqual(result['status'], 'PASS')
        self.assertEqual(result['g1_edges'], 1)

    def test_missing_march_fails(self):
        result = self.compare(self.expected.replace('-march=nehalem ', ''))
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('-march=nehalem', result['differences']['lib/core.cpp.o']['g4'])

    def test_debug_changes_are_reported(self):
        result = self.compare(self.expected + ' -g2 -gdwarf-4 -fdebug-prefix-map=/G1=.')
        self.assertEqual(result['status'], 'PASS')
        self.assertIn('-gdwarf-4', result['debug_only_recorded']['lib/core.cpp.o']['g1'])

    def test_different_thinlto_fails(self):
        result = self.compare(self.expected.replace('-flto=thin', '-flto=full'))
        self.assertEqual(result['status'], 'FAIL')

    def test_expanded_recipe_uses_project_flags(self):
        expanded = ('package\n%build\nTIZEN_LLVM_RELEASE=0\n'
                    'CFLAGS="$CFLAGS -O3 -flto=thin"\nCXXFLAGS="$CXXFLAGS -O3 -flto=thin"\n'
                    '# END TIZEN_LLVM_FIXED_FLAGS\n'
                    'cmake \\\n    -G Ninja \\\n    -DCMAKE_CXX_FLAGS="$CXXFLAGS" \\\n'
                    '    -DLLVM_PROFDATA_FILE="$llvm_pgo_profile_dir/clang.profdata" \\\n'
                    '    -DLLVM_ENABLE_LTO=Thin \\\n    ../llvm\n'
                    'echo Configure completed\n%install\n')
        args = profile_flags.evaluated_options(expanded, '-march=nehalem -msse4.2')
        self.assertIn('-DCMAKE_CXX_FLAGS=-march=nehalem -msse4.2 -O3 -flto=thin', args)
        self.assertIn('-DLLVM_ENABLE_LTO=Thin', args)
        self.assertEqual(args[-1], '../llvm')

    def test_stock_rpm_flags_cannot_satisfy_snapshot_contract(self):
        config = 'Optflags: x86_64 %{__optflags} -m64 -march=nehalem -msse4.2 -mfpmath=sse\n'
        self.assertEqual(profile_flags.missing_project_options(config, '-m64 -O2'),
                         ['-march=nehalem', '-msse4.2', '-mfpmath=sse'])
