#!/usr/bin/env python3
"""Change only Sandium's browser-wide default Secure DNS to Automatic.

Preserve user-selected local state, custom templates, managed policy, ChromeOS,
and Android Private DNS. Apply to the pinned RawS production postimage.
"""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile

TARGET = 'chrome/browser/net/default_dns_over_https_config_source.cc'
PRE = '45f7e04a6923d785ac254608a602e51e60f8ea497520581ac99df08052cfa3ff'
POST = 'f756d3eedcb2a6b15890c264b3b66237aacfa952397e50b83ed897a0af6dabf6'
OLD = (b'#if BUILDFLAG(IS_ANDROID)\n'
       b'    constexpr auto kDefaultMode = net::SecureDnsMode::kOff;\n'
       b'#else\n'
       b'    constexpr auto kDefaultMode = net::SecureDnsMode::kAutomatic;\n'
       b'#endif\n')
NEW = b'    constexpr auto kDefaultMode = net::SecureDnsMode::kAutomatic;\n'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stage(root, check=False):
    p = root / TARGET
    if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
        raise ValueError('Invalid DNS default target')
    before = p.read_bytes()
    if sha(before) != PRE or before.count(OLD) != 1:
        raise ValueError('Unexpected DNS default preimage')
    after = before.replace(OLD, NEW, 1)
    if sha(after) != POST or after.count(NEW) != 1 or after.replace(NEW, OLD, 1) != before:
        raise ValueError('Unexpected DNS default postimage')
    if b'local_state->SetDefaultPrefValue(' not in after:
        raise ValueError('Must preserve default-pref semantics')
    if not check:
        with tempfile.NamedTemporaryFile(dir=p.parent, prefix='.sandium-dns-', delete=False) as f:
            temp = Path(f.name)
            f.write(after)
        try:
            os.chmod(temp, p.stat().st_mode & 0o777)
            if p.read_bytes() != before:
                raise ValueError('DNS default source changed')
            temp.replace(p)
        finally:
            temp.unlink(missing_ok=True)
    print('SANDIUM_SECURE_DNS_DEFAULT_AUTOMATIC_STAGED check=' + str(check))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--check', action='store_true')
    opts = parser.parse_args()
    stage(opts.root, opts.check)
