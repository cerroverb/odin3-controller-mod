"""Usage: python3 -I ram_table.py IMAGE ACCESSES DECLARED NAMES LEDGER..."""
import sys
from collections import defaultdict

image_path, accesses_path, declared_path, names_path, ledgers = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]
image = open(image_path, 'rb').read()
declared = defaultdict(set)
for line in open(declared_path):
    name, size, align, src = line.rstrip('\n').split('\t')
    declared[int(name[2:], 16)].add(f'{size}/{align}')
home = {}
for ledger in ledgers:
    folder = ledger.rsplit('/', 1)[0].split('src/')[-1]
    for line in open(ledger):
        cols = line.rstrip('\n').split('\t')
        if len(cols) > 3:
            home[cols[2]] = f'{folder}/{cols[3]}'.lstrip('./')
bases = sorted(set(declared) | {0x20000000})
stops = bases + [0x20000920]
reads, writes, kinds = defaultdict(set), defaultdict(set), defaultdict(set)
for line in open(accesses_path):
    addr, width, kind, func, at = line.rstrip('\n').split('\t')
    a = int(addr, 16)
    base = max(b for b in bases if b <= a)
    if kind.startswith('arg'):
        continue
    (writes if kind.startswith('st') else reads)[base].add(func)
    kinds[base].add(f'+{a - base:x}:{width}')
print('| addr | room | init | accesses (offset:width) | declared size/align | writers | readers | home of definition |')
print('|---|---|---|---|---|---|---|---|')
for i, base in enumerate(bases):
    room = stops[i + 1] - base
    init = image[0x47a0 + base - 0x20000000:0x47a0 + min(base + room, 0x20000068) - 0x20000000].hex() if base < 0x20000068 else 'zero'
    first_writer = sorted(writes[base])[0] if writes[base] else None
    where = home.get(first_writer, 'microlib' if base == 0x20000000 else '?')
    print(f'| {base:08x} | {room} | {init} | {" ".join(sorted(kinds[base]))} | {" ".join(sorted(declared[base]))} '
          f'| {" ".join(sorted(writes[base]))} | {" ".join(sorted(reads[base] - writes[base]))} | {where} |')
