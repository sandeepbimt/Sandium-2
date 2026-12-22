#!/usr/bin/env python3
"""Exact #1901 compile correction: move the two virtual defaults out of line.
No new runtime policy, no semantic change, no compiler-warning suppression.
Apply after stage_deamp_ordinary_html_original_pipe_r1.py.
"""
import argparse, hashlib, os, tempfile
from pathlib import Path
EDITS = {'chrome/browser/sandium_deamp/body_sniffer_url_loader.h': (b'  virtual bool CanSkipWithAvailableBodyPrefix(PeekBo'
                                                            b'dyPrefix peek) const {\n    return false;\n  }\n',
                                                            b'  virtual bool CanSkipWithAvailableBodyPrefix(PeekBo'
                                                            b'dyPrefix peek) const;\n'),
 'chrome/browser/sandium_deamp/body_sniffer_throttle.cc': (b'namespace sandium_body_sniffer {\n',
                                                           b'namespace sandium_body_sniffer {\n\nbool BodyHandl'
                                                           b'er::CanSkipWithAvailableBodyPrefix(PeekBodyPrefix) c'
                                                           b'onst {\n  return false;\n}\n'),
 'third_party/blink/public/common/loader/url_loader_throttle.h': (b'    virtual size_t PeekResponseBodyPrefix(ba'
                                                                  b'se::span<uint8_t> buffer) {\n      return 0;\n'
                                                                  b'    }\n',
                                                                  b'    virtual size_t PeekResponseBodyPrefix(ba'
                                                                  b'se::span<uint8_t> buffer);\n'),
 'third_party/blink/common/loader/url_loader_throttle.cc': (b'URLLoaderThrottle::Delegate::~Delegate() {}\n',
                                                            b'size_t URLLoaderThrottle::Delegate::PeekResponseBody'
                                                            b'Prefix(\n    base::span<uint8_t>) {\n  return 0;\n}'
                                                            b'\n\nURLLoaderThrottle::Delegate::~Delegate() {}\n')}
PINS = {'chrome/browser/sandium_deamp/body_sniffer_url_loader.h': ('20bcd2ea7739be3bf91eb4542805fc4ef02c2e3dcd664e78199a64ab8df1d3f9',
                                                            '0c5c35367918f6a425f910c0e483e0a04e7bc4df1c4ce8eead3e148c39e3e6e0'),
 'chrome/browser/sandium_deamp/body_sniffer_throttle.cc': ('2846561be052dc93d49c436d00cbb2b7a8062fde152284846a933d239cf86d64',
                                                           'f5ca9f2e3bcbde45ca94e45dcdd72eb242fe2cdb1b38e9b7366d04ba263798a1'),
 'third_party/blink/public/common/loader/url_loader_throttle.h': ('d7962cfc223e67d1b55b4477e65abb5ea6395042f45ec5121c5cfe71ab7f6555',
                                                                  '086765395f4f469fa8efd7d0d5cd03ed13f1f997bb7f29660251b972d1def836'),
 'third_party/blink/common/loader/url_loader_throttle.cc': ('ab009b3e7f6152401772a94ff5af037c3619e6d69eddabb2316be7897c671887',
                                                            '46bd24ee049cb857d1d24a7054862ba6ee9ad0948847d0d9c08c4855ee24d0a2')}
def digest(value):
    return hashlib.sha256(value).hexdigest()
def main(root, check):
    items=[]
    for rel,(old,new) in EDITS.items():
        p=root/rel
        if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()):
            raise ValueError('Invalid exact target: '+rel)
        before=p.read_bytes()
        if digest(before)!=PINS[rel][0] or before.count(old)!=1:
            raise ValueError('Unexpected preimage: '+rel)
        after=before.replace(old,new,1)
        if digest(after)!=PINS[rel][1] or after.count(new)!=1 or after.replace(new,old,1)!=before:
            raise ValueError('Unexpected postimage: '+rel)
        items.append((p,before,after))
    if not check:
        for p,before,after in items:
            with tempfile.NamedTemporaryFile(dir=p.parent,prefix='.sandium-outofline-',delete=False) as stream:
                temp=Path(stream.name)
                stream.write(after)
            try:
                if p.read_bytes()!=before: raise ValueError('Source changed')
                temp.replace(p)
            finally:
                temp.unlink(missing_ok=True)
    print('SANDIUM_PEEK_VIRTUAL_DEFAULTS_OUT_OF_LINE_STAGED check='+str(check))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--check',action='store_true')
    opts=parser.parse_args()
    main(opts.root,opts.check)
