"""Apply an exact reviewed multi-source patch, with pre/postimage checks."""
import argparse, hashlib,json,re,subprocess
from pathlib import Path

def digest(path):
    if not path.exists(): return None
    if not path.is_file() or path.is_symlink(): raise ValueError('Unexpected file kind: '+str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()
def apply(root,patch,manifest):
    root=root.resolve()
    patch=patch.resolve()
    manifest=manifest.resolve()
    m=json.loads(manifest.read_text())
    if digest(patch)!=m['sha256']:raise ValueError('Reviewed patch digest mismatch')
    listed=set(m['files'])
    touched={line.split(' b/',1)[1] for line in patch.read_text().splitlines() if line.startswith('diff --git a/')}
    if touched!=listed:raise ValueError('Patch and preimage path inventories differ')
    targets={}
    for rel,pins in m['files'].items():
        path=root/rel
        if (path.parts[:len(root.parts)]!=root.parts or not path.resolve().is_relative_to(root)
                or not re.fullmatch(r'[-._/a-zA-Z0-9]+', rel) or '..' in Path(rel).parts):
            raise ValueError('Unsafe stage path')
        targets[path]=pins
    for path,pins in targets.items():
        if digest(path)!=pins['before_sha256']:
            raise ValueError(f'Reviewed input mismatch: {path.relative_to(root)}')
    for opts in (['--check'],[]):
        subprocess.run(['git','apply','--whitespace=error',*opts,str(patch)],cwd=root,check=True)
    for path,pins in targets.items():
        if digest(path)!=pins['after_sha256']:
            raise ValueError(f'Reviewed output mismatch: {path.relative_to(root)}')
    print(f'{patch.name}: exact preimages and postimages passed ({len(targets)} paths)',flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    for name in ('source','patch','manifest'):
        a.add_argument(name,type=Path)
    r=a.parse_args()
    apply(r.source,r.patch,r.manifest)
