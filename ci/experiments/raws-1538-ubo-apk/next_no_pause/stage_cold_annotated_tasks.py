#!/usr/bin/env python3
"""Lab-only Android startup task diagnostics. Does not alter task scheduling."""
from pathlib import Path
import argparse
import hashlib

SOURCE = Path("base/task/common/task_annotator.cc")
INCLUDES = """#include "build/build_config.h"

#if BUILDFLAG(IS_ANDROID)
#include <android/trace.h>
#include <unistd.h>

#include "base/command_line.h"
#endif

"""
HELPER = """#if BUILDFLAG(IS_ANDROID)
namespace {
// Deliberately independent of the older message-pump marker quota.
// Logs are only emitted for a bounded set of slow annotated tasks while traced.
class ScopedSandiumColdAnnotatedTask {
 public:
  explicit ScopedSandiumColdAnnotatedTask(const base::Location& posted_from) {
    static thread_local bool expired = false;
    if (expired || logs_remaining_ == 0 || !ATrace_isEnabled() || gettid() != getpid())
      return;
    if (!base::CommandLine::InitializedForCurrentProcess() ||
        base::CommandLine::ForCurrentProcess()->HasSwitch("type")) {
      return;
    }
    const auto now = base::TimeTicks::Now();
    static thread_local const auto first_traced_task = now;
    if (now - first_traced_task >= base::Milliseconds(1800)) {
      expired = true;
      return;
    }
    started_ = now;
    // Keep only a static source basename, not a build path or any task payload.
    if (const char* file = posted_from.file_name()) {
      const std::string_view path(file);
      const auto slash = path.find_last_of("/\\\\");
      file_ = slash == std::string_view::npos ? path : path.substr(slash + 1);
    }
    line_ = posted_from.line_number();
  }
  ScopedSandiumColdAnnotatedTask(const ScopedSandiumColdAnnotatedTask&) = delete;
  ScopedSandiumColdAnnotatedTask& operator=(const ScopedSandiumColdAnnotatedTask&) = delete;

  ~ScopedSandiumColdAnnotatedTask() {
    if (started_.is_null() || logs_remaining_ == 0)
      return;
    const auto duration = base::TimeTicks::Now() - started_;
    if (duration < base::Milliseconds(4))
      return;
    --logs_remaining_;
    LOG(WARNING) << "SandiumNativeSlowTask elapsed_us=" << duration.InMicroseconds()
                 << " source=" << file_ << ':' << line_;
  }

 private:
  inline static thread_local unsigned logs_remaining_ = 48;
  base::TimeTicks started_;
  std::string_view file_ = "unknown";
  int line_ = 0;
};
}  // namespace
#endif  // BUILDFLAG(IS_ANDROID)

"""
CALL = """#if BUILDFLAG(IS_ANDROID)
    const ScopedSandiumColdAnnotatedTask sandium_trace(pending_task.posted_from);
#endif
"""
def replace_one(s: str, a: str, b: str) -> str:
    if s.count(a) != 1:
        raise ValueError(f"Expected one exact startup trace anchor: {a!r}")
    return s.replace(a, b, 1)
def patch(src: str) -> str:
    include = '#include "base/task/common/task_annotator.h"\n\n'
    run = 'void TaskAnnotator::RunTaskImpl(PendingTask& pending_task) {\n'
    task = '    std::move(pending_task.task).Run();\n'
    if "SandiumNativeSlowTask" in src:
        raise ValueError("Refusing to restage startup trace")
    result = replace_one(src, include, include + INCLUDES)
    result = replace_one(result, run, HELPER + run)
    result = replace_one(result, task, CALL + task)
    if result.replace(INCLUDES, "", 1).replace(HELPER, "", 1).replace(CALL, "", 1) != src:
        raise ValueError("Non-instrumentation change")
    return result
def main():
    p = argparse.ArgumentParser()
    p.add_argument("--expected-source-sha256", default="bf44b4514e741fe48cd9e79f43f24b7aa09bf5c2e691122348a9a82f2f4b1862")
    p.add_argument("root", type=Path)
    args = p.parse_args()
    f=args.root / SOURCE
    before=f.read_bytes()
    if hashlib.sha256(before).hexdigest() != args.expected_source_sha256:
        raise SystemExit("Exact pinned task annotator preimage mismatch")
    after=patch(before.decode("utf-8")).encode("utf-8")
    f.write_bytes(after)
    print("SANDIUM_ANNOTATED_COLD_TASK_TRACE_READY=1", hashlib.sha256(after).hexdigest())
if __name__ == "__main__":
    main()
