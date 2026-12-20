"""Usage: python3 -I probe_sizes.py ARMCLANG SRC_ROOT OUT_DIR"""
import os
import re
import struct
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elfsyms import read_object  # noqa: E402

armclang, root, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
for folder, _, files in sorted(os.walk(root)):
    for f in sorted(files):
        if not f.endswith('.c'):
            continue
        path = os.path.join(folder, f)
        text = open(path, encoding='latin-1').read()
        ram = sorted(set(re.findall(r'\bD_2000[0-9a-f]{4}\b', text)))
        if not ram:
            continue
        probe = os.path.join(out, os.path.relpath(path, root).replace('/', '_'))
        obj = probe[:-2] + '.o'
        incomplete = set()
        while True:
            with open(probe, 'w') as p:
                p.write(f'#include "{os.path.abspath(path)}"\n')
                for name in ram:
                    size = '0' if name in incomplete else f'sizeof({name})'
                    p.write(f'const unsigned probe_size_{name} = {size};\n')
                    p.write(f'const unsigned probe_align_{name} = _Alignof(__typeof__({name}[0]));\n'
                            if name in incomplete else f'const unsigned probe_align_{name} = _Alignof(__typeof__({name}));\n')
            r = subprocess.run([armclang, '--target=arm-arm-none-eabi', '-mcpu=cortex-m0', '-Os', '-fshort-enums',
                                '-fshort-wchar', '-I' + folder, '-c', probe, '-o', obj], capture_output=True, text=True)
            failing = {n for n in re.findall(r'probe_size_(D_2000[0-9a-f]{4}) = sizeof', open(probe).read())
                       if re.search(rf':{list(ram).index(n) * 2 + 2}:', r.stderr)}
            if not r.returncode or not failing:
                break
            incomplete |= failing
        if r.returncode:
            print(f'{path}\tPROBE FAILED\t{r.stderr.splitlines()[0] if r.stderr else ""}')
            continue
        blob, sections, symbols = read_object(obj)
        values = {}
        for s in symbols:
            if s['name'].startswith('probe_') and s['shndx'] < len(sections):
                sec = sections[s['shndx']]
                values[s['name']] = struct.unpack_from('<I', blob, sec['offset'] + s['value'])[0]
        for name in ram:
            print(f'{name}\t{values.get("probe_size_" + name) or "[]"}\t{values.get("probe_align_" + name)}\t{os.path.relpath(path, root)}')
