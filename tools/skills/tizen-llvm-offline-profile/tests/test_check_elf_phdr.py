from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import check_elf_phdr
import host_verify


def write_phdr_fixture(path, *, fixed=True, elf64=True, endian='<'):
    # Match the PHDR/LOAD offsets and addresses of the published clang-accel samples.
    # Sparse output preserves those offsets without storing the compiler payload.
    ident = b'\x7fELF' + bytes((2 if elf64 else 1, 1 if endian == '<' else 2, 1)) + bytes(9)
    header_layout = endian + ('HHIQQQIHHHHHH' if elf64 else 'HHIIIIIHHHHHH')
    program_layout = endian + ('IIQQQQQQ' if elf64 else 'IIIIIIII')
    phoff = 0x7800000 if fixed else 0x40
    expected = 0x7a00000 if fixed else 0x40
    span = 2 * struct.calcsize(program_layout)
    load_offset = phoff if fixed else 0
    load_address = expected if fixed else 0
    load_span = phoff - load_offset + span
    phdr_address = expected if fixed else 0x200040
    with path.open('wb') as output:
        output.write(ident)
        output.write(struct.pack(header_layout, 3, 62, 1, 0,
                                 phoff, 0, 0, len(ident) + struct.calcsize(header_layout),
                                 struct.calcsize(program_layout), 2, 0, 0, 0))
        output.seek(phoff)
        for kind, offset, addr, length in ((6, phoff, phdr_address, span),
                                            (1, load_offset, load_address, load_span)):
            row = ((kind, 4, offset, addr, addr, length, length, 1) if elf64
                   else (kind, offset, addr, addr, length, length, 4, 1))
            output.write(struct.pack(program_layout, *row))


class PHDRTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)

    def test_fixed_acceleration_layout(self):
        elf = self.path / 'fixed'
        write_phdr_fixture(elf)
        self.assertEqual(check_elf_phdr.check(elf), 0x7a00000)

    def test_old_patchelf_layout_rejected_with_both_addresses(self):
        elf = self.path / 'bad'
        write_phdr_fixture(elf, fixed=False)
        with self.assertRaisesRegex(ValueError, r'0x200040, expected 0x40'):
            check_elf_phdr.check(elf)

    def test_truncated_table_rejected(self):
        elf = self.path / 'truncated'
        write_phdr_fixture(elf, fixed=False)
        with elf.open('r+b') as output:
            output.truncate(80)
        with self.assertRaisesRegex(ValueError, 'invalid ELF program-header table range'):
            check_elf_phdr.check(elf)

    def test_elf32_big_endian(self):
        elf = self.path / 'big-endian'
        write_phdr_fixture(elf, elf64=False, endian='>')
        self.assertEqual(check_elf_phdr.check(elf), 0x7a00000)

    def test_host_reports_both_architectures_on_failure(self):
        aarch64, armv7l = self.path / 'accel-aarch64', self.path / 'accel-armv7l'
        write_phdr_fixture(aarch64, fixed=False)
        write_phdr_fixture(armv7l)
        helper_dir = self.path / 'evidence' / host_verify.SKILL / 'scripts'
        helper_dir.mkdir(parents=True)
        shutil.copyfile(SCRIPTS / 'check_elf_phdr.py', helper_dir / 'check_elf_phdr.py')
        command = [sys.executable, str(SCRIPTS / 'host_verify.py'), 'audit-accel',
                   '--workspace', str(self.path), '--aarch64-elf', str(aarch64),
                   '--armv7l-elf', str(armv7l)]
        result = subprocess.run(command, text=True, stdout=subprocess.PIPE, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn('0x200040, expected 0x40', result.stdout)
        self.assertIn('ARM ACCEL PHDR FAIL', result.stdout)
        report = (self.path / 'reports/refresh-verification.md').read_text()
        self.assertIn('aarch64 clang-accel PHDR: FAIL', report)
        self.assertIn('armv7l clang-accel PHDR: PASS', report)
        write_phdr_fixture(aarch64)
        result = subprocess.run(command, text=True, stdout=subprocess.PIPE, check=False)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('ARM ACCEL PHDR PASS', result.stdout)


if __name__ == '__main__':
    unittest.main()
