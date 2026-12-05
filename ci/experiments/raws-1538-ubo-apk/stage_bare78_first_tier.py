"""Verify the reviewed Bare 2.0.10 first-tier patch inputs and output."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess

KIT = Path(__file__).resolve().parent / "bare78-first-tier"
MANIFEST_SHA256 = '936aef25a011154611744b89197f241b77e95c3380b33bba65ba67bbc4a39188'
LICENSE_SHA256 = '4d22d43ea18ae7e03200c913060b6a9da2a47d7bf721b12ec452706f0b94bc0f'


def digest(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("Expected regular Bare78 source: " + str(path))
    return sha256(path.read_bytes()).hexdigest()


def stage(src):
    src = Path(src)
    manifest = KIT / "manifest.json"
    if digest(manifest) != MANIFEST_SHA256 or digest(KIT / "LICENSE-Bare") != LICENSE_SHA256:
        raise ValueError("Unexpected Bare78 metadata")
    reviewed = json.loads(manifest.read_text())["patches"]
    for record in reviewed:
        patch = KIT / record["patch"]
        if digest(patch) != record["sha256"]:
            raise ValueError("Bare78 patch changed: " + patch.name)
        for rel, pins in record["paths"].items():
            if digest(src / rel) != pins["before"]:
                raise ValueError("Bare78 source changed: " + rel)
        subprocess.run(
            ["git", "apply", "--check", "--whitespace=error", str(patch)],
            cwd=src, check=True)
    for record in reviewed:
        patch = KIT / record["patch"]
        subprocess.run(["git", "apply", "--whitespace=error", str(patch)], cwd=src, check=True)
        for rel, pins in record["paths"].items():
            if digest(src / rel) != pins["after"]:
                raise ValueError("Wrong reviewed Bare78 result: " + rel)
