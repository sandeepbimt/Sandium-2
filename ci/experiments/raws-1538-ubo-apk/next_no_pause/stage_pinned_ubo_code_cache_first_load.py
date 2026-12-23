"""M158: use stock source-hash V8 code-cache first-load production for pinned uBO.
Only exact enabled+ready signed-package identity in an original regular profile's
persistent extension background page; never override explicit V8 cache option.
This is NOT a gate change, renderer trust change, cache-scheme widening, or CRX edit.
Default enabled for QA, feature rollback: SandiumPinnedUboCodeCacheFirstLoad.
Exact public preimage; apply after reviewed overlays; refuse mismatches.
"""
from hashlib import sha256
from pathlib import Path
import argparse

SOURCE='chrome/browser/extensions/chrome_content_browser_client_extensions_part.cc'
BEFORE='33eeca53dc41a519792309b0b82776803515e23bbc8e9a8ae883c60a65fb8a03'

def once(s,a,b):
    if s.count(a)!=1: raise ValueError('unexpected anchor '+a[:100])
    return s.replace(a,b,1)

def transform(raw):
    if sha256(raw).hexdigest()!=BEFORE:
        raise ValueError('M158 exact extension web preferences preimage mismatch')
    s=raw.decode('utf-8')
    s=once(s,'#include "build/chromeos_buildflags.h"', '''#include "base/metrics/field_trial.h"
#include "build/build_config.h"
#include "build/chromeos_buildflags.h"''')
    s=once(s,'#include "url/origin.h"', '''#include "url/origin.h"

#if BUILDFLAG(IS_ANDROID)
#include <android/trace.h>
#include "extensions/browser/raws_pinned_ubo.h"
#include "third_party/blink/public/mojom/v8_cache_options.mojom-shared.h"
#endif''')
    s=once(s,'namespace {\n\n// If non-null,', '''namespace {

#if BUILDFLAG(IS_ANDROID)
BASE_FEATURE(kSandiumPinnedUboCodeCacheFirstLoad,
             base::FEATURE_ENABLED_BY_DEFAULT);
#endif

// If non-null,''')
    old='''  extension_webkit_preferences::SetPreferences(extension, web_prefs);
  return true;'''
    new='''  extension_webkit_preferences::SetPreferences(extension, web_prefs);
#if BUILDFLAG(IS_ANDROID)
  // Chromium M158 already isolates and source-hash validates chrome-extension
  // code cache. For this exact reviewed persistent MV2 background page only,
  // produce that ordinary cache after its first successful script load rather
  // than waiting for a heat timestamp. No eager compilation, no trust change,
  // no readiness change, no network permission change, and no CRX mutation.
  auto* profile =
      Profile::FromBrowserContext(web_contents->GetBrowserContext());
  if (base::FeatureList::IsEnabled(kSandiumPinnedUboCodeCacheFirstLoad) &&
      profile && profile->IsRegularProfile() && !profile->IsOffTheRecord() &&
      profile == profile->GetOriginalProfile() && !profile->ShutdownStarted() &&
      GetViewType(web_contents) == mojom::ViewType::kExtensionBackgroundPage &&
      extension && registry->ready_extensions().Contains(extension->id()) &&
      extension->is_extension() && extension->manifest_version() == 2 &&
      BackgroundInfo::HasPersistentBackgroundPage(extension) &&
      extension->id() == raws_pinned_ubo::kExtensionId &&
      extension->version().GetString() == raws_pinned_ubo::kVersion &&
      extension->public_key() == raws_pinned_ubo::kSigningPublicKey &&
      (extension->location() == mojom::ManifestLocation::kInternal ||
       (extension->location() == mojom::ManifestLocation::kExternalPref &&
        extension->was_installed_by_default())) &&
      !base::CommandLine::ForCurrentProcess()->HasSwitch(
          ::switches::kV8CacheOptions) &&
      base::FieldTrialList::FindFullName("V8CacheOptions").empty() &&
      web_prefs->v8_cache_options == blink::mojom::V8CacheOptions::kDefault) {
    web_prefs->v8_cache_options =
        blink::mojom::V8CacheOptions::kCodeWithoutHeatCheck;
    if (ATrace_isEnabled()) {
      ATrace_beginSection("SandiumUbo.CodeCacheFirstLoad");
      ATrace_endSection();
    }
  }
#endif
  return true;'''
    s=once(s,old,new)
    return s.encode('utf-8')

def model(**kw):
    d=dict(feature=True,profile=True,regular=True,otr=False,original=True,
          shutdown=False,scheme=True,background=True,enabled=True,ready=True,
          extension=True,mv2=True,persistent=True,pinid=True,pinversion=True,
          pinkey=True,internal=True,externaldefault=False,explicit=False,trial=False,
          cache='default')
    d.update(kw)
    return (all(d[x] for x in ('feature','profile','regular','original','scheme',
             'background','enabled','ready','extension','mv2','persistent','pinid',
             'pinversion','pinkey')) and not (d['otr'] or d['shutdown'] or d['explicit'] or d['trial'])
             and (d['internal'] or d['externaldefault']) and d['cache']=='default')

def main(root,selftest=False):
    p=root/('m158__'+SOURCE.replace('/','__')) if selftest else root/SOURCE
    if p.is_symlink() or not p.is_file(): raise ValueError('unexpected source file')
    raw=p.read_bytes();post=transform(raw)
    print('before',sha256(raw).hexdigest(),'after',sha256(post).hexdigest())
    if selftest:
        try: transform(raw+b'\n')
        except ValueError: pass
        else: raise AssertionError('mismatched preimage passed')
        assert model() and model(internal=False,externaldefault=True)
        for flag in ('feature','profile','regular','original','scheme','background',
            'enabled','ready','extension','mv2','persistent','pinid','pinversion','pinkey'):
            assert not model(**{flag:False}),flag
        for flag in ('otr','shutdown','explicit','trial'): assert not model(**{flag:True}),flag
        assert not model(internal=False)
        for cache in ('none','code','without_heat','full_without_heat'): assert not model(cache=cache)
        assert post.count(b'web_prefs->v8_cache_options =\n')==1
        assert b'kFullCodeWithoutHeatCheck' not in post
        print('25 modeled eligibility cases, exact source transform, negative preimage: PASS. Not native compilation or startup proof.')
    else:
        p.write_bytes(post)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);a.add_argument('--self-test',action='store_true');args=a.parse_args();main(args.root,args.self_test)
