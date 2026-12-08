#!/usr/bin/env python3
"""Trace exact queued startup phases and Java runnable identity. No policy changes."""
import argparse
import hashlib
from pathlib import Path

JAVA = Path("base/android/java/src/org/chromium/base/task/TaskRunnerImpl.java")
NATIVE = Path("content/browser/browser_main_loop.cc")
HASHES = {
    JAVA: "973f1ccdae7ff190f26e3557d7fb83d34a56eb60b293ec966a16451ebd57c062",
    NATIVE: "9c94a8c7eda7d42da50500b22cbb97801c224280cb310699af30995da5fd38a6",
}
J_IMPORTS = """import android.os.Looper;
import android.os.SystemClock;
import android.os.Trace;

"""
J_ORIG = """        Runnable task = dequeueTask(taskIndex);
        task.run();
"""
J_BODY = """        Runnable task = dequeueTask(taskIndex);
        if (!Trace.isEnabled() || Looper.myLooper() != Looper.getMainLooper()
                || sSandiumStartupJavaRemaining == 0 || sSandiumStartupJavaExpired) {
            task.run();
            return;
        }
        final long started = SystemClock.elapsedRealtimeNanos();
        if (sSandiumStartupJavaFirst == 0L) sSandiumStartupJavaFirst = started;
        if (started - sSandiumStartupJavaFirst >= 1_800_000_000L) {
            sSandiumStartupJavaExpired = true;
            task.run();
            return;
        }
        try {
            task.run();
        } finally {
            final long elapsed = SystemClock.elapsedRealtimeNanos() - started;
            if (elapsed >= 4_000_000L && sSandiumStartupJavaRemaining > 0) {
                sSandiumStartupJavaRemaining--;
                android.util.Log.i("SandiumStartupJava", "elapsed_us=" + elapsed / 1000L
                        + " callback=" + sandiumStartupJavaCallbackLabel(task.getClass().getName()));
            }
        }
"""
J_HELP = """    // Experimental test builds: static Java code identity only, never task arguments.
    private static long sSandiumStartupJavaFirst;
    private static boolean sSandiumStartupJavaExpired;
    private static int sSandiumStartupJavaRemaining = 48;

    private static String sandiumStartupJavaCallbackLabel(String name) {
        final int hiddenSuffix = name.indexOf('/');
        final String label = hiddenSuffix < 0 ? name : name.substring(0, hiddenSuffix);
        if (label.length() > 144 || !(label.startsWith("org.chromium.")
                || label.startsWith("defpackage.") || label.startsWith("android."))) {
            return "other";
        }
        for (int i = 0; i < label.length(); ++i) {
            final char c = label.charAt(i);
            if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z')
                    || (c >= '0' && c <= '9') || c == '$' || c == '_' || c == '.')) {
                return "other";
            }
        }
        return label;
    }

"""
C_INCLUDE = """#if BUILDFLAG(IS_ANDROID)
#include <android/trace.h>
#endif

"""
C_HELP = """#if BUILDFLAG(IS_ANDROID)
namespace {
class SandiumStartupPhaseTrace {
 public:
  explicit SandiumStartupPhaseTrace(const char* label)
      : active_(ATrace_isEnabled()) {
    if (active_)
      ATrace_beginSection(label);
  }
  SandiumStartupPhaseTrace(const SandiumStartupPhaseTrace&) = delete;
  SandiumStartupPhaseTrace& operator=(const SandiumStartupPhaseTrace&) = delete;
  ~SandiumStartupPhaseTrace() {
    if (active_)
      ATrace_endSection();
  }

 private:
  const bool active_;
};
}  // namespace
#endif

"""
PHASES = ("PreCreateThreads", "CreateThreads", "PostCreateThreads", "PreMainMessageLoopRun")
def only(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"anchor not unique: {old!r}")
    return src.replace(old, new, 1)
def strip_added(s, orig, added):
    for a in reversed(added):
        s = only(s, a, "")
    if s != orig:
        raise ValueError("Unexpected side effect outside trace anchors")

def patch_java(before):
    if "SandiumStartupJava" in before:
        raise ValueError("already patched")
    package = "package org.chromium.base.task;\n\n"
    entry = "    @CalledByNative\n    @VisibleForTesting\n    static void runTask(int taskIndex) {\n"
    a=before.index(entry)+len(entry)
    if not before[a:].startswith(J_ORIG):
        raise ValueError("Unexpected Java runnable invocation")
    result=before[:a]+J_BODY+before[a+len(J_ORIG):]
    result=only(result, package, package+J_IMPORTS)
    result=only(result, entry, J_HELP+entry)
    strip_added(only(result,J_BODY,J_ORIG),before,[J_IMPORTS,J_HELP])
    return result
def patch_native(before):
    place = "namespace content {\n"
    add=C_INCLUDE
    # The Android platform header is included after build flags are already in scope.
    before_ns=only(before,place,add+place+C_HELP)
    edits=[add,C_HELP]
    def make(label,indent):
        return "#if BUILDFLAG(IS_ANDROID)\n"+indent+"const SandiumStartupPhaseTrace sandium_trace(\"SandiumMainLoop."+label+"\");\n#endif\n"
    out=before_ns
    for n in PHASES:
        anchor=f"int BrowserMainLoop::{n}() {{\n"
        new=make(n,"  ")
        out=only(out,anchor,anchor+new)
        edits.append(new)
    anchor="""      [](BrowserMainLoop* self) {
        // Lambda to ignore the return value and always keep a clean exit code
"""
    extra=make("InterceptMainMessageLoopRun","        ")
    out=only(out,anchor,anchor.replace(" {\n"," {\n"+extra,1))
    edits.append(extra)
    strip_added(out,before,edits)
    return out
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ns=ap.parse_args()
    updates={}
    for file,fun in ((JAVA,patch_java),(NATIVE,patch_native)):
        p=ns.root/file
        raw=p.read_bytes()
        if p.is_symlink() or hashlib.sha256(raw).hexdigest()!=HASHES[file]:
            raise SystemExit("Exact startup owner preimage mismatch: "+str(file))
        updates[p]=fun(raw.decode()).encode()
    for f,blob in updates.items():
        f.write_bytes(blob)
        print("SANDIUM_STARTUP_OWNER_TRACE_READY=1",f.relative_to(ns.root),hashlib.sha256(blob).hexdigest())
if __name__=="__main__":
    main()
