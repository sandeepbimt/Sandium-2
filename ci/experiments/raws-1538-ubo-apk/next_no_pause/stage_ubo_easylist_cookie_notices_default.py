#!/usr/bin/env python3
"""Add the official EasyList cookie filter to the existing fresh-install seed.

Run ONLY after the exact reviewed default stage, before compile. The signed
publisher CRX is read-only. No changes to update paths or existing profiles.
Use --verify after compile to reconstruct and check the exact preimage.
"""
import argparse, hashlib, io, json, re, struct, zipfile
from pathlib import Path
REL = 'extensions/browser/crx_installer.cc'
PRE = 'bb1ba98b23a73c8c9e762b2d3ef9d4a093d28545bb2e32fc0d326e95271c8aab'
BETA = '85cce5295b64830e34d2cdd212eb19954190f35fa118053d239b1377d8753f56'
STABLE = 'c72ff916ad89b734a95c9b958306a2433c70456dacc0665036939904e7815590'
KEY = 'fanboy-cookiemonster'
OLD = b'                             "ublock-cookies-easylist",\n'
NEW = b'                             "fanboy-cookiemonster",\n' + OLD
SUSPEND_OFF = b'                    defaults.Set("suspendUntilListsAreLoaded", false);\n'
GUARDS = (b'raws_seed_ubo_preset_', b'!update_from_settings_page_', b'!current_version_.IsValid()', b'snapshot.settings().empty()', b'defaults.Set("selectedFilterLists", std::move(lists))')

def sha(b): return hashlib.sha256(b).hexdigest()

def verify_package(raw):
    if sha(raw) not in (BETA, STABLE) or raw[:8] != b'Cr24\x03\x00\x00\x00':
        raise ValueError('Wrong reviewed publisher CRX')
    offset = 12 + struct.unpack_from('<I', raw, 8)[0]
    with zipfile.ZipFile(io.BytesIO(raw[offset:])) as z:
        paths = [name for name in ('assets/assets.dev.json','assets/assets.json') if name in z.namelist()]
        if len(paths) != 1: raise ValueError('Ambiguous asset catalogue')
        item = json.loads(z.read(paths[0]))[KEY]
        if item['group'] != 'annoyances' or item['title'] != 'EasyList \u2013 Cookie Notices':
            raise ValueError('Publisher filter identity mismatch')
    return sha(raw)

def transform(raw, expected=PRE):
    if sha(raw) != expected or raw.count(OLD) != 1 or b'"fanboy-cookiemonster"' in raw or raw.count(SUSPEND_OFF) != 1 or not all(x in raw for x in GUARDS):
        raise ValueError('Exact native fresh install seed or scope drift')
    out = raw.replace(OLD, NEW, 1)
    if out.count(NEW) != 1 or out.replace(NEW, OLD, 1) != raw:
        raise ValueError('Invalid inverse')
    return out

def verify(out):
    if out.count(NEW) != 1: raise ValueError('Missing exact addition')
    original = out.replace(NEW, OLD, 1)
    if transform(original) != out: raise ValueError('Exact original source not preserved')
    return sha(out)

def selftest():
    fixture=b'\n'.join(GUARDS)+b'\n'+SUSPEND_OFF+OLD+b'                             "adguard-cookies",\n'
    post=transform(fixture,sha(fixture))
    assert post.replace(NEW,OLD,1)==fixture and post.count(b'"fanboy-cookiemonster"')==1
    for bad in (fixture+OLD,fixture.replace(SUSPEND_OFF,b''),fixture.replace(GUARDS[2],b''),fixture+b'"fanboy-cookiemonster"'):
        try: transform(bad,sha(bad))
        except ValueError: pass
        else: raise AssertionError('unsafe fixture admitted')
    try: transform(fixture,'0'*64)
    except ValueError: pass
    else: raise AssertionError('wrong SHA admitted')
    print('PASS: one-list addition, inverse and five scope/drift negatives (synthetic fixture only)')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('src',type=Path,nargs='?');p.add_argument('--crx',type=Path);p.add_argument('--check',action='store_true');p.add_argument('--verify',action='store_true');p.add_argument('--self-test',action='store_true');a=p.parse_args()
    if a.self_test:
        selftest()
        if a.crx: print('CRX catalogue verified '+verify_package(a.crx.read_bytes()))
        return
    if not a.src or not a.crx or a.check and a.verify: raise ValueError('Explicit source, CRX and mode required')
    verify_package(a.crx.read_bytes())
    root=a.src.resolve(strict=True); path=root/REL
    if path.is_symlink() or path.resolve(strict=True).relative_to(root).as_posix()!=REL: raise ValueError('Unsafe source path')
    raw=path.read_bytes()
    if a.verify: print('SANDIUM_COOKIE_NOTICES_DEFAULT_VERIFIED='+verify(raw));return
    post=transform(raw)
    if not a.check:
        try:
            path.write_bytes(post)
            if verify(path.read_bytes())!=sha(post): raise ValueError('write drift')
        except BaseException:
            path.write_bytes(raw)
            if sha(path.read_bytes())!=PRE: raise ValueError('restore drift')
            raise
    print('SANDIUM_COOKIE_NOTICES_DEFAULT_POST_SHA256='+sha(post))
if __name__=='__main__':main()