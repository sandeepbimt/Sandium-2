#!/usr/bin/env python3
"""Correct M158's preconnect scheme-only argument for explicit regular new tabs.

Do not preconnect external intents here (the startup delegate already does).
Do not initiate sockets for off-the-record, background/restore/popup tabs,
reparented WebContents, disabled renderers, or non-web URLs. Retain Chromium's
normal feature, low-memory, preloading-policy and LoadingPredictor gates.
"""
from hashlib import sha256
from pathlib import Path
import argparse

JAVA = Path("chrome/android/java/src/org/chromium/chrome/browser/tabmodel/ChromeTabCreator.java")
NATIVE = Path("chrome/browser/flags/android/chrome_feature_list.cc")
METHOD = """    private void maybePreconnectUrlAndSubResources(GURL url) {
        // This is an experimental performance optimization behind a flag that can speed up
        // navigation by starting the connection earlier.
        if (!ChromeFeatureList.isEnabled(ChromeFeatureList.PRECONNECT_ON_TAB_CREATION)) return;

        // We don't want to trigger preconnect for low end devices with low resources.
        if (SysUtils.isLowEndDevice()) return;

        // Skip preconnecting an empty URL.
        if (url.isEmpty()) return;

        Profile profile = getProfile();
        // Only preconnect if we are allowed to trigger preloading.
        if (PreloadPagesSettingsBridge.getState(profile) == PreloadPagesState.NO_PRELOADING) return;

        WarmupManager.getInstance().maybePreconnectUrlAndSubResources(profile, url.getScheme());
    }
"""
REPLACEMENT = """    private void maybePreconnectUrlAndSubResources(GURL url) {
        // Keep the upstream feature as a rollback switch. No incognito pre-connect.
        if (mIncognito
                || !ChromeFeatureList.isEnabled(ChromeFeatureList.PRECONNECT_ON_TAB_CREATION)
                || SysUtils.isLowEndDevice()) return;

        String spec = url.getValidSpecOrEmpty();
        String scheme = url.getScheme();
        if (spec.isEmpty()
                || (!UrlConstants.HTTP_SCHEME.equals(scheme)
                        && !UrlConstants.HTTPS_SCHEME.equals(scheme))) return;

        Profile profile = getProfile();
        if (profile.isOffTheRecord()
                || PreloadPagesSettingsBridge.getState(profile)
                        == PreloadPagesState.NO_PRELOADING) return;

        // Passing getScheme() alone made WarmupManager reject every URL.
        WarmupManager.getInstance().maybePreconnectUrlAndSubResources(profile, spec);
    }
"""
OLD_CALL = """            // Preconnect to the URL and its subresources as the tab is being created.
            maybePreconnectUrlAndSubResources(url);

"""
CALL_ANCHOR = """                                    intent, IntentHandler.EXTRA_DISABLE_INITIALIZE_RENDERER, false);
"""
NEW_CALL = """            // Only browser-UI foreground tabs: cold external intents already preconnect
            // in AsyncInitializationActivity. Do not add connection work to scripted popup,
            // background, restore, renderer-disabled, or WebContents transfer paths.
            if (type == TabLaunchType.FROM_CHROME_UI
                    && intent == null
                    && openInForeground
                    && !disableRenderer
                    && !isReparenting
                    && asyncParams == null
                    && !copyHistory) {
                maybePreconnectUrlAndSubResources(url);
            }
"""
FEATURE_OFF = "BASE_FEATURE(kPreconnectOnTabCreation, base::FEATURE_DISABLED_BY_DEFAULT);"
FEATURE_ON = "BASE_FEATURE(kPreconnectOnTabCreation, base::FEATURE_ENABLED_BY_DEFAULT);"

def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Reviewed exact preconnect anchor missing or duplicated: " + repr(old[:80]))
    return text.replace(old, new, 1)

def transform_java(raw):
    t=raw.decode("utf-8")
    out=once(t, METHOD, REPLACEMENT)
    out=once(out, OLD_CALL, "")
    out=once(out, CALL_ANCHOR, CALL_ANCHOR + NEW_CALL)
    # Prove the transform changed no other source, including tab selection/order.
    rt=once(out, CALL_ANCHOR + NEW_CALL, CALL_ANCHOR)
    rt=once(rt, "            // Check if the tab is being created asynchronously.\n",
            OLD_CALL + "            // Check if the tab is being created asynchronously.\n")
    rt=once(rt, REPLACEMENT, METHOD)
    if rt.encode("utf-8") != raw:
        raise ValueError("Unexpected preconnect edit scope")
    return out.encode("utf-8")

def transform_native(raw, enable_default):
    s=raw.decode("utf-8")
    return once(s, FEATURE_OFF, FEATURE_ON if enable_default else FEATURE_OFF).encode("utf-8")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--check", action="store_true")
    p.add_argument("--enable-default", action="store_true",
                   help="Enable safe guarded path; otherwise leave the existing feature OFF for QA.")
    a=p.parse_args()
    files = {a.source / JAVA: transform_java, a.source / NATIVE:
             lambda raw: transform_native(raw,a.enable_default)}
    outputs={}
    for f, fn in files.items():
        if f.is_symlink() or not f.is_file():
            raise ValueError("Missing regular reviewed source: "+str(f))
        outputs[f]=fn(f.read_bytes())
    for f,data in outputs.items():
        if not a.check: f.write_bytes(data)
        print("SANDIUM_GUARDED_TAB_PRECONNECT", f.relative_to(a.source),
              sha256(data).hexdigest(), "enabled="+str(a.enable_default), flush=True)

if __name__ == "__main__":
    main()
