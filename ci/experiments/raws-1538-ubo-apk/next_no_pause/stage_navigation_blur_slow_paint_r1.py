#!/usr/bin/env python3
"""Bounded slow-first-paint blur hold; zero extra delay after first paint."""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import tempfile

TARGET = 'content/browser/navigation_transitions/blur_transition_animation_manager.cc'
PRE = 'e2d29e590f30f9d53bd45073bb2e78a5911124d41357d469042628e4f3431252'
POST = 'd79ab1d50c61cca82560862edc421fa93d916b015f02143430d7aa4692692f07'
EDITS = [(b'  return duration;\n}\n\nstatic base::TimeDelta GetBlurFadeOutDuration()',b'  // This is the fallback deadline, not a minimum visible animation time.\n  // Keep the outgoing blur through a slow first paint, up to a bounded\n  // extra two seconds. A ready destination still fades out immediately.\n  // Preserve the configured preset and never shorten an explicit override.\n  return std::max(duration, std::min(duration + base::Seconds(2),\n                                     base::Seconds(3)));\n}\n\nstatic base::TimeDelta GetBlurFadeOutDuration()')]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def stage(root, check=False):
    p = root / TARGET
    if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
        raise ValueError('Invalid reviewed target')
    raw = p.read_bytes()
    if sha(raw) != PRE:
        raise ValueError('Unexpected reviewed blur preimage')
    post = raw
    for old,new in EDITS:
        if post.count(old) != 1:
            raise ValueError('Unexpected reviewed blur anchor')
        post = post.replace(old,new,1)
    if sha(post) != POST:
        raise ValueError('Unexpected reviewed blur postimage')
    if not check:
        with tempfile.NamedTemporaryFile(dir=p.parent, prefix='.sandium-blur-', delete=False) as f:
            tmp = Path(f.name)
            f.write(post)
        try:
            os.chmod(tmp,p.stat().st_mode & 0o777)
            if p.read_bytes() != raw:
                raise ValueError('Source changed during stage')
            tmp.replace(p)
        finally:
            tmp.unlink(missing_ok=True)
    print('SANDIUM_NAVIGATION_BLUR_SLOW_PAINT_STAGED check=' + str(check))

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    stage(args.root,args.check)
