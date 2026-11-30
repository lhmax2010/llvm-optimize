"""ELF regression fixtures for the candidate's load-equivalence gate."""

import os
from pathlib import Path
import struct
import tempfile
import unittest
import sys

SKILL = Path(os.environ["BOLT_REPLAY_SCRIPTS"])
sys.path.insert(0, str(SKILL))
from replay_bolt_packaging import load_helper

helper = load_helper(Path(os.environ["BOLT_LAYOUT_HELPER"]))
PHDR = struct.Struct("<IIQQQQQQ")
PHOFF = 64
ENTRY = 0x402000

def image(offset=0x1000):
    names = b"\0.text\0.shstrtab\0"
    shoff = 0x3080
    elf = bytearray(shoff + 3*64)
    elf[0x3000:0x3000+len(names)] = names
    table_size = 4*PHDR.size
    struct.pack_into("<16sHHIQQQIHHHHHH", elf, 0, b"\x7fELF\x02\x01\x01".ljust(16,b"\0"),
                     3, 62, 1, ENTRY, PHOFF, shoff, 0, 64, 56, 4, 64, 3, 2)
    for i, fields in enumerate((
        (6, 4, PHOFF, 0x400040, 0x400040, table_size, table_size, 8),
        (1, 4, 0, 0x400000, 0x400000, 0x200, 0x200, 0x1000),
        (1, 5, offset, ENTRY, ENTRY, 0x100, 0x120, 0x1000),
        (0x6474e552, 4, offset+8, ENTRY+8, ENTRY+8, 8, 8, 1),
    )):
        PHDR.pack_into(elf, PHOFF+i*PHDR.size, *fields)
    elf[offset:offset+2] = b"\x90\xc3"
    struct.pack_into("<IIQQQQIIQQ", elf, shoff+64, 1, 1, 6, ENTRY, offset, 0x100, 0, 0, 16, 0)
    struct.pack_into("<IIQQQQIIQQ", elf, shoff+128, 7, 3, 0, 0, 0x3000, len(names), 0, 0, 1, 0)
    return elf

class StripLayout(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.original = Path(self.tmp.name) / "original"
        self.output = Path(self.tmp.name) / "stripped"
        self.original.write_bytes(image())

    def reject(self, data, expected):
        self.output.write_bytes(data)
        with self.assertRaisesRegex(helper.GateError, expected) as result:
            helper.verify_strip_layout(self.original, self.output)
        print("REJECTED: " + str(result.exception), flush=True)

    def test_move(self):
        self.output.write_bytes(image(0x2000))
        result = helper.verify_strip_layout(self.original, self.output)
        self.assertEqual([x["index"] for x in result["segments"] if x["status"] == "file-offset-moved"], [2, 3])

    def test_executable_byte(self):
        data = image()
        data[0x1000] ^= 1
        self.reject(data, "changed LOAD 2 content")

    def test_segment_permissions(self):
        data = image()
        struct.pack_into("<I", data, PHOFF+2*PHDR.size+4, 7)
        self.reject(data, "changed program header 2 attributes")

    def test_relro_range(self):
        data = image()
        struct.pack_into("<QQ", data, PHOFF+3*PHDR.size+32, 4, 4)
        self.reject(data, "changed program header 3 attributes")

    def test_misaligned_load(self):
        data = image(0x1001)
        self.reject(data, "LOAD segment 2 violates offset/address alignment")

    def test_overlapping_loads(self):
        data = image()
        struct.pack_into("<Q", data, PHOFF+2*PHDR.size+8, 0)
        self.reject(data, "LOAD file ranges overlap")

    def test_entry(self):
        data = image()
        struct.pack_into("<Q", data, 24, ENTRY+1)
        self.reject(data, "changed the ELF entry address")

    def test_phdr_offset(self):
        data = image()
        struct.pack_into("<Q", data, PHOFF+8, PHOFF+8)
        self.reject(data, "PT_PHDR disagrees with e_phoff")

    def test_bad_allocated_section_offset(self):
        data = image()
        struct.pack_into("<Q", data, 0x3080+64+24, 0x1008)
        self.reject(data, "allocated section is not mapped by a LOAD: .text")

if __name__ == "__main__":
    unittest.main()
