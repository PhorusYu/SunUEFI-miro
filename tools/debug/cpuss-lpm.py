#!/usr/bin/env python3
"""Dump the CPUSS LPM counter block through /dev/mem, before and after a suspend.

The vendor device tree describes the block as cpuss-sleep-stats@17850000
(compatible "qcom,cpuss-sleep-stats-v4", 0x4000 bytes). The counters are 32-bit
and count up, so diffing two dumps shows which words actually move while the
system is suspended.

Usage:
    cpuss-lpm.py dump  OUT.bin
    cpuss-lpm.py diff  BEFORE.bin AFTER.bin
"""
import struct
import sys

BASE = 0x17850000
SIZE = 0x4000


def dump(path):
    with open('/dev/mem', 'rb', buffering=0) as mem:
        mem.seek(BASE)
        data = mem.read(SIZE)
    with open(path, 'wb') as out:
        out.write(data)
    print(f'wrote {len(data)} bytes from {BASE:#x} to {path}')


def diff(before, after):
    a = open(before, 'rb').read()
    b = open(after, 'rb').read()
    if len(a) != len(b):
        sys.exit('dumps differ in size')
    moved = 0
    for off in range(0, len(a), 4):
        wa = struct.unpack_from('<I', a, off)[0]
        wb = struct.unpack_from('<I', b, off)[0]
        if wa != wb:
            moved += 1
            print(f'  {BASE + off:#010x}  {wa:#010x} -> {wb:#010x}  (+{wb - wa})')
    if not moved:
        print('  no counter moved')
    else:
        print(f'  {moved} words changed')


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'dump':
        dump(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == 'diff':
        diff(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
