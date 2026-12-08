"""Experiment only: let Android process frame work between short cold browser task batches."""
import argparse
from pathlib import Path

PATH = "base/message_loop/message_pump_android.cc"
START = "void MessagePumpAndroid::DoNonDelayedLooperWork(bool do_idle_work) {\n"
END = "void MessagePumpAndroid::Run(Delegate* delegate) {\n"

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Expected a unique input anchor: " + repr(old))
    return s.replace(old, new, 1)

HELPER = '''// Experiment only: no task reordering, and no steady-state or child-process change.
TimeTicks SandiumColdUiPassStart(bool is_type_ui) {
  if (!is_type_ui || getpid() != gettid() ||
      !CommandLine::InitializedForCurrentProcess()) {
    return TimeTicks();
  }

  static const bool is_candidate_browser =
      !CommandLine::ForCurrentProcess()->HasSwitch("type") &&
      !CommandLine::ForCurrentProcess()->HasSwitch("disable-sandium-cold-ui-yield");
  if (!is_candidate_browser)
    return TimeTicks();

  static bool window_expired = false;  // Process main thread only.
  if (window_expired)
    return TimeTicks();
  const auto now = TimeTicks::Now();
  static const auto first_ui_pass = now;
  if (now - first_ui_pass >= Milliseconds(950)) {
    window_expired = true;
    return TimeTicks();
  }
  return now;
}

bool SandiumColdUiPassExhausted(TimeTicks started, TimeTicks now) {
  return !started.is_null() && now - started >= Milliseconds(8);
}

'''

INPUT_YIELD = '''      if (InputHintChecker::HasInput()) {
        InputHintChecker::GetInstance().set_is_after_input_yield(true);
        ScheduleWork();
        return;
      }
'''
CANDIDATE_YIELD = '''
      // Do not preempt running tasks; a fresh Android Looper turn can service
      // a pending frame before the next batch of queued tasks.
      if (!sandium_pass_started.is_null() &&
          SandiumColdUiPassExhausted(sandium_pass_started, TimeTicks::Now())) {
        const ScopedSandiumColdPumpTrace yield_trace("SandiumColdPump.BudgetYield");
        ScheduleWork();
        return;
      }
'''

def transform(s):
    if "SandiumColdUiPassStart(" in s:
        raise ValueError("Already staged")
    if s.count("class ScopedSandiumColdPumpTrace {") != 1:
        raise ValueError("Expected predecessor #1720 probe source")
    s = once(s, '#include "base/check_op.h"\n',
             '#include "base/check_op.h"\n#include "base/command_line.h"\n')
    include_anchor = '''// https://crbug.com/873588. The stack may not be aligned when the ALooper calls\n'''
    s = once(s, include_anchor, HELPER + include_anchor)
    if s.count(START) != 1 or s.count(END) != 1 or s.index(START) >= s.index(END):
        raise ValueError("Unexpected native UI-loop method boundaries")
    a,b = s.index(START),s.index(END)
    f = s[a:b]
    predecessor = '  const ScopedSandiumColdPumpTrace trace("SandiumColdPump.NonDelayed");\n'
    f = once(f, predecessor, predecessor +
        "  const TimeTicks sandium_pass_started = SandiumColdUiPassStart(is_type_ui_);\n")
    existing_batch = "    next_work_info = delegate_->DoWork();\n"
    f = once(f, existing_batch,
        '    {\n      const ScopedSandiumColdPumpTrace batch_trace("SandiumColdPump.WorkBatch");\n'
        '      next_work_info = delegate_->DoWork();\n    }\n')
    f = once(f, INPUT_YIELD, INPUT_YIELD + CANDIDATE_YIELD)
    return s[:a] + f + s[b:]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("source_root", type=Path)
    p.add_argument("--check", action="store_true")
    opts = p.parse_args()
    f = opts.source_root / PATH
    if f.is_symlink() or not f.is_file():
        raise ValueError("Unexpected Android pump source")
    result = transform(f.read_text(encoding="utf-8"))
    if not opts.check:
        f.write_text(result, encoding="utf-8", newline="\n")
    print("SANDIUM_COLD_UI_BOUNDED_DRAIN_READY=1", flush=True)

if __name__ == "__main__":
    main()
