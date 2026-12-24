"""Verify all files of a clean extracted kit. Requires a separately trusted digest."""
from pathlib import Path
import hashlib
import sys

root=Path(__file__).resolve().parent
expected={}
for line in (root/'SHA256SUMS.txt').read_text(encoding='ascii').splitlines():
    digest,name=line.split('  ',1)
    if name in expected:
        sys.exit('duplicate inventory path '+name)
    expected[name]=digest
for p in root.rglob('*'):
    if p.is_symlink() or getattr(p.lstat(),'st_file_attributes',0) & 1024:
        sys.exit('linked path '+str(p))
    if p.is_file() and p!=root/'SHA256SUMS.txt':
        k=p.relative_to(root).as_posix()
        if expected.pop(k,None)!=hashlib.sha256(p.read_bytes()).hexdigest():
            sys.exit('unexpected or damaged file '+k)
if expected:
    sys.exit('restore '+', '.join(expected))
print('All inventoried bytes match. Check publisher identity separately.')
