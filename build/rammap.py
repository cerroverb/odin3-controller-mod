"""Usage: python3 -I rammap.py IMAGE ACCESSES UNDEFS DEFS"""
import sys
from collections import defaultdict

RW_FILE, RW_SIZE, ZI_END = 0x47a0, 0x68, 0x20000920
image = open(sys.argv[1], 'rb').read()
accesses = [l.rstrip('\n').split('\t') for l in open(sys.argv[2])]
named = {int(l.split('\t')[1].strip()[2:], 16) for f in sys.argv[3:5] for l in open(f) if '\tD_2' in l}
bases = sorted(named | {0x20000000})
stops = bases + [ZI_END]
by_object = defaultdict(list)
for addr, width, kind, func, at in accesses:
    a = int(addr, 16)
    base = max(b for b in bases if b <= a)
    by_object[base].append((a - base, width, kind, func))
for i, base in enumerate(bases):
    size = stops[i + 1] - base
    init = ''
    if base < 0x20000000 + RW_SIZE:
        off = RW_FILE + base - 0x20000000
        init = ' init ' + image[off:off + min(size, 0x68 - (base - 0x20000000))].hex()
    print(f'0x{base:08x} size {size}{init}')
    offsets = defaultdict(set)
    funcs = defaultdict(set)
    for off, width, kind, func in by_object[base]:
        offsets[off].add(f'{width}{kind[0] if kind[0] in "ls" else "a"}{"x" if "indexed" in kind else ""}')
        funcs[func].add(kind.split()[0])
    print('   offsets', ' '.join(f'+{o:x}:{"/".join(sorted(v))}' for o, v in sorted(offsets.items())))
    print('   funcs', ' '.join(sorted(funcs)))
