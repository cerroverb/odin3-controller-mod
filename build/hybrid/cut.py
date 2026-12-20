"""Renames function NAME in the scratch copy SRC so armlink drops its code but keeps its strings and data."""
import pathlib, re, sys
src, name = pathlib.Path(sys.argv[1]), sys.argv[2]
pat = re.compile(r'^([A-Za-z][^;\n]*\b)' + re.escape(name) + r'(\s*\([^;]*\)\s*\n?\{)', re.M)
for f in src.rglob('*.c'):
    text = f.read_text()
    new, n = pat.subn(r'\1hybrid_cut_' + name + r'\2', text, count=1)
    if n:
        f.write_text(new)
        sys.exit(0)
sys.exit('definition of ' + name + ' not found')
