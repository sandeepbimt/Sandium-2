"""Omit only uBlock Annoyances from the fresh-install default list."""
from hashlib import sha256
from pathlib import Path
import sys

INSTALLER = Path("extensions/browser/crx_installer.cc")
BEFORE = "203d189620deb909d7cbdd85269d3517c26555943c5cd2002e4c3d1386b9024e"
AFTER = "64758335932f36e92cb5c44028e7d9122b8c6b29bf330273f82c2187804d5e26"
LINE = b'                             "ublock-annoyances",\n'


def transform(source: bytes) -> bytes:
    if sha256(source).hexdigest() != BEFORE or source.count(LINE) != 1:
        raise ValueError("Unexpected reviewed bundled installer before preset specialization")
    edited = source.replace(LINE, b"", 1)
    if sha256(edited).hexdigest() != AFTER:
        raise ValueError("Unexpected resulting uBlock default preset")
    return edited


def stage(root: Path) -> None:
    path = root / INSTALLER
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing reviewed bundled installer")
    path.write_bytes(transform(path.read_bytes()))
    print("SANDIUM_FRESH_INSTALL_UBLOCK_ANNOYANCES_DEFAULT_OFF", flush=True)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
