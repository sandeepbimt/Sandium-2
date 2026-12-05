"""Replay the checked Bare78 adaptations and approved Sandium-only Lens UI."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess

KIT = Path(__file__).resolve().parent / "bare78-adapted"
MANIFEST = 'b7e35b57995a5977b7f108ff5ccc005aaf7165f29ab2e84145d4a03f5cb1a14e'
LICENSE = '4d22d43ea18ae7e03200c913060b6a9da2a47d7bf721b12ec452706f0b94bc0f'


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected regular file: " + path.name)
    return sha256(path.read_bytes()).hexdigest()


def stage(src):
    src = Path(src).resolve()
    manifest = KIT / "manifest.json"
    if digest(manifest) != MANIFEST or digest(KIT / "LICENSE-Bare") != LICENSE:
        raise ValueError("Wrong approved Bare78 adaptation metadata")
    patches = json.loads(manifest.read_text())["reviewed_patches"]
    for item in patches:
        patch = KIT / item["patch"]
        if digest(patch) != item["sha256"]:
            raise ValueError("Bare78 reviewed patch mismatch: " + patch.name)
        for name, pins in item["paths"].items():
            path = src / name
            if path.resolve() != path or digest(path) != pins["before"]:
                raise ValueError("Wrong reviewed adaptation preimage: " + name)
        subprocess.run(["git", "apply", "--check", "--whitespace=error", str(patch)],
                       cwd=src, check=True)
    for item in patches:
        patch = KIT / item["patch"]
        subprocess.run(["git", "apply", "--whitespace=error", str(patch)], cwd=src, check=True)
        for name, pins in item["paths"].items():
            if digest(src / name) != pins["after"]:
                raise ValueError("Wrong reviewed adaptation postimage: " + name)
