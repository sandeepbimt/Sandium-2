#!/usr/bin/env python3
"""Held C75/C77 De-AMP cosmetic correction. Preserve the existing Google AMP
badge footprint after link rewrite; never alter publisher/Turbo modes, browser
De-AMP policies, navigation/opt-out, or any other DOM element.
Source-only until exact successor native compile and Oppo acceptance.
"""
from pathlib import Path
import argparse
import hashlib
import re
import tempfile

RENDERER=Path("chrome/renderer/chrome_render_frame_observer.cc")
BROWSER=Path("chrome/browser/chrome_content_browser_client.cc")
BLOCK=re.compile(rb'constexpr char kRawSDisableAmp\[\] = R"DISABLEAMP\(\n[\s\S]*?\n\)DISABLEAMP";')
PRE="33b7302b1062bf8355981ae0a13840c5f3d596d32f68086587710ea79c81d848"
POST="71ab1fd7611f06e4f92bcfed1411f151f7c8a808bcc2a81ec462f65ab377a746"
GUARDS={
  RENDERER: {
    b"void ChromeRenderFrameObserver::SetRawSDisableAmp(": "5e6cee04e7addeaee74cdf4fd9a0351c5c0f795b7f3767228ede2af8dc1b291d"},
  BROWSER: {
    b"void RawSDisableAmpObserver::Send(": "88553a44d1c19124451441c7f54496318ac114a3d2940c711c9cae29633a0404",
    b"void RawSDisableAmpObserver::DOMContentLoaded(": "ea4a838938b5ef88e131679f5434a0fc2b50bc92339ed0ad44ccf08eaaf92f20",
    b"AmpMode RawSDisableAmpModeFor(": "abf2a98a5be9e4f5103357d584f84d8e97fa402bb6e224e455aa7637c77bb219"},
}
INSERT=b"""  // Accept only actual client AMP-cache encodings (no fuzzy host substrings).
"""
HELPER=b"""  // Google link rewrites may run after first paint. Conceal the decorative
  // badge without dropping its layout box, but own this change only while
  // the same precise mapping and badge remain valid. Never observe unrelated
  // page mutations; the per-owner observer watches only the mapped anchor.
  const googleBadgeByAnchor = new WeakMap();
  const googleBadgeByNode = new WeakMap();
  const concealGoogleAmpBadge = (anchor, logo, dst) => {
    const marker = mode === 1 ? 'data-amp-cdn' : 'jslog';
    const proof = anchor.getAttribute(marker);
    const prior = googleBadgeByAnchor.get(anchor);
    if (prior && prior.logo === logo && prior.valid() && prior.owns()) return;
    prior?.release(true);
    googleBadgeByNode.get(logo)?.release(true);
    const style = logo.style;
    if (!style || proof === null || style.getPropertyValue('visibility') === 'hidden') return;
    const valid = () => anchor.href === dst && mapped.get(anchor) === dst &&
        anchor.getAttribute(marker) === proof && !anchor.hasAttribute('download') &&
        [null, '', '_self'].includes(anchor.getAttribute('target')) &&
        anchor.contains(logo) &&
        logo.matches('[aria-label="AMP logo"], [aria-label="Logo AMP"]');
    if (!valid()) return;
    if (!modified.has(logo)) {
      if (modifiedCount >= 4096) return;
      modified.add(logo);
      modifiedCount++;
    }
    const oldValue = style.getPropertyValue('visibility');
    const oldPriority = style.getPropertyPriority('visibility');
    const owns = () => style.getPropertyValue('visibility') === 'hidden' &&
        style.getPropertyPriority('visibility') === 'important';
    let watcher;
    const state = {
      logo, valid, owns,
      release(restore) {
        watcher?.disconnect();
        if (googleBadgeByAnchor.get(anchor) === state) googleBadgeByAnchor.delete(anchor);
        // If another owner has claimed the same node, leave that new owner alone.
        if (googleBadgeByNode.get(logo) !== state) return;
        googleBadgeByNode.delete(logo);
        if (restore && owns()) {
          if (oldValue) style.setProperty('visibility', oldValue, oldPriority);
          else style.removeProperty('visibility');
        }
      }
    };
    style.setProperty('visibility', 'hidden', 'important');
    googleBadgeByAnchor.set(anchor, state);
    googleBadgeByNode.set(logo, state);
    watcher = new MutationObserver(() => {
      // Authored visibility changes take precedence; never overwrite them.
      if (!owns()) state.release(false);
      else if (!valid()) state.release(true);
    });
    watcher.observe(anchor, {subtree: true, childList: true, attributes: true,
        attributeFilter: ['href', marker, 'target', 'download', 'aria-label']});
    watcher.observe(logo, {attributes: true, attributeFilter: ['style']});
  };

"""
OLD=b"""    if (logo) patch(logo, 'hidden', '');
"""
NEW=b"""    if (logo) {
      if (mode === 1 || mode === 2) concealGoogleAmpBadge(a, logo, dst.href);
      else patch(logo, 'hidden', '');
    }
"""
def sha(b): return hashlib.sha256(b).hexdigest()

def enclosing_block(raw):
    ms=list(BLOCK.finditer(raw))
    if len(ms)!=1: raise ValueError("exact unique C75 De-AMP isolated JS block absent")
    return ms[0].start(),ms[0].end(),ms[0].group()

def verify_guard(raw,rel):
    for sig,pin in GUARDS[rel].items():
        if raw.count(sig)!=1: raise ValueError("De-AMP navigation guard missing")
        a=raw.index(sig);b=raw.index(b"\n}\n",a)+3
        if sha(raw[a:b])!=pin: raise ValueError("De-AMP navigation guard drift")

def updated(block):
    if sha(block)!=PRE or block.count(INSERT)!=1 or block.count(OLD)!=1 or HELPER in block:
        raise ValueError("exact C75 De-AMP script preimage drift")
    out=block.replace(INSERT,HELPER+INSERT,1).replace(OLD,NEW,1)
    if out.count(HELPER)!=1 or out.count(NEW)!=1 or out.replace(NEW,OLD,1).replace(HELPER,b"",1)!=block:
        raise ValueError("De-AMP badge exact inverse failed")
    return out

def transform(renderer,browser):
    verify_guard(renderer,RENDERER);verify_guard(browser,BROWSER)
    a,b,block=enclosing_block(renderer)
    out=updated(block)
    if sha(out)!=POST: raise ValueError("reviewed badge postimage drift")
    result=renderer[:a]+out+renderer[b:]
    if result[:a]!=renderer[:a] or result[a+len(out):]!=renderer[b:]:
        raise ValueError("unrelated renderer bytes modified")
    verify_guard(result,RENDERER)
    return result

def verify(renderer,browser):
    verify_guard(renderer,RENDERER);verify_guard(browser,BROWSER)
    _,_,block=enclosing_block(renderer)
    if sha(block)!=POST or block.count(HELPER)!=1 or block.count(NEW)!=1:
        raise ValueError("protected final De-AMP badge stage absent")
    if sha(block.replace(NEW,OLD,1).replace(HELPER,b"",1))!=PRE:
        raise ValueError("protected isolated script drift")

def stage(root,check=False,verify_only=False):
    root=root.resolve(strict=True)
    paths=[root/x for x in (RENDERER,BROWSER)]
    for p in paths:
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root):
            raise ValueError("exact source path unavailable")
    renderer,browser=[p.read_bytes() for p in paths]
    if verify_only: verify(renderer,browser);print("SANDIUM_DEAMP_GOOGLE_BADGE_FINAL_VERIFIED",POST,flush=True);return
    out=transform(renderer,browser)
    print("SANDIUM_DEAMP_GOOGLE_BADGE_BLOCK_PIN",PRE,"->",POST,flush=True)
    print("SANDIUM_DEAMP_GOOGLE_BADGE_FILE_PIN",sha(renderer),"->",sha(out),flush=True)
    if not check:
        with tempfile.NamedTemporaryFile(dir=paths[0].parent,prefix=".sandium-badge-",delete=False) as tmp:
            name=Path(tmp.name);tmp.write(out)
        try:
            if paths[0].read_bytes()!=renderer or paths[1].read_bytes()!=browser:
                raise ValueError("source changed after exact badge review")
            name.replace(paths[0])
        finally: name.unlink(missing_ok=True)
        verify(paths[0].read_bytes(),paths[1].read_bytes())
        print("SANDIUM_DEAMP_GOOGLE_BADGE_STAGED",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("root",type=Path)
    m=p.add_mutually_exclusive_group();m.add_argument("--check",action="store_true");m.add_argument("--verify",action="store_true")
    a=p.parse_args();stage(a.root,a.check,a.verify)






