#!/usr/bin/env python3
"""Android HEv3: release TCP grace only when DNS crypto metadata is ready,
the current endpoints have an eligible TCP route, and no QUIC route is known
or advertised. No protocol disabled; later DNS updates can still start QUIC.
"""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import tempfile

TARGET = 'net/http/http_stream_pool_attempt_manager.cc'
PRE = 'b66916d84ad184d31ef387dc16e92794c5d384c9c172bbde32bb603f34cb86ee'
POST = 'fcb2dd2c0b2d8cce350af969129fc7c3aac4f20b5d4ffe103a20c3b4a8d0333b'
EDITS = [(base64.b64decode(a), base64.b64decode(b)) for a,b in [["I2luY2x1ZGUgImJhc2UvdHJhY2VfZXZlbnQvdHJhY2VfZXZlbnQuaCIK","I2luY2x1ZGUgImJhc2UvdHJhY2VfZXZlbnQvdHJhY2VfZXZlbnQuaCIKI2luY2x1ZGUgImJ1aWxkL2J1aWxkX2NvbmZpZy5oIgo="],["ICBpZiAoc2VydmljZV9lbmRwb2ludF9yZXF1ZXN0X2ZpbmlzaGVkXykgewogICAgLy8gVGhlcmUgaXMgbm8gUVVJQyBlbmRwb2ludCB0byBhdHRlbXB0LgogICAgT25RdWljQXR0ZW1wdENvbXBsZXRlKAogICAgICAgIFF1aWNBdHRlbXB0T3V0Y29tZShFUlJfRE5TX05PX01BVENISU5HX1NVUFBPUlRFRF9BTFBOKSk7CiAgfQp9Cg==","I2lmIEJVSUxERkxBRyhJU19BTkRST0lEKQogIC8vIE9uY2UgSFRUUFMgbWV0YWRhdGEgaXMgcmVhZHksIGRvIG5vdCByZXNlcnZlIFRDUCBncmFjZSBmb3IgYQogIC8vIHByb3RvY29sIHRoYXQgbm8gY3VycmVudGx5IHJlc29sdmVkIHJvdXRlIGFkdmVydGlzZXMuIEtlZXAgdGhlCiAgLy8gUVVJQyBhdHRlbXB0IGVsaWdpYmxlIGZvciBhbnkgbGF0ZXIgZW5kcG9pbnQgdXBkYXRlLgogIGlmICghc2VydmljZV9lbmRwb2ludF9yZXF1ZXN0X2ZpbmlzaGVkXyAmJiBzaG91bGRfYmxvY2tfdGNwX2Jhc2VkX2F0dGVtcHRfICYmCiAgICAgICFxdWljX3ZlcnNpb25fLklzS25vd24oKSAmJiBDYW5Vc2VUY3BCYXNlZFByb3RvY29scygpKSB7CiAgICBjb25zdCBhdXRvIGVuZHBvaW50cyA9IHNlcnZpY2VfZW5kcG9pbnRfcmVxdWVzdF8tPkdldEVuZHBvaW50UmVzdWx0cygpOwogICAgY29uc3QgYm9vbCBzdmNiX29wdGlvbmFsID0gSXNTdmNiT3B0aW9uYWwoKTsKICAgIGNvbnN0IGJvb2wgaGFzX3F1aWNfcm91dGUgPSBzdGQ6OnJhbmdlczo6YW55X29mKAogICAgICAgIGVuZHBvaW50cywgWyZdKGNvbnN0IFNlcnZpY2VFbmRwb2ludCYgZW5kcG9pbnQpIHsKICAgICAgICAgIHJldHVybiBxdWljX3Nlc3Npb25fcG9vbCgpCiAgICAgICAgICAgICAgLT5TZWxlY3RRdWljVmVyc2lvbihxdWljX3ZlcnNpb25fLCBlbmRwb2ludC5tZXRhZGF0YSwKICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgIHN2Y2Jfb3B0aW9uYWwpCiAgICAgICAgICAgICAgLklzS25vd24oKTsKICAgICAgICB9KTsKICAgIGNvbnN0IGJvb2wgaGFzX3RjcF9yb3V0ZSA9IHN0ZDo6cmFuZ2VzOjphbnlfb2YoCiAgICAgICAgZW5kcG9pbnRzLCBbJl0oY29uc3QgU2VydmljZUVuZHBvaW50JiBlbmRwb2ludCkgewogICAgICAgICAgcmV0dXJuICghZW5kcG9pbnQuaXB2NF9lbmRwb2ludHMuZW1wdHkoKSB8fAogICAgICAgICAgICAgICAgICAhZW5kcG9pbnQuaXB2Nl9lbmRwb2ludHMuZW1wdHkoKSkgJiYKICAgICAgICAgICAgICAgICBJc0VuZHBvaW50VXNhYmxlRm9yVGNwQmFzZWRBdHRlbXB0KGVuZHBvaW50LCBzdmNiX29wdGlvbmFsKTsKICAgICAgICB9KTsKICAgIGlmICghaGFzX3F1aWNfcm91dGUgJiYgaGFzX3RjcF9yb3V0ZSkgewogICAgICBUUkFDRV9FVkVOVF9JTlNUQU5UKCJuZXQuc3RyZWFtIiwKICAgICAgICAgICAgICAgICAgICAgICAgICAiQXR0ZW1wdE1hbmFnZXI6OlRjcFVuYmxvY2tlZE5vUXVpY1JvdXRlIiwgdHJhY2tfKTsKICAgICAgQ2FuY2VsVGNwQmFzZWRBdHRlbXB0RGVsYXlUaW1lcigpOwogICAgfQogIH0KI2VuZGlmCiAgaWYgKHNlcnZpY2VfZW5kcG9pbnRfcmVxdWVzdF9maW5pc2hlZF8pIHsKICAgIC8vIFRoZXJlIGlzIG5vIFFVSUMgZW5kcG9pbnQgdG8gYXR0ZW1wdC4KICAgIE9uUXVpY0F0dGVtcHRDb21wbGV0ZSgKICAgICAgICBRdWljQXR0ZW1wdE91dGNvbWUoRVJSX0ROU19OT19NQVRDSElOR19TVVBQT1JURURfQUxQTikpOwogIH0KfQo="]]]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def stage(root, check=False):
    p = root / TARGET
    if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
        raise ValueError('Invalid reviewed target')
    raw = p.read_bytes()
    if sha(raw) != PRE:
        raise ValueError('Unexpected reviewed HE3 preimage')
    post = raw
    for old,new in EDITS:
        if post.count(old) != 1:
            raise ValueError('Unexpected reviewed HE3 anchor')
        post = post.replace(old,new,1)
    if sha(post) != POST:
        raise ValueError('Unexpected reviewed HE3 postimage')
    if not check:
        with tempfile.NamedTemporaryFile(dir=p.parent, prefix='.sandium-he3-', delete=False) as f:
            tmp = Path(f.name)
            f.write(post)
        try:
            os.chmod(tmp,p.stat().st_mode & 0o777)
            if p.read_bytes() != raw:
                raise ValueError('Source changed during stage')
            tmp.replace(p)
        finally:
            tmp.unlink(missing_ok=True)
    print('SANDIUM_HE3_TCP_NO_QUIC_ROUTE_STAGED check=' + str(check))

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    stage(args.root,args.check)
