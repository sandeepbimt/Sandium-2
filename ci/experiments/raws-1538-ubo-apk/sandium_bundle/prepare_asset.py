#!/usr/bin/env python3
"""Materialize reviewed, signed uBlock runtime assets into the Sandium source.

Run after exact combined patch stage, before GN generation. This stage packages
bytes only and does not change any extension permission or installation path.
"""
import argparse, hashlib, pathlib, shutil
from check_bundle import ROOT, PIN, latest, require, require_latest, verify

INPUT_SHA='d2639a73fb3bc443fb5117b0fd7cae29100f89caddf02149970a8e1f5ba1efad'
DEP='      "//chrome/android/webapk/libs/runtime_library:runtime_library_assets",'
NEW='      "//chrome/browser/resources/sandium_ublock:sandium_ublock_assets",'
GN='''# Copyright 2026 The Chromium Authors
# Use of this source code is governed by a BSD-style license that can be
# found in the LICENSE file.
import("//build/config/android/rules.gni")

# Keep the signed extension separate and unmodified inside the APK.
android_assets("sandium_ublock_assets") {
  disable_compression = true
  renaming_sources = [
    "ublock_origin.crx",
    "LICENSE-uBlock-Origin.txt",
    "NOTICE-uBlock-Origin.txt",
  ]
  renaming_destinations = [
    "sandium/ublock_origin.crx",
    "sandium/LICENSE-uBlock-Origin.txt",
    "sandium/NOTICE-uBlock-Origin.txt",
  ]
}
'''

def stage(source, crx, *, require_current=True):
    if require_current:
        require_latest(latest)
    verify(crx)
    build=source/'chrome/android/BUILD.gn'
    original=build.read_bytes()
    require(hashlib.sha256(original).hexdigest()==INPUT_SHA,'Unexpected source BUILD.gn; rebase and audit asset target')
    begin='  java_group("chrome_public_non_pak_assets") {'
    text=original.decode()
    require(text.count(begin)==1,'Missing expected APK assets group')
    start=text.index(begin)
    end=text.index('\n  }',start)
    block=text[start:end]
    require(block.count(DEP)==1 and NEW not in text,'Unexpected APK asset dependencies')
    target=source/'chrome/browser/resources/sandium_ublock'
    require(not target.exists(),'Expected a clean generated asset directory')
    files={'ublock_origin.crx':crx,
           'LICENSE-uBlock-Origin.txt':ROOT/'payload'/'LICENSE-uBlock-Origin.txt',
           'NOTICE-uBlock-Origin.txt':ROOT/'payload'/'NOTICE-uBlock-Origin.txt'}
    require(all(x.is_file() for x in files.values()), 'Missing bundled asset or notices')
    target.mkdir(parents=True)
    (target/'BUILD.gn').write_text(GN)
    for name,file in files.items(): shutil.copyfile(file,target/name)
    build.write_text(text[:start]+block.replace(DEP,DEP+'\n'+NEW)+text[end:])
    verify(target/'ublock_origin.crx')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=pathlib.Path)
    p.add_argument('crx',type=pathlib.Path,nargs='?',default=ROOT/'payload'/PIN['filename'])
    p.add_argument('--offline-test-only',action='store_true')
    a=p.parse_args()
    stage(a.source,a.crx,require_current=not a.offline_test_only)
    print('Bundled asset, license and source notice staged')
