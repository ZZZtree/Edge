from pathlib import Path
import hashlib,sys
root=Path(__file__).resolve().parent.parent
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as src:
        for block in iter(lambda:src.read(2**20),b''):h.update(block)
    return h.hexdigest()
def verify():
    failed=[]
    rows=(root/'Docs/Files.sha256').read_text(encoding='utf8').splitlines()
    for row in rows:
        sig,key=row.split('  ',1)
        if not (root/key).is_file() or sha(root/key)!=sig:failed.append(key)
    print(len(rows),'checked;',len(failed),'failed',failed[:20])
    return bool(failed)
if __name__=='__main__':sys.exit(verify())
