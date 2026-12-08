#!/usr/bin/env python3
"""Test-only startup trace to match a verified storage queue to task posting sites."""
import argparse
import hashlib
from pathlib import Path

TRACKER = Path('base/task/thread_pool/task_tracker.cc')
STORAGE = Path('extensions/browser/api/storage/storage_frontend.cc')
SHA = {
    TRACKER: '598781e62f3d6237c98b98641cab9efd15636937fd72bcf7793895f9e21eee24',
    STORAGE: '6d34d715565d5245726690837ebd682a32c8795a4e019f1ce9fdb72f640d89e4',
}
GUARD = '#if BUILDFLAG(IS_ANDROID) && __ANDROID_API__ >= 29'
INCL = GUARD + '''
#include <android/trace.h>
#include <string_view>

#include "base/strings/strcat.h"
#include "base/strings/string_number_conversions.h"
#endif

'''
BODY = '''class SandiumStartupPoolTrace {
 public:
  SandiumStartupPoolTrace(const Task& task,
                          const TaskTraits& traits,
                          const TaskSource* source,
                          const SequenceToken& token) {
    if (!ATrace_isEnabled() || !traits.may_block() ||
        traits.shutdown_behavior() != TaskShutdownBehavior::SKIP_ON_SHUTDOWN ||
        source->execution_mode() != TaskSourceExecutionMode::kSequenced ||
        !token.IsValid() || remaining_.load(std::memory_order_relaxed) == 0 ||
        !CommandLine::InitializedForCurrentProcess() ||
        CommandLine::ForCurrentProcess()->HasSwitch("type")) {
      return;
    }
    const auto now = TimeTicks::Now();
    static const auto first_traced_task = now;
    if (now - first_traced_task >= Seconds(5)) {
      return;
    }
    started_ = now;
    token_ = token.ToInternalValue();
    line_ = task.posted_from.line_number();
    if (const char* path = task.posted_from.file_name()) {
      const std::string_view path_view(path);
      const auto slash = path_view.find_last_of('/');
      file_ = path_view.substr(slash == std::string_view::npos ? 0 : slash + 1);
    }
  }

  ~SandiumStartupPoolTrace() {
    if (started_.is_null()) {
      return;
    }
    const auto elapsed = TimeTicks::Now() - started_;
    if (elapsed < Milliseconds(8)) {
      return;
    }
    auto remaining = remaining_.load(std::memory_order_relaxed);
    do {
      if (remaining == 0) {
        return;
      }
    } while (!remaining_.compare_exchange_weak(
        remaining, remaining - 1, std::memory_order_relaxed));
    // Compiled source basename, source line and process-local sequence ID;
    // never capture an extension key, page, argument or task payload.
    const std::string name = StrCat(
        {"SandiumPoolDone:", NumberToString(token_), ":",
         NumberToString(elapsed.InMicroseconds()), ":", file_.substr(0, 56), ":",
         NumberToString(line_)});
    ATrace_beginSection(name.c_str());
    ATrace_endSection();
  }

 private:
  inline static std::atomic_uint remaining_{64};
  TimeTicks started_;
  int token_ = -1;
  int line_ = 0;
  std::string_view file_ = "unknown";
};
'''
RUN = '''void TaskTracker::RunTaskImpl(Task& task,
                              const TaskTraits& traits,
                              TaskSource* task_source,
                              const SequenceToken& token) {
'''
TRACE = '  void OnBackendTaskEntry() { Transition(Phase::kStoreAccess); }\n'
NEW_TRACE = '''  void OnBackendTaskEntry() {
''' + GUARD + '''
    if (ATrace_isEnabled()) {
      ATrace_setCounter("SandiumUbo.Storage.BackendSequence",
                        base::internal::SequenceToken::GetForCurrentThread()
                            .ToInternalValue());
    }
#endif
    Transition(Phase::kStoreAccess);
  }
'''

def one(s, a, b):
    if s.count(a) != 1:
        raise ValueError(f"Expected exact anchor: {a!r}")
    return s.replace(a, b, 1)

def stage(path, raw):
    if hashlib.sha256(raw).hexdigest() != SHA[path]:
        raise ValueError(f"Unexpected pinned input at {path}")
    t = raw.decode()
    if path == TRACKER:
        inc = '#include "build/build_config.h"\n\n'
        tag = 'using perfetto::protos::pbzero::ChromeThreadPoolTask;\n'
        t = one(t, inc, inc + INCL)
        t = one(t, tag, GUARD + '\n' + BODY + '#endif\n\n' + tag)
        t = one(t, RUN, RUN + GUARD + '\n'
                '  const SandiumStartupPoolTrace sandium_pool_trace(task, traits, task_source, token);\n'
                '#endif\n')
    else:
        inc = '#include <android/trace.h>\n\n'
        t = one(t, inc, inc + '#include "base/sequence_token.h"\n')
        t = one(t, TRACE, NEW_TRACE)
    return t.encode()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('src', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs = {}
    for path in SHA:
        f = args.src / path
        if f.is_symlink() or not f.is_file():
            raise ValueError(f"Missing exact source at {path}")
        outputs[f] = stage(path, f.read_bytes())
    if not args.check:
        for f, data in outputs.items():
            f.write_bytes(data)
    print('SANDIUM_STORAGE_SEQUENCE_OWNER_TRACE_READY=1',
          *(hashlib.sha256(data).hexdigest() for data in outputs.values()))
if __name__ == '__main__':
    main()
