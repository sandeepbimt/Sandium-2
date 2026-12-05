"""Fetch the already reviewed official package for the reproducible CI input."""
import argparse, tempfile, urllib.request
from pathlib import Path
from check_bundle import PIN, UBO_REPO, latest, require, require_latest, verify

def fetch(directory):
    require_latest(latest)
    require(directory.exists() and directory.is_dir() and not directory.is_symlink(),
            'Missing private staging directory')
    target=directory/PIN['filename']
    if target.exists():
        require(not target.is_symlink(), 'Invalid existing CRX path')
        verify(target)
        return target
    url=f'{UBO_REPO}/releases/download/{PIN["version"]}/{PIN["filename"]}'
    request=urllib.request.Request(url,headers={'User-Agent':'Sandium-reviewed-build-input'})
    name=None
    try:
        with urllib.request.urlopen(request,timeout=60) as response:
            with tempfile.NamedTemporaryFile(dir=directory,delete=False) as tmp:
                name=Path(tmp.name)
                remaining=PIN['size']
                while remaining:
                    data=response.read(min(remaining,65536))
                    require(bool(data),'Incomplete official CRX transfer')
                    tmp.write(data)
                    remaining-=len(data)
                require(not response.read(1),'Official CRX exceeds verified length')
        verify(name)
        name.rename(target)
    finally:
        if name is not None:
            name.unlink(missing_ok=True)
    return target

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    a=p.parse_args()
    print(fetch(a.directory.resolve()))
