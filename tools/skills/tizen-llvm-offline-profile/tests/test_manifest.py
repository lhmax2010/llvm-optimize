import copy
import lzma
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from manifest import file_identity, generate, spec_version, validate


class ManifestTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.raw = self.root / "raw.profdata"
        self.fdata = self.root / "raw.fdata"
        self.raw.write_bytes(b"profile")
        self.fdata.write_bytes(b"bolt profile")
        self.doc = generate(self.root, "T", "22.1.8", self.raw, self.fdata)

    def test_generate_and_select_two_switch_modes(self):
        self.assertEqual(set(self.doc), {"format", "llvm_version", "profiles"})
        self.assertEqual(self.doc["llvm_version"], "22.1.8")
        self.assertIn("bolt_profile", validate(self.doc, self.root, "T", True, True, llvm_version="22.1.8"))
        self.assertNotIn("bolt_profile", validate(self.doc, self.root, "T", True, False, llvm_version="22.1.8"))

    def test_disabled_fallback(self):
        self.assertEqual(validate(self.doc, self.root, "D", False, True, llvm_version="22.1.8"), {"baseline": True})
        self.assertIsNone(validate(self.doc, self.root, "D", False, False, llvm_version="22.1.8"))

    def test_missing_or_stale_version(self):
        with self.assertRaisesRegex(ValueError, "does not match package LLVM"):
            validate(self.doc, self.root, "T", True, True, llvm_version="22.1.9")
        del self.doc["llvm_version"]
        with self.assertRaisesRegex(ValueError, "missing or invalid llvm_version"):
            validate(self.doc, self.root, "T", True, True, llvm_version="22.1.8")
        self.assertIsNone(validate(self.doc, self.root, "D", False, False, llvm_version="22.1.9"))

    def test_suffixed_versions_are_preserved_and_compared_exactly(self):
        for version in ("22.1.8.1", "22.1.8~rc1"):
            with self.subTest(version=version):
                output = self.root / version
                output.mkdir()
                spec = output / "llvm.spec"
                spec.write_text(f"Version: {version}\n")
                self.assertEqual(spec_version(spec), version)
                doc = generate(output, "D", version, self.raw, self.fdata)
                self.assertEqual(validate(doc, output, "D", True, True,
                                          llvm_version=version)["project"], "D")
                with self.assertRaisesRegex(ValueError, "does not match package LLVM"):
                    validate(doc, output, "D", True, True, llvm_version="22.1.8")

    def test_empty_versions_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing or invalid package LLVM version"):
            validate(self.doc, self.root, "T", True, False, llvm_version="")
        self.doc["llvm_version"] = ""
        with self.assertRaisesRegex(ValueError, "missing or invalid llvm_version"):
            validate(self.doc, self.root, "T", True, False, llvm_version="")
        spec = self.root / "llvm.spec"
        spec.write_text("Version:  \n")
        with self.assertRaisesRegex(ValueError, "literal Version"):
            spec_version(spec)
        with self.assertRaisesRegex(ValueError, "invalid LLVM version"):
            generate(self.root, "T", "", self.raw, self.fdata)

    def test_development_fields_are_rejected(self):
        for field, value in (("status", "READY"), ("pgo_match", "UNKNOWN"), ("provenance", {})):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "unexpected profile manifest fields"):
                validate({**self.doc, field: value}, self.root, "T", True, True, llvm_version="22.1.8")
        self.doc["profiles"][0]["status"] = "READY"
        with self.assertRaisesRegex(ValueError, "unexpected profile mapping fields"):
            validate(self.doc, self.root, "T", True, True, llvm_version="22.1.8")

    def test_placeholder_asset_with_correct_hashes_rejected(self):
        row = self.doc["profiles"][1]["profdata"]
        self.raw.write_bytes(b"PLACEHOLDER\n")
        asset = self.root / row["file"]
        asset.write_bytes(lzma.compress(self.raw.read_bytes()))
        compressed = file_identity(asset)
        row.update(file_identity(self.raw), xz_sha256=compressed["sha256"], xz_bytes=compressed["bytes"])
        with self.assertRaisesRegex(ValueError, "placeholder profile"):
            validate(self.doc, self.root, "T", True, True, llvm_version="22.1.8")

    def test_compressed_digest_rejected(self):
        self.doc["profiles"][1]["profdata"]["xz_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "compressed profile identity"):
            validate(self.doc, self.root, "T", True, True, llvm_version="22.1.8")

    def test_uncompressed_digest_rejected(self):
        self.doc["profiles"][1]["profdata"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "uncompressed profile identity"):
            validate(self.doc, self.root, "T", True, True, llvm_version="22.1.8")

    def test_missing_and_duplicate_mappings(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            validate(self.doc, self.root, "D", True, True, llvm_version="22.1.8")
        self.doc["profiles"].append(copy.deepcopy(self.doc["profiles"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate(self.doc, self.root, "T", True, True, llvm_version="22.1.8")

    def test_path_traversal_rejected(self):
        self.doc["profiles"][1]["profdata"]["file"] = "../unexpected.xz"
        with self.assertRaisesRegex(ValueError, "asset filename"):
            validate(self.doc, self.root, "T", True, True, llvm_version="22.1.8")
