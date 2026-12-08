"""Experimental accepted cold direct-web Viz channel prewarm, Android only."""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path

J = "chrome/android/java/src/org/chromium/chrome/browser/"
ACT = J + "ChromeTabbedActivity.java"
VIEW = J + "compositor/CompositorView.java"
CHROME = "chrome/browser/android/compositor/compositor_view.cc"
HEADER = "content/public/browser/android/compositor.h"
NATIVE = "content/browser/renderer_host/compositor_impl_android.cc"
ACTIVE_SLOT = '                            isLaunchingDraggedTabOrGroup || maybeHandleUrlIntent(intent);\n'
TAB_SLOT = '''        if (tab != null) {
            postProcessOpenedTab(tab, intent, glicConversationId);
            return true;
        }
'''
JAVA_SCOPE = '''    // Only initializeState's accepted initial route can set this scope.
    private boolean mSandiumColdDirectWebInitialIntent;

    private boolean sandiumHandleInitialUrlIntent(Intent intent) {
        mSandiumColdDirectWebInitialIntent = isColdStart();
        try {
            return maybeHandleUrlIntent(intent);
        } finally {
            mSandiumColdDirectWebInitialIntent = false;
        }
    }

    private void sandiumMaybePrewarmColdDirectWeb(
            Intent intent,
            @Nullable String url,
            @TabOpenType int openType,
            Tab tab,
            boolean waitingForReparenting,
            @Nullable String glicConversationId) {
        if (!mSandiumColdDirectWebInitialIntent
                || isActivityFinishingOrDestroyed()
                || waitingForReparenting
                || glicConversationId != null
                || tab.isIncognito()
                || openType != TabOpenType.OPEN_NEW_TAB
                || !Intent.ACTION_VIEW.equals(intent.getAction())
                || isProbablyFromChrome(
                        intent, IntentUtils.safeGetStringExtra(intent, Browser.EXTRA_APPLICATION_ID))
                || IntentHandler.wasIntentSenderChrome(intent)
                || IntentUtils.safeGetBooleanExtra(
                        intent, IntentHandler.EXTRA_INVOKED_FROM_SHORTCUT, false)
                || IntentUtils.safeGetBooleanExtra(
                        intent, IntentHandler.EXTRA_INVOKED_FROM_APP_WIDGET, false)
                || IntentHandler.isActorNotificationIntent(intent)
                || getProfileProviderSupplier().get() == null
                || isIncognitoModeForced()
                || url == null) {
            return;
        }

        String scheme = intent.getScheme();
        if (("http".equals(scheme) && url.startsWith("http://"))
                || ("https".equals(scheme) && url.startsWith("https://"))) {
            CompositorView.prewarmForColdDirectWeb();
        }
    }

'''
CPP = '''// static
void Compositor::PrewarmForColdDirectWeb() {
  if (!BrowserThread::CurrentlyOn(BrowserThread::UI) ||
      !CompositorImpl::IsInitialized() ||
      !base::android::ApplicationStatusListener::HasVisibleActivities()) {
    return;
  }

  auto* factory = BrowserGpuChannelHostFactory::instance();
  // Cached-channel callbacks can run synchronously. Leave that path entirely
  // to the existing compositor request (and do not warm it again).
  if (!factory || factory->GetGpuChannel()) {
    return;
  }

  static bool attempted = false;  // Browser UI thread only.
  if (attempted) {
    return;
  }
  attempted = true;
  LOG(WARNING) << "SandiumFrameGate cold_direct_viz_prewarm_request";
  factory->EstablishGpuChannel(base::BindOnce(
      [](scoped_refptr<gpu::GpuChannelHost> channel) {
        if (!channel || channel->IsLost() ||
            !base::android::ApplicationStatusListener::HasVisibleActivities()) {
          LOG(WARNING) << "SandiumFrameGate cold_direct_viz_prewarm_skipped";
          return;
        }
        LOG(WARNING) << "SandiumFrameGate cold_direct_viz_prewarm_callback";
        // This is the same pending, one-shot connection normally consumed by
        // the root compositor's successful GPU-channel callback.
        CompositorDependenciesAndroid::Get().TryEstablishVizConnectionIfNeeded();
      }));
}

'''
def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Expected exact unique anchor: " + repr(old))
    return s.replace(old, new, 1)

def activity(s):
    hook = '    private boolean maybeHandleSingleUrlIntent(Intent intent) {\n'
    s = once(s, 'import org.chromium.chrome.browser.compositor.CompositorViewHolder;\n',
             'import org.chromium.chrome.browser.compositor.CompositorView;\n'
             'import org.chromium.chrome.browser.compositor.CompositorViewHolder;\n')
    s = once(s, ACTIVE_SLOT, '                            isLaunchingDraggedTabOrGroup || sandiumHandleInitialUrlIntent(intent);\n')
    # Add helpers before the existing doc comment (don't move that comment).
    doc = ('    /**\n     * @param intent The received intent.\n'
           '     * @return Whether the Intent was successfully handled.\n     */\n')
    s = once(s, doc + hook, JAVA_SCOPE + doc + hook)
    i = s.index(hook)
    j = s.index('    private void postProcessOpenedTab(', i)
    m = s[i:j]
    if 'hasTabWaitingForReparenting' not in m or 'processUrlViewIntent(' not in m:
        raise ValueError("Cold direct intent callsite changed")
    m = once(m, TAB_SLOT,
             '        if (tab != null) {\n'
             '            sandiumMaybePrewarmColdDirectWeb(\n'
             '                    intent,\n'
             '                    url,\n'
             '                    tabOpenType,\n'
             '                    tab,\n'
             '                    hasTabWaitingForReparenting,\n'
             '                    glicConversationId);\n'
             '            postProcessOpenedTab(tab, intent, glicConversationId);\n'
             '            return true;\n'
             '        }\n')
    return s[:i] + m + s[j:]

def view(s):
    n = '    @NativeMethods\n    interface Natives {\n'
    v = ('    /** Requests the existing asynchronous browser GPU channel for a validated cold web launch. */\n'
         '    public static void prewarmForColdDirectWeb() {\n'
         '        CompositorViewJni.get().prewarmForColdDirectWeb();\n'
         '    }\n\n')
    return once(s, n, v+n+'        void prewarmForColdDirectWeb();\n\n')

def chrome(s):
    a = 'static bool JNI_CompositorView_IsSurfaceControlEnabled(JNIEnv* env) {\n'
    return once(s, a, ('static void JNI_CompositorView_PrewarmForColdDirectWeb(JNIEnv* env) {\n'
                       '  content::Compositor::PrewarmForColdDirectWeb();\n'
                       '}\n\n')+a)

def header(s):
    a = '  static void Initialize();\n'
    return once(s,a,a+'\n  // Starts the existing asynchronous GPU/Viz connection on the browser UI thread.\n'
                      '  static void PrewarmForColdDirectWeb();\n')

def native(s):
    inc = '#include "base/functional/bind.h"\n'
    s = once(s, inc, '#include "base/android/application_status_listener.h"\n'+inc)
    a = '// static\nvoid Compositor::CreateContextProvider(\n'
    return once(s,a,CPP+a)

EDITS = {ACT: activity, VIEW: view, CHROME: chrome, HEADER: header, NATIVE: native}
# Pin the effective restored compositor sources before this stage. Other
# reviewed layers touch ACT, VIEW and NATIVE; assert their markers as well.
PINS = {
    VIEW: "0c338078a505dcd2c78b2158b347b3d0632fab630b8efd6550e007213ec7df3b",
    NATIVE: "b8d40cec59a20d6f8c5721f6f3f3249567eab3ebbeb6422dabd24e78ef3f4121",
    CHROME: "876cd43fec7c3a4b57b481de168a83a1d28f6b1aa323cd5bf2fcc41c1846f77a",
    HEADER: "0cd63b6d999e62eb0048d1707805bf61c4d4603a60ad5c56111387bd86e801df",
}
UPSTREAM_PINS = {
    **PINS,
    CHROME: "5969d8a71af4f86556973c345dea01d0d550684d5f38701c8853a33b07bec1f0",
    ACT: "c13888336f01167eb33eb439a77f0c24be2a1672e3bbc2b7aa41af941c520157",
    VIEW: "eca530507d4447a6e5578324e54b113c9bb3ded0b1c7064785c514b410bf5e32",
    NATIVE: "e27e6ebebf718dc35474538cf49e66113d8268afc1ce019b338fd11cfda4dcd2",
}
REVIEWED = {
    ACT: ("SandiumStartupGate", "SandiumColdFrameTask"),
    VIEW: ("SandiumStartupGate", "android_surface_created"),
    NATIVE: ("android_root_surface_ready", "android_root_gpu_request", "android_root_gpu_callback"),
}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--check", action="store_true")
    p.add_argument("--upstream-check", action="store_true")
    args=p.parse_args()
    if args.upstream_check and not args.check:
        p.error("--upstream-check requires --check")
    edits=[]
    for name,fn in EDITS.items():
        f=args.root/name
        if f.is_symlink() or not f.is_file():
            raise ValueError("Not a regular source: "+name)
        raw=f.read_bytes()
        pins = UPSTREAM_PINS if args.upstream_check else PINS
        if name in pins and hashlib.sha256(raw).hexdigest()!=pins[name]:
            raise ValueError("Unexpected pinned source: "+name)
        t=raw.decode()
        if 'prewarmForColdDirectWeb' in t or 'PrewarmForColdDirectWeb' in t:
            raise ValueError("Refusing to reapply: "+name)
        if not args.upstream_check and not all(m in t for m in REVIEWED.get(name,())):
            raise ValueError("Missing reviewed overlays before stage: "+name)
        edits.append((f,fn(t).encode()))
    for f,data in edits:
        if not args.check:
            f.write_bytes(data)
        print("SANDIUM_DIRECT_COLD_VIZ_PREWARM_READY=1", f.relative_to(args.root),
              hashlib.sha256(data).hexdigest(), flush=True)
if __name__=="__main__":
    main()
