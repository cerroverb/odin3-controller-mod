"""Usage: python3 -I ramscan.py IMAGE FUNCTIONS NAMES (accesses through untracked registers are missed)."""
import re
import sys
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

BASE = 0x08002800
image = open(sys.argv[1], 'rb').read()
starts = sorted(int(l.split()[0], 16) for l in open(sys.argv[2]) if l[:1].isdigit())
names = {}
for line in open(sys.argv[3]):
    addr, name = line.split()
    names.setdefault(int(addr, 16) & ~1, name)
# SystemInit is reached through a register, so work/functions.txt has no entry for it
starts = sorted(set(starts) | {a for a in names if 0x08002b9c <= a < 0x08006840})
WIDTH = {'ldr': 4, 'str': 4, 'ldrh': 2, 'strh': 2, 'ldrsh': 2, 'ldrb': 1, 'strb': 1, 'ldrsb': 1}
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
md.detail = True


def is_ram(v):
    return v is not None and 0x20000000 <= v < 0x20002000


for n, start in enumerate(starts):
    end = starts[n + 1] if n + 1 < len(starts) else 0x08006840
    fname = names.get(start, f'func_{start | 1:x}')
    regs = {}
    for ins in md.disasm(image[start - BASE:end - BASE], start):
        m, ops = ins.mnemonic, ins.op_str
        regs_written = [md.reg_name(r) for r in ins.regs_access()[1]]
        lit = re.fullmatch(r'(r\d+), \[pc, #(0x[0-9a-f]+|\d+)\]', ops)
        mem = re.fullmatch(r'(r\d+), \[(r\d+|sp)(?:, #(0x[0-9a-f]+|\d+))?\]', ops)
        memr = re.fullmatch(r'(r\d+), \[(r\d+), (r\d+)\]', ops)
        new = {}
        if m == 'ldr' and lit:
            at = ((ins.address + 4) & ~3) + int(lit[2], 0)
            if BASE <= at < BASE + len(image) - 3:
                new[lit[1]] = int.from_bytes(image[at - BASE:at - BASE + 4], 'little')
        elif m in WIDTH and mem and mem[2] in regs:
            addr = regs[mem[2]] + int(mem[3] or '0', 0)
            if is_ram(addr):
                print(f'{addr:08x}\t{WIDTH[m]}\t{"load" if m.startswith("ldr") else "store"}\t{fname}\t{ins.address:08x}')
        elif m in WIDTH and memr and (memr[2] in regs or memr[3] in regs):
            base = regs.get(memr[2], regs.get(memr[3]))
            if is_ram(base):
                print(f'{base:08x}\t{WIDTH[m]}\t{"load" if m.startswith("ldr") else "store"}-indexed\t{fname}\t{ins.address:08x}')
        elif m in ('ldm', 'stm', 'ldm.w') and ops.split(',')[0].rstrip('!') in regs:
            base = regs[ops.split(',')[0].rstrip('!')]
            if is_ram(base):
                print(f'{base:08x}\t4\t{m}\t{fname}\t{ins.address:08x}')
        elif m in ('adds', 'add', 'subs'):
            parts = [p.strip() for p in ops.split(',')]
            src = parts[1] if len(parts) == 3 else parts[0]
            if src in regs and parts[-1].startswith('#'):
                k = int(parts[-1][1:], 0)
                new[parts[0]] = regs[src] + (k if m != 'subs' else -k)
        elif m in ('mov', 'movs') and ops.split(', ')[1] in regs:
            new[ops.split(', ')[0]] = regs[ops.split(', ')[1]]
        if m in ('bl', 'blx'):
            for r, v in regs.items():
                if r in ('r0', 'r1', 'r2', 'r3') and is_ram(v):
                    print(f'{v:08x}\t-\targ {r} to {ins.op_str}\t{fname}\t{ins.address:08x}')
            for r in ('r0', 'r1', 'r2', 'r3', 'r12'):
                regs.pop(r, None)
        for r in regs_written:
            regs.pop(r, None)
        regs.update(new)
