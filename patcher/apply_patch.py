"""Usage: python3 -I apply_patch.py STOCK.bin [OUT_DIR]"""
import hashlib
import os
import struct
import sys

STOCK_SHA256 = 'fbc935ba775f642a2fde16d452793a0c5bc0fdc8b696127735df2ee3824bfc5f'
MAGIC = b'O3D1'
OP_COPY, OP_LITERAL = 0, 1
HERE = os.path.dirname(os.path.abspath(__file__))


def read_delta(blob):
    if blob[:4] != MAGIC:
        raise ValueError('not an O3D1 delta')
    stock_size, = struct.unpack_from('<I', blob, 4)
    stock_sha = blob[8:40].hex()
    out_size, = struct.unpack_from('<I', blob, 40)
    out_sha = blob[44:76].hex()
    count, = struct.unpack_from('<I', blob, 76)
    at, ops = 80, []
    for _ in range(count):
        kind = blob[at]
        if kind == OP_COPY:
            ops.append(('copy',) + struct.unpack_from('<II', blob, at + 1))
            at += 9
        elif kind == OP_LITERAL:
            length, = struct.unpack_from('<I', blob, at + 1)
            ops.append(('literal', blob[at + 5:at + 5 + length]))
            at += 5 + length
        else:
            raise ValueError(f'unknown operation {kind} at byte {at}')
    if at != len(blob):
        raise ValueError('trailing bytes after the last operation')
    return {'stock_size': stock_size, 'stock_sha256': stock_sha, 'out_size': out_size, 'out_sha256': out_sha,
            'ops': ops}


def apply_delta(stock, delta):
    out = bytearray()
    for op in delta['ops']:
        if op[0] == 'copy':
            _, offset, length = op
            if offset + length > len(stock):
                raise ValueError('copy past the end of the stock image')
            out += stock[offset:offset + length]
        else:
            out += op[1]
    if len(out) != delta['out_size'] or hashlib.sha256(out).hexdigest() != delta['out_sha256']:
        raise ValueError('result does not match the expected sha256')
    return bytes(out)


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    stock = open(sys.argv[1], 'rb').read()
    out_dir = sys.argv[2] if len(sys.argv) == 3 else os.path.join(HERE, 'out')
    sha = hashlib.sha256(stock).hexdigest()
    if sha != STOCK_SHA256:
        sys.exit(f'{sys.argv[1]}: sha256 {sha}, expected {STOCK_SHA256} (stock 10.001.01 of 2025-12-12)')
    delta_dir = os.path.join(HERE, 'deltas')
    images = {}
    for name in sorted(os.listdir(delta_dir)):
        if name.endswith('.o3d'):
            delta = read_delta(open(os.path.join(delta_dir, name), 'rb').read())
            images[name[:-4] + '.bin'] = (apply_delta(stock, delta), delta['out_sha256'])
    os.makedirs(out_dir, exist_ok=True)
    for name, (image, out_sha) in images.items():
        with open(os.path.join(out_dir, name), 'wb') as f:
            f.write(image)
        print(f'{out_sha}  {os.path.join(out_dir, name)}')


if __name__ == '__main__':
    main()
