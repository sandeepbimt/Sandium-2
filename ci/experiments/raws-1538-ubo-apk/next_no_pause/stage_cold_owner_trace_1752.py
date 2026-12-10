#!/usr/bin/env python3
"""Trace-only successor for the exact #1752 native task and Java bridge overlays.

Import-safe, no scheduling changes or task data. Apply to the target source checkout
after the two verified predecessor stagers. Default dry-run; --apply writes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile

NATIVE = Path("base/task/common/task_annotator.cc")
JAVA = Path("base/android/java/src/org/chromium/base/task/TaskRunnerImpl.java")
LOCK = Path(__file__).with_name("exact-core-pins.json")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def unique(s, a, b):
    if s.count(a) != 1:
        raise ValueError(f"expected one exact anchor: {a!r}")
    return s.replace(a, b, 1)

N_EDITS = (
    ('#include <android/trace.h>\n', '#include <android/trace.h>\n#include <cstdio>\n'),
    ('if (expired || logs_remaining_ == 0 || !ATrace_isEnabled() || gettid() != getpid())',
     'if (expired || (logs_remaining_ == 0 && spans_remaining_ == 0) ||\n'
     '        !ATrace_isEnabled() || gettid() != getpid())'),
    ('    line_ = posted_from.line_number();\n',
     '    line_ = posted_from.line_number();\n'
     '    if (spans_remaining_ != 0 && !file_.empty()) {\n'
     '      char label[112];\n'
     '      const int n = std::snprintf(label, sizeof(label), "SandiumColdTask.%.*s:%d",\n'
     '                                  static_cast<int>(file_.size() < 72 ? file_.size() : 72),\n'
     '                                  file_.data(), line_);\n'
     '      if (n > 0 && static_cast<size_t>(n) < sizeof(label)) {\n'
     '        --spans_remaining_;\n'
     '        ATrace_beginSection(label);\n'
     '        span_ = true;\n'
     '      }\n'
     '    }\n'),
    ('  ~ScopedSandiumColdAnnotatedTask() {\n', '  ~ScopedSandiumColdAnnotatedTask() {\n'
     '    if (span_)\n'
     '      ATrace_endSection();\n'),
    ('  inline static thread_local unsigned logs_remaining_ = 48;\n',
     '  inline static thread_local unsigned logs_remaining_ = 48;\n'
     '  inline static thread_local unsigned spans_remaining_ = 128;\n'
     '  bool span_ = false;\n'),
)
J_EDITS = (
    ('                || sSandiumStartupJavaRemaining == 0 || sSandiumStartupJavaExpired) {\n',
     '                || (sSandiumStartupJavaRemaining == 0 && sSandiumColdJavaTraceRemaining == 0)\n'
     '                || sSandiumStartupJavaExpired) {\n'),
    ('    private static int sSandiumStartupJavaRemaining = 48;\n',
     '    private static int sSandiumStartupJavaRemaining = 48;\n'
     '    private static int sSandiumColdJavaTraceRemaining = 80;\n'),
    ('        try {\n            task.run();\n        } finally {\n'
     '            final long elapsed = SystemClock.elapsedRealtimeNanos() - started;\n',
     '        final boolean sandiumTrace = sSandiumColdJavaTraceRemaining > 0;\n'
     '        final String sandiumLabel =\n'
     '                sandiumTrace ? sandiumStartupJavaCallbackLabel(task.getClass().getName()) : null;\n'
     '        if (sandiumTrace) {\n'
     '            sSandiumColdJavaTraceRemaining--;\n'
     '            Trace.beginSection("SandiumColdJava."\n'
     '                    + (sandiumLabel.length() <= 96 ? sandiumLabel : "other"));\n'
     '        }\n'
     '        try {\n            task.run();\n        } finally {\n'
     '            if (sandiumTrace) Trace.endSection();\n'
     '            final long elapsed = SystemClock.elapsedRealtimeNanos() - started;\n'),
    ('+ " callback=" + sandiumStartupJavaCallbackLabel(task.getClass().getName()));',
     '+ " callback=" + (sandiumLabel != null ? sandiumLabel\n'
     '                                : sandiumStartupJavaCallbackLabel(task.getClass().getName())));'),
)

def transform(path, data):
    edits = {NATIVE: N_EDITS, JAVA: J_EDITS}[path]
    before = data.decode("utf-8", errors="strict")
    out = before
    for a, b in edits:
        out = unique(out, a, b)
    revert = out
    for a, b in reversed(edits):
        revert = unique(revert, b, a)
    if revert.encode() != data:
        raise ValueError(f"{path}: transform not reversible")
    return out.encode()

def stage(root, apply):
    root = root.resolve(strict=True)
    pins = json.loads(LOCK.read_text(encoding="utf-8"))
    inputs = []
    # Validate every preimage/postimage and capture originals before any source write.
    for rel in (NATIVE, JAVA):
        f = root / rel
        if f.is_symlink() or not f.is_file() or f.resolve(strict=True) != f:
            raise ValueError(f"{rel}: expected local, nonsymlink regular file")
        before = f.read_bytes()
        pin = pins[rel.as_posix()]
        if sha(before) != pin["before"]:
            raise ValueError(f"{rel}: unexpected source or already staged")
        after = transform(rel, before)
        if sha(after) != pin["after"]:
            raise ValueError(f"{rel}: unexpected postimage")
        inputs.append((f, before, after))
    if apply:
        tmp = []
        committed = []
        try:
            for f, before, after in inputs:
                if f.read_bytes() != before:
                    raise ValueError(f"{f.name}: source changed before apply")
                with tempfile.NamedTemporaryFile(dir=f.parent, prefix=".cold-owner-", delete=False) as t:
                    tmp.append((f, Path(t.name), before))
                    t.write(after)
                    t.flush()
                    os.fsync(t.fileno())
                os.chmod(t.name, stat.S_IMODE(f.stat().st_mode))
            for f, t, before in tmp:
                if f.read_bytes() != before:
                    raise ValueError(f"{f.name}: source changed during apply")
                os.replace(t, f)
                committed.append((f, before))
        except BaseException:
            # Set is prepared first; roll back already-replaced files on a later OS write error.
            for f, original in reversed(committed):
                with tempfile.NamedTemporaryFile(dir=f.parent, prefix=".cold-rollback-", delete=False) as t:
                    t.write(original)
                    back = t.name
                os.chmod(back, stat.S_IMODE(f.stat().st_mode))
                os.replace(back, f)
            raise
        finally:
            for _, t, _ in tmp:
                t.unlink(missing_ok=True)
    for f, _, after in inputs:
        print(f"{f.relative_to(root).as_posix()} {sha(after)}")
    print("COLD_OWNER_TRACE_STAGED" if apply else "COLD_OWNER_TRACE_EXACT_CHECK_OK")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path, help="Chromium source after exact #1752 attribution stages")
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()
    stage(args.root, args.apply)
