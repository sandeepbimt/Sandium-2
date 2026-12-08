#!/usr/bin/env python3
"""Trace queued and idle work separately, without changing pump decisions."""
from hashlib import sha256
from pathlib import Path
import argparse
import textwrap

REL = Path("base/message_loop/message_pump_android.cc")
PREIMAGE = "0577fc60255abe486677db5b20e749a0758393ccdbd6e15e7b08c3a75d48c8f6"
ROOT = '  const ScopedSandiumColdPumpTrace trace("SandiumColdPump.NonDelayed");\n'
HELPER = """
class ScopedSandiumPumpPhase {
 public:
  ScopedSandiumPumpPhase(bool active, const char* label) : active_(active) {
    if (active_)
      ATrace_beginSection(label);
  }
  ScopedSandiumPumpPhase(const ScopedSandiumPumpPhase&) = delete;
  ScopedSandiumPumpPhase& operator=(const ScopedSandiumPumpPhase&) = delete;
  ~ScopedSandiumPumpPhase() {
    if (active_)
      ATrace_endSection();
  }

 private:
  const bool active_;
};
"""

def wrap(block, label):
    return ('  {\n    const ScopedSandiumPumpPhase phase(trace.active(),\n'
            f'                                       "{label}");\n'
            + textwrap.indent(block, "  ") + "  }\n")

def transform(s):
    if "ScopedSandiumPumpPhase" in s:
        raise ValueError("Pump phases already staged")
    i = s.index("class ScopedSandiumColdPumpTrace {\n")
    j = s.index("\n};\n", i) + len("\n};\n")
    root = s[i:j].replace(" private:\n", "  bool active() const { return active_; }\n\n private:\n", 1)
    s = s[:i] + root + HELPER + s[j:]
    i = s.index(ROOT) + len(ROOT)
    j = s.index("\n}\n", i)
    body = s[i:j]
    begin, end = "  do {\n", "  } while (next_work_info.is_immediate());\n"
    idle = "  delegate_->DoIdleWork();\n"
    if any(body.count(x) != 1 for x in (begin, end, idle)):
        raise ValueError("Unexpected pump phases")
    a, b = body.index(begin), body.index(end) + len(end)
    body = body[:a] + wrap(body[a:b], "SandiumColdPump.ImmediateBatches") + body[b:]
    body = body.replace(idle, wrap(idle, "SandiumColdPump.NativeIdle"), 1)
    return s[:i] + body + s[j:]

def main():
    arg = argparse.ArgumentParser()
    arg.add_argument("source_root", type=Path)
    a = arg.parse_args()
    p = a.source_root / REL
    if p.is_symlink() or not p.is_file():
        raise ValueError("Unexpected Chromium input")
    before = p.read_bytes()
    if sha256(before).hexdigest() != PREIMAGE:
        raise ValueError("Unexpected Chromium post-trace preimage: " + sha256(before).hexdigest())
    after = transform(before.decode()).encode()
    p.write_bytes(after)
    print("SANDIUM_COLD_NATIVE_PUMP_SPLIT_READY=1", sha256(after).hexdigest(), flush=True)

if __name__ == "__main__":
    main()
