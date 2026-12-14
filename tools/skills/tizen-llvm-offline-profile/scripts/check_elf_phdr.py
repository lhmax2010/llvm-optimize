#!/usr/bin/env python3
"""Check the mapping of the ELF program-header table into memory."""

import argparse
import os
import struct
import sys


PT_LOAD = 1
PT_PHDR = 6
PN_XNUM = 0xffff


def read_fields(stream, offset, layout):
    stream.seek(offset)
    data = stream.read(layout.size)
    if len(data) != layout.size:
        raise ValueError('truncated ELF header or header table')
    return layout.unpack(data)


def check(path):
    with open(path, 'rb') as stream:
        size = os.fstat(stream.fileno()).st_size
        ident = stream.read(16)
        if len(ident) != 16 or ident[:4] != b'\x7fELF' or ident[4] not in (1, 2) or ident[5] not in (1, 2):
            raise ValueError('invalid ELF identification')
        endian = '<' if ident[5] == 1 else '>'
        elf64 = ident[4] == 2
        header = struct.Struct(endian + ('HHIQQQIHHHHHH' if elf64 else 'HHIIIIIHHHHHH'))
        program = struct.Struct(endian + ('IIQQQQQQ' if elf64 else 'IIIIIIII'))
        fields = read_fields(stream, 16, header)
        offset, section_offset = fields[4:6]
        entry_size, count, section_size = fields[8:11]
        if count == PN_XNUM:
            section = struct.Struct(endian + ('IIQQQQIIQQ' if elf64 else 'IIIIIIIIII'))
            if not section_offset or section_size != section.size:
                raise ValueError('invalid extended ELF program-header count')
            count = read_fields(stream, section_offset, section)[7]
        end = offset + entry_size * count
        if offset < 16 + header.size or entry_size != program.size or not count or end > size:
            raise ValueError('invalid ELF program-header table range')

        addresses = set()
        phdr = []
        for index in range(count):
            row = read_fields(stream, offset + index * entry_size, program)
            if elf64:
                kind, _, file_offset, vaddr, _, filesz, memsz, _ = row
            else:
                kind, file_offset, vaddr, _, filesz, memsz, _, _ = row
            if (kind == PT_LOAD and file_offset <= offset
                    and end <= file_offset + filesz <= size
                    and end <= file_offset + memsz):
                addresses.add(vaddr + offset - file_offset)
            elif kind == PT_PHDR:
                phdr.append((file_offset, vaddr))

    if len(phdr) != 1:
        raise ValueError('expected one PT_PHDR, found {}'.format(len(phdr)))
    table_offset, actual = phdr[0]
    if len(addresses) != 1:
        candidates = ', '.join(hex(address) for address in sorted(addresses)) or 'none'
        raise ValueError('PT_PHDR p_vaddr {:#x}, expected one LOAD mapping for e_phoff {:#x}; found {}'.format(
            actual, offset, candidates))
    expected = addresses.pop()
    if actual != expected:
        raise ValueError('PT_PHDR p_vaddr {:#x}, expected {:#x} from LOAD mapping'.format(
            actual, expected))
    if table_offset != offset:
        raise ValueError('PT_PHDR p_offset {:#x}, expected e_phoff {:#x}'.format(table_offset, offset))
    return actual


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', nargs='+', help='ELF files to check')
    return parser


def main():
    args = argument_parser().parse_args()
    status = 0
    for path in args.elf:
        try:
            address = check(path)
        except (OSError, ValueError) as error:
            print('ELF_PHDR_FAIL {}: {}'.format(path, error), file=sys.stderr)
            status = 1
        else:
            print('ELF_PHDR_PASS {}: PT_PHDR p_vaddr {:#x}'.format(path, address))
    return status


if __name__ == '__main__':
    sys.exit(main())
