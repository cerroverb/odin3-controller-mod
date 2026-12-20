"""ranges.py BUILT KEY"""
import sys
BASE = 0x08002800
built, key = open(sys.argv[1], 'rb').read(), open(sys.argv[2], 'rb').read()
differing = [i for i in range(min(len(built), len(key))) if built[i] != key[i]]
ranges = []
for i in differing:
    if ranges and i - ranges[-1][1] <= 4:
        ranges[-1][1] = i
    else:
        ranges.append([i, i])
print(f'size built {len(built)} key {len(key)}, {len(key) - len(differing)} of {len(key)} bytes equal in place, '
      f'{len(differing)} differ in {len(ranges)} ranges')
for first, last in ranges:
    print(f'  0x{BASE + first:08x}-0x{BASE + last:08x} ({last - first + 1} bytes)')
