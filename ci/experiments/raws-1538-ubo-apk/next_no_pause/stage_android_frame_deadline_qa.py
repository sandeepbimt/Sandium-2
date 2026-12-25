#!/usr/bin/env python3
"""Held C75/M158 QA-only Android compositor feature switches.

Both Default preserves existing paired trial, which enables BOTH features.
Set BOTH switches explicitly and restart for independent A/B (single override
skips the whole testing experiment). No changes to feature defaults, trial
config, scheduling, Java, DEX, network, typography, or protection.
"""
import argparse
from pathlib import Path
import hashlib
import json

FLAGS = "chrome/browser/about_flags.cc"
META = "chrome/browser/flag-metadata.json"
VIZ = "components/viz/common/features.cc"
VIZ_H = "components/viz/common/features.h"
TRIAL = "testing/variations/fieldtrial_testing_config.json"
UTIL = "components/variations/field_trial_config/field_trial_util.cc"
PRE = {
    FLAGS: "6ede2e111dbf14a039a83c08f5cdfc34972403956b6cde1f6a35f160b562885d",
    META: "fd4092604a515520d3f696c35a576d2262a47b37984e4781f8022140f3dd3390",
}
POST = {
    FLAGS: "890c30c945022aa110293c293323127112116c0e66a54fa20e482cfcc5aff9dd",
    META: "0d3d262a5804a67f4b9afea6fa6a73cf5553583e73b840f28e2dea6cc65e7595",
}
GUARDS = {
    VIZ: "e4e6729329ede80cf199ecb7755404f2d34a6ccb0b2911ad99c717f13fc32e0a",
    VIZ_H: "68243ac7b7e6c0247f3a0a1c9165d9ec1a0588f98e29cab4c1c6569f6216cade",
    TRIAL: "dccb44b9625d613eb5c921005246023533f70a6c9b7a0c47ba45ea4783da74c6",
    UTIL: "13a5a5477ec43e6d66e7b826533ea3bd5fa5e04416b30471b26f9339817568df",
}
NAMES = (b"sandium-qa-android-frame-deadlines", b"sandium-qa-multiple-swaps-per-vsync")
FLAG_ANCHOR = b'''#if BUILDFLAG(IS_ANDROID)
    {"sandium-qa-manual-begin-frame", "Sandium QA: Manual begin frame",
     "Test Chromium's existing manual initial BeginFrame path. "
     "Defaults to off; restart after changing.",
     kOsAndroid, FEATURE_VALUE_TYPE(features::kManualBeginFrame)},
#endif  // BUILDFLAG(IS_ANDROID)
'''
FLAG_BLOCK = b'''#if BUILDFLAG(IS_ANDROID)
    {"sandium-qa-android-frame-deadlines",
     "Sandium QA: Android custom frame deadlines",
     "QA only. Set both deadline and multiple-swaps flags explicitly, then "
     "restart. Both Default preserves the paired Chromium field trial.",
     kOsAndroid, FEATURE_VALUE_TYPE(features::kUseAndroidCustomFrameDeadlines)},
    {"sandium-qa-multiple-swaps-per-vsync",
     "Sandium QA: Multiple swaps per VSync",
     "QA only. Set both deadline and multiple-swaps flags explicitly, then "
     "restart. Both Default preserves the paired Chromium field trial.",
     kOsAndroid, FEATURE_VALUE_TYPE(features::kAllowMultipleSwapsPerVsync)},
#endif  // BUILDFLAG(IS_ANDROID)
'''
META_ANCHOR = b'''  {
    "name": "sandium-qa-manual-begin-frame",
    "owners": [ "sandeepbimt@users.noreply.github.com" ],
    "expiry_milestone": 160
  },
'''
META_BEFORE, META_AFTER = tuple(
    b'  {\n    "name": "' + n
    + b'",\n    "owners": [ "sandeepbimt@users.noreply.github.com" ],\n'
      b'    "expiry_milestone": 160\n  },\n' for n in NAMES
)
TRIAL_EXPECTED = [{
    "platforms": ["android"],
    "experiments": [{
        "name": "Enabled_PresentationOffset0",
        "params": {"presentation_offset": "0"},
        "enable_features": ["AllowMultipleSwapsPerVsync", "UseAndroidCustomFrameDeadlines"],
    }],
}]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def safe_path(root, rel):
    p = root / rel
    if p.is_symlink() or not p.is_file() or not p.resolve(strict=True).is_relative_to(root):
        raise ValueError("Unexpected staged Chromium source: " + rel)
    return p

def require(condition, message):
    if not condition:
        raise ValueError(message)

def splice(flags, meta):
    require(flags.count(FLAG_ANCHOR) == meta.count(META_ANCHOR) == 1,
            "Missing/duplicate exact QA anchor")
    require(flags.count(b'#include "components/viz/common/features.h"') == 1,
            "Existing scoped Viz header unavailable")
    require(all(n not in flags and n not in meta for n in NAMES), "Existing QA entry")
    require(b"kUseAndroidCustomFrameDeadlines" not in flags
            and b"kAllowMultipleSwapsPerVsync" not in flags, "Existing feature-to-flags mapping")
    f = flags.replace(FLAG_ANCHOR, FLAG_ANCHOR + FLAG_BLOCK, 1)
    m = meta.replace(META_ANCHOR, META_BEFORE + META_ANCHOR + META_AFTER, 1)
    require(all(f.count(n) == m.count(n) == 1 for n in NAMES), "QA flag is not unique")
    require(undo(f, m) == (flags, meta), "Exact source reverse reconstruction failed")
    return f, m

def undo(flags, meta):
    require(flags.count(FLAG_ANCHOR+FLAG_BLOCK) == 1
            and meta.count(META_BEFORE+META_ANCHOR+META_AFTER) == 1,
            "Missing/duplicate exact paired QA insertion")
    return (flags.replace(FLAG_ANCHOR+FLAG_BLOCK, FLAG_ANCHOR, 1),
            meta.replace(META_BEFORE+META_ANCHOR+META_AFTER, META_ANCHOR, 1))

def guard(values):
    for rel, digest in GUARDS.items():
        require(sha(values[rel]) == digest, "Exact native/trial source guard drift: " + rel)
    v, h = values[VIZ], values[VIZ_H]
    for anchor in (
        b'BASE_FEATURE(kAllowMultipleSwapsPerVsync, base::FEATURE_DISABLED_BY_DEFAULT);',
        b'BASE_FEATURE(kUseAndroidCustomFrameDeadlines,\n             base::FEATURE_DISABLED_BY_DEFAULT);',
        b'&kUseAndroidCustomFrameDeadlines, "presentation_offset", 0};',
        b'&kUseAndroidCustomFrameDeadlines, "sequence_strategy",\n        FrameDeadlineDeciderSequenceStrategy::kOsPreferredDeltaLocking,\n        &kFrameDeadlineDeciderSequenceStrategyOptions};',
        b'&kUseAndroidCustomFrameDeadlines, "max_non_interactive_idle_duration",\n        base::Milliseconds(50)};',
        b'&kUseAndroidCustomFrameDeadlines, "max_interaction_idle_duration",\n        base::Seconds(3)};',
    ):
        require(v.count(anchor) == 1, "Expected stock feature/parameter default absent")
    for anchor in (b'BASE_DECLARE_FEATURE(kAllowMultipleSwapsPerVsync);',
                   b'BASE_DECLARE_FEATURE(kUseAndroidCustomFrameDeadlines);'):
        require(h.count(anchor) == 1, "Expected stock feature declaration absent")
    study = json.loads(values[TRIAL])
    require(study.get("UseAndroidCustomFrameDeadlines") == TRIAL_EXPECTED,
            "Existing paired Android trial changed")
    util = values[UTIL]
    for anchor in (b'for (const auto* enabled_feature : experiment.enable_features) {\n'
                   b'    if (feature_list->IsFeatureOverridden(enabled_feature)) {\n'
                   b'      return true;\n',
                   b'for (const auto* disabled_feature : experiment.disable_features) {\n'
                   b'    if (feature_list->IsFeatureOverridden(disabled_feature)) {\n'
                   b'      return true;\n'):
        require(util.count(anchor) == 1, "Explicit override trial-skip logic changed")

def stage(root, mode):
    root = Path(root).resolve(strict=True)
    files = {rel: safe_path(root, rel) for rel in tuple(PRE) + tuple(GUARDS)}
    values = {rel: p.read_bytes() for rel, p in files.items()}
    guard(values)
    f, m = values[FLAGS], values[META]
    if mode == "verify":
        require(sha(f)==POST[FLAGS] and sha(m)==POST[META], "Final QA source postimage drift")
        original = undo(f, m)
        require(tuple(map(sha, original))==(PRE[FLAGS],PRE[META]), "Exact C75 reverse preimage drift")
        require(splice(*original)==(f,m), "Final exact transform mismatch")
    else:
        require(sha(f)==PRE[FLAGS] and sha(m)==PRE[META],
                "Wrong exact C75 post-ManualBeginFrame/flags metadata preimage")
        f,m = splice(f,m)
        require(sha(f)==POST[FLAGS] and sha(m)==POST[META], "Unexpected exact QA source postimage")
        if mode == "apply":
            for rel in (FLAGS,META):
                require(files[rel].read_bytes()==values[rel], "Source changed during staging")
            files[FLAGS].write_bytes(f)
            files[META].write_bytes(m)
    print("SANDIUM_ANDROID_FRAME_DEADLINE_QA_"+mode.upper()+"="+json.dumps(
        {"pre":PRE,"post":POST,"guards":GUARDS,"default_trial_preserved":True,
         "requires_both_explicit":True,"runtime_verified":False},sort_keys=True),flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("src",type=Path)
    g=p.add_mutually_exclusive_group()
    g.add_argument("--check",action="store_true")
    g.add_argument("--verify",action="store_true")
    args=p.parse_args()
    stage(args.src,"verify" if args.verify else "check" if args.check else "apply")

if __name__ == "__main__":
    main()