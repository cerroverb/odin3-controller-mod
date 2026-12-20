"""blob.py KEY NAME KEYADDR LEN"""
import sys
key, name, addr, length = open(sys.argv[1], 'rb').read(), sys.argv[2], int(sys.argv[3], 16), int(sys.argv[4])
data = key[addr - 0x08002800:addr - 0x08002800 + length]
print(f'  AREA |.text.{name}|, CODE, READONLY, ALIGN=2\n  THUMB\n  EXPORT {name}\n{name} PROC')
for i in range(0, len(data), 2):
    print(f'  DCW 0x{int.from_bytes(data[i:i + 2], "little"):04x}')
print('  ENDP\n  END')
