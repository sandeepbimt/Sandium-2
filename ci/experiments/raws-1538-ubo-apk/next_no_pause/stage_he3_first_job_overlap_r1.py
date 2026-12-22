#!/usr/bin/env python3
"""Reviewed isolated Android Happy Eyeballs v3 overlap experiment.
Use upstream first_job parameter semantics, retaining the normal QUIC grace
period, address and security policies, and runtime feature/parameter overrides.
"""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile

TARGETS = {'net/base/features.cc': ('34fa5fc46343c193b46b55c6ba4277624a7180560be299f119d6ca924bcd9163', '215f0c619f1d0f6a0ee7b05c8e20745adac465111052587b5b5a1ceca47e3dce', [(b'BASE_FEATURE(kHappyEyeballsV3, base::FEATURE_DISABLED_BY_DEFAULT);', b'BASE_FEATURE(kHappyEyeballsV3,\n#if BUILDFLAG(IS_ANDROID) && !BUILDFLAG(CRONET_BUILD)\n             base::FEATURE_ENABLED_BY_DEFAULT\n#else\n             base::FEATURE_DISABLED_BY_DEFAULT\n#endif\n);')]), 'net/http/http_stream_pool.cc': ('fb1ce182e33bd61468ba3abf768e8a51b8f2fa068ff251fe4a14e2cf9e5b9504', '4978ee3d93d4b305985123d63d66dfbed33c10329a1ae2512344f0e1b7eb5a9b', [(b'#include "base/trace_event/trace_event.h"\n', b'#include "base/trace_event/trace_event.h"\n#include "build/build_config.h"\n'), (b'        HttpStreamPool::TcpBasedAttemptDelayBehavior::\n            kStartTimerOnFirstQuicAttempt,\n        HttpStreamPool::kTcpBasedAttemptDelayBehaviorOptions};', b'#if BUILDFLAG(IS_ANDROID)\n        HttpStreamPool::TcpBasedAttemptDelayBehavior::kStartTimerOnFirstJob,\n#else\n        HttpStreamPool::TcpBasedAttemptDelayBehavior::\n            kStartTimerOnFirstQuicAttempt,\n#endif\n        HttpStreamPool::kTcpBasedAttemptDelayBehaviorOptions};')])}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def stage(root, check=False):
    prepared = []
    for target, (pre_sha, post_sha, edits) in TARGETS.items():
        p = root / target
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
            raise ValueError('Invalid reviewed HE3 target: ' + target)
        pre = p.read_bytes()
        if sha(pre) != pre_sha:
            raise ValueError('Unexpected reviewed HE3 preimage: ' + target)
        post = pre
        for old, new in edits:
            if post.count(old) != 1:
                raise ValueError('Unexpected reviewed HE3 edit anchor: ' + target)
            post = post.replace(old, new, 1)
        if sha(post) != post_sha:
            raise ValueError('Unexpected HE3 postimage: ' + target)
        prepared.append((p, pre, post))
    if not check:
        for p, pre, post in prepared:
            with tempfile.NamedTemporaryFile(dir=p.parent, prefix='.sandium-he3-', delete=False) as f:
                tmp = Path(f.name)
                f.write(post)
            try:
                os.chmod(tmp, p.stat().st_mode & 0o777)
                if p.read_bytes() != pre:
                    raise ValueError('HE3 target changed during stage')
                tmp.replace(p)
            finally:
                tmp.unlink(missing_ok=True)
    print('SANDIUM_HE3_FIRST_JOB_STAGED check=' + str(check))

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--check', action='store_true')
    opts = parser.parse_args()
    stage(opts.root, opts.check)
