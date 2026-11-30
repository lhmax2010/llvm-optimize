"""The packaging replay uses the candidate's gates in release order."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from replay_bolt_packaging import replay


class PackagingReplayTest(unittest.TestCase):
    def test_debug_replay_calls_candidate_gates(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            original = root / "qualified"
            original.write_bytes(b"qualified ELF")
            work = root / "new"
            helper = Mock()
            helper.strip_all.return_value = {}
            helper.verify_strip_layout.return_value = {"preserved": True}
            helper.adjust_rpath.return_value = {}
            helper.add_debuglink.return_value = {}
            result = replay(helper, original, root / "ordinary", root / "install",
                            root / "build", work)
            self.assertEqual((work / "clang.bolt").read_bytes(), original.read_bytes())
            self.assertEqual([item[0] for item in helper.method_calls], [
                "installed_baseline", "root_snapshot", "separate_debug_symbols",
                "strip_all", "verify_strip_layout", "adjust_rpath", "add_debuglink",
                "verify_debug_identity", "security_compare", "tiny_gate", "real_gate",
                "compare_root", "save",
            ])
            self.assertEqual(result["status"], "PASS")

    def test_layout_failure_stops_other_actions(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            original = root / "qualified"
            original.write_bytes(b"qualified ELF")
            helper = Mock()
            helper.strip_all.return_value = {}
            helper.verify_strip_layout.side_effect = ValueError("bad LOAD")
            with self.assertRaisesRegex(ValueError, "bad LOAD"):
                replay(helper, original, root / "ordinary", root / "install",
                       root / "build", root / "new", run_debug=False)
            helper.separate_debug_symbols.assert_not_called()
            helper.adjust_rpath.assert_not_called()
            helper.add_debuglink.assert_not_called()
            helper.real_gate.assert_not_called()
