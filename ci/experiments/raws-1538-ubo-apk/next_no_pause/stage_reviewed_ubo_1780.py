"""Move only the exact reviewed bundled uBO input to publisher release 1.78.0."""
from pathlib import Path
import hashlib
import sys

def update(text, before, after):
    if text.count(before) != 1:
        raise ValueError('Wrong reviewed uBO runtime anchor: ' + before)
    return text.replace(before, after, 1)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def stage(root):
    header = root / 'extensions/browser/raws_pinned_ubo.h'
    manager = root / 'chrome/browser/resources/extensions/manager.ts'
    if any(p.is_symlink() or not p.is_file() for p in (header, manager)):
        raise ValueError('Wrong uBO runtime source kind')
    raw = header.read_bytes()
    if digest(raw) != '7ace0aaf2eee7c2640a8b316bb4ab9903b1d7f22a71d74db8e4618ecd44eed7f':
        raise ValueError('Unexpected uBO 1.77.4 active header')
    h = raw.decode('utf-8')
    for before, after in (('kVersion[] = "1.77.4";', 'kVersion[] = "1.78.0";'), ('kCrxSize = 6133658;', 'kCrxSize = 4437751;'), ('a61935b3d43bb6cae673aadb1f3ed25a26b6dcfa2b875d7b2fc97d8dafe2c807', '5f2c1669a1307f2f9dbac6ff1473dab1f014ddf44cb0a460084a3dd006878d14'), ('releases/download/1.77.4/', 'releases/download/1.78.0/'), ('uBlock0_1.77.4.chromium.crx', 'uBlock0_1.78.0.chromium.crx'), ('(version == "1.77.2" &&', '((version == "1.77.2" || version == "1.77.4") &&')):
        h = update(h, before, after)
    if digest(h.encode()) != '504738ffc9c04a764d4224dc09d0232018c6ac72f07739656a819ed063782b7e':
        raise ValueError('Unexpected uBO 1.78.0 active header')
    m = manager.read_text()
    m = update(m, "item => item.id === id && item.version === '1.77.4');",
                  "item => item.id === id && item.version === '1.78.0');")
    m = update(m, "['1.75.0', '1.77.2'].includes(",
                  "['1.75.0', '1.77.2', '1.77.4'].includes(")
    header.write_text(h)
    manager.write_text(m)
    print('SANDIUM_REVIEWED_UBLOCK_RUNTIME_PIN=1.78.0', flush=True)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
