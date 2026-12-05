"""Apply the reviewed Home-only status-inset artwork change to exact #1680 source."""

import hashlib
import json
from pathlib import Path
import subprocess

KIT = Path(__file__).resolve().parent
MANIFEST_SHA = 'd9ba3c9481b59ab90c22c3bb4b0c1a4eb4fcff6afb92138db282788589412b09'
PATCH_SHA = '9fe5316da68bf8ffcd73e93a57589f2fe0d58bb70c0c0f9f60e3fb0afb7d7f7d'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(root):
    root = Path(root).resolve()
    manifest = KIT / 'home-status-wallpaper-pins.json'
    patch = KIT / 'home-status-wallpaper.patch'
    if any(p.is_symlink() or not p.is_file() or digest(p) != d for p, d in (
            (manifest, MANIFEST_SHA), (patch, PATCH_SHA))):
        raise ValueError('Wrong reviewed Home status-wallpaper kit')
    paths = json.loads(manifest.read_text())
    for name, pin in paths.items():
        p = root / name
        if p.resolve(strict=True) != p or not p.is_file() or digest(p) != pin['before']:
            raise ValueError('Wrong Home status-wallpaper preimage: ' + name)
    cmd = ['git', '-C', str(root), 'apply', '--whitespace=error']
    subprocess.run([*cmd, '--check', str(patch)], check=True)
    subprocess.run([*cmd, str(patch)], check=True)
    for name, pin in paths.items():
        if digest(root / name) != pin['after']:
            raise ValueError('Wrong Home status-wallpaper postimage: ' + name)
