#!/usr/bin/env python3
"""Exact Chromium M158 Android TreesInViz fieldtrial default disabled.
Moves Android from existing Enabled to existing Disabled platform list only.
The base feature stays disabled by default; explicit normal chrome://flags
feature overrides stay authoritative. No global trial switch, prefs, Java, CRX,
network, or other feature state changes. Exact reversible source-only stage.
"""
import argparse, copy, hashlib, json, os, tempfile
from pathlib import Path
TARGET='testing/variations/fieldtrial_testing_config.json'
PRE='f080043883bdaa5aaf5e68a10dc9428c68279d141e59a406163cb29c54cd89b7'
POST='dccb44b9625d613eb5c921005246023533f70a6c9b7a0c47ba45ea4783da74c6'
OLD=b'"TreesInViz": [\n        {\n            "platforms": [\n                "linux"\n            ],\n            "experiments": [\n                {\n                    "name": "Disabled",\n                    "disable_features": [\n                        "TreesInViz"\n                    ]\n                }\n            ]\n        },\n        {\n            "platforms": [\n                "android",\n                "chromeos",\n                "mac",\n                "windows"\n            ],\n            "experiments": [\n                {\n                    "name": "Enabled",\n                    "enable_features": [\n                        "TreesInViz"\n                    ]\n                }\n            ]\n        }\n    ],'
NEW=b'"TreesInViz": [\n        {\n            "platforms": [\n                "android",\n                "linux"\n            ],\n            "experiments": [\n                {\n                    "name": "Disabled",\n                    "disable_features": [\n                        "TreesInViz"\n                    ]\n                }\n            ]\n        },\n        {\n            "platforms": [\n                "chromeos",\n                "mac",\n                "windows"\n            ],\n            "experiments": [\n                {\n                    "name": "Enabled",\n                    "enable_features": [\n                        "TreesInViz"\n                    ]\n                }\n            ]\n        }\n    ],'
BASE=b'BASE_FEATURE(kTreesInViz, base::FEATURE_DISABLED_BY_DEFAULT);'
FLAGS=b'{"trees-in-viz", flag_descriptions::kTreesInVizName,\n     flag_descriptions::kTreesInVizDescription, kOsAll,\n     FEATURE_VALUE_TYPE(features::kTreesInViz)},'
UPSTREAM_GUARDS={
  'components/variations/field_trial_config/field_trial_util.cc':'13a5a5477ec43e6d66e7b826533ea3bd5fa5e04416b30471b26f9339817568df',
  'components/variations/service/variations_field_trial_creator.cc':'d4b177da93352d372041500727ab95b20320c2a839f2b08a2f8c8d1e1ac95d42',
}
STUDY=[{'platforms':['linux'],'experiments':[{'name':'Disabled','disable_features':['TreesInViz']}]}, {'platforms':['android','chromeos','mac','windows'],'experiments':[{'name':'Enabled','enable_features':['TreesInViz']}]}]
def sha(x):return hashlib.sha256(x).hexdigest()
def safe_file(root,rel):
 p=root/rel
 if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()):raise ValueError('Unexpected source path '+rel)
 return p
def verify_semantics(before,after):
 a=json.loads(before);b=json.loads(after)
 if a.get('TreesInViz')!=STUDY:raise ValueError('Unexpected exact original TreesInViz study')
 expected=copy.deepcopy(a);expected['TreesInViz'][0]['platforms']=['android','linux'];expected['TreesInViz'][1]['platforms']=['chromeos','mac','windows']
 if b!=expected:raise ValueError('Unexpected semantic fieldtrial difference')
 if sum('TreesInViz' in json.dumps(x) for x in b.values())!=1:raise ValueError('Extra TreesInViz study or feature override')
def transform(raw,reverse=False):
 expected=POST if reverse else PRE;post_expected=PRE if reverse else POST;old,new=(NEW,OLD) if reverse else (OLD,NEW)
 if sha(raw)!=expected or raw.count(old)!=1:raise ValueError('Unexpected exact fieldtrial preimage')
 post=raw.replace(old,new,1)
 if sha(post)!=post_expected:raise ValueError('Unexpected exact fieldtrial postimage')
 verify_semantics(post,raw) if reverse else verify_semantics(raw,post)
 return post
def guard_features(root):
 # Existing Sandium Bare/manual patches touch these full files, not the exact
 # TreesInViz definition or user override. Exact unique relevant anchors only.
 if safe_file(root,'cc/base/features.cc').read_bytes().count(BASE)!=1:raise ValueError('Unexpected TreesInViz native default')
 if safe_file(root,'chrome/browser/about_flags.cc').read_bytes().count(FLAGS)!=1:raise ValueError('Unexpected TreesInViz chrome://flags mapping')
 for rel,digest in UPSTREAM_GUARDS.items():
  if sha(safe_file(root,rel).read_bytes())!=digest:raise ValueError('Variation default/override precedence source drift '+rel)
def stage(root,check=False,verify=False,reverse=False):
 guard_features(root);p=safe_file(root,TARGET);raw=p.read_bytes()
 if verify:
  transform(raw,True);print('SANDIUM_ANDROID_TREES_IN_VIZ_DISABLED_DEFAULT_SOURCE_VERIFIED='+POST);return
 post=transform(raw,reverse)
 if not check:
  with tempfile.NamedTemporaryFile(dir=p.parent,prefix='.sandium-trees-default-',delete=False) as f:
   tmp=Path(f.name);f.write(post)
  try:
   os.chmod(tmp,p.stat().st_mode & 0o777)
   if p.read_bytes()!=raw:raise ValueError('Source changed during staging')
   tmp.replace(p)
  finally:tmp.unlink(missing_ok=True)
 print('SANDIUM_ANDROID_TREES_IN_VIZ_DISABLED_DEFAULT_STAGED check='+str(check)+' reverse='+str(reverse)+' sha='+sha(post))
if __name__=='__main__':
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('root',type=Path);g=a.add_mutually_exclusive_group();g.add_argument('--check',action='store_true');g.add_argument('--verify',action='store_true');g.add_argument('--reverse',action='store_true');z=a.parse_args();stage(z.root,z.check,z.verify,z.reverse)
