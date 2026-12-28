#!/usr/bin/env python3
"""Source-only M159 wrapper of the unchanged full-checkpoint shard implementation."""
from __future__ import annotations
import argparse, hashlib, importlib.util, os, sys, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
ORIGINAL=ROOT/'.circleci/scripts/sandium-checkpoint-shards.py'
EXPECTED='c2269e1e3bf350d8530648401195385ade4a63ed016457ae3be1a432a2ea3b0f'

def need(v,m):
    if not v: raise ValueError(m)
def load():
    need(ORIGINAL.is_file() and not ORIGINAL.is_symlink() and hashlib.sha256(ORIGINAL.read_bytes()).hexdigest()==EXPECTED,'original shard codec drift')
    spec=importlib.util.spec_from_file_location('source_only_shards_codec',ORIGINAL)
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    def discover(root,work):
        src=work/'src'
        need(work.is_dir() and src.is_dir() and not work.is_symlink() and not src.is_symlink(),'source work missing')
        need(not (src/'out').exists() and not (src/'out').is_symlink(),'source-only archive must have no output')
        for p in (work/'.gclient',src/'.git',work/'depot_tools'/'.git',work/'.sandium'/'checkpoint-manifest.txt'):
            need(p.exists() and not p.is_symlink(),'missing source checkpoint component')
        cand=[p for p in mod.children(work) if p!=src]+mod.children(src)
        rels=sorted(p.relative_to(root).as_posix() for p in cand)
        need(bool(rels) and all(a!=b and not b.startswith(a.rstrip('/')+'/') for a,b in zip(rels,rels[1:])),'overlapping source-only roots')
        return cand,[work,src]
    mod.discover_candidates=discover
    return mod

def validate_scope(mod,root):
    payload,_=mod.load_manifest(root)
    need(payload.get('checkpoint_manifest',{}).get('PRODUCT')=='SandiumM159SourceOnly','not a source-only checkpoint')
    for sh in payload['shards']:
        for p in sh['root_paths']:
            need(not p.startswith('work/source/src/out/') and p!='work/source/src/out','source-only manifest contains output')
    return payload

def operate(action,root,workers=8):
    mod=load()
    if action=='archive':
        mod.archive(root,workers)
        validate_scope(mod,root)
    elif action=='verify':
        validate_scope(mod,root);mod.verify(root,zstd_test=False,workers=workers)
    else:
        need(not (root/'work/source').exists() and not (root/'work/source').is_symlink(),'restore requires empty source')
        validate_scope(mod,root);mod.restore(root,workers)
        need(not (root/'work/source/src/out').exists(),'restored source includes output')

def selftest():
    import shutil
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);work=root/'work/source';src=work/'src'
        (src/'.git').mkdir(parents=True);(work/'depot_tools/.git').mkdir(parents=True)
        (work/'.sandium').mkdir();(work/'.gclient').write_text('example')
        (work/'.sandium/checkpoint-manifest.txt').write_text('PRODUCT=SandiumM159SourceOnly\n')
        (src/'VERSION.txt').write_text('159')
        (work/'depot_tools/tool.txt').write_bytes(b'locked tools')
        operate('archive',root,2);operate('verify',root,2)
        shutil.rmtree(work)
        operate('restore',root,2)
        need((src/'VERSION.txt').read_text()=='159' and (work/'depot_tools/tool.txt').read_bytes()==b'locked tools' and not (src/'out').exists(),'source-only roundtrip failed')
        (src/'out').mkdir()
        mod=load()
        try:mod.discover_candidates(root,work);raise AssertionError('output admitted')
        except ValueError:pass
    print('M159_SOURCE_ONLY_SHARD_ROUNDTRIP_PASS')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['archive','verify','restore','selftest']);p.add_argument('--root',type=Path,default=ROOT);p.add_argument('--workers',type=int,default=8);a=p.parse_args()
    if a.action=='selftest':selftest()
    else:operate(a.action,a.root.resolve(),a.workers)
