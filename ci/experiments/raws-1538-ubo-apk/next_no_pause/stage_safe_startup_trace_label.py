"""Replace the bounded #1761 trace label format with a terminated string."""
from pathlib import Path
import hashlib
import sys
import tempfile
import os

SOURCE = Path("base/task/common/task_annotator.cc")
VERIFIED = "3c7da7a51c0c2b693167c11665a5fc914e0c268163ce6f1d7b5f97756a4168ec"
INCLUDE_BEFORE = "#include <android/trace.h>\n#include <cstdio>\n"
INCLUDE_AFTER = (
    '#include <android/trace.h>\n#include <string>\n'
    '#include "base/strings/string_number_conversions.h"\n'
)
LABEL_BEFORE = """      char label[112];
      const int n = std::snprintf(label, sizeof(label), "SandiumColdTask.%.*s:%d",
                                  static_cast<int>(file_.size() < 72 ? file_.size() : 72),
                                  file_.data(), line_);
      if (n > 0 && static_cast<size_t>(n) < sizeof(label)) {
        --spans_remaining_;
        ATrace_beginSection(label);
        span_ = true;
      }
"""
LABEL_AFTER = """      std::string label("SandiumColdTask.");
      label.reserve(112);
      label.append(file_.substr(0, 72));
      label.push_back(':');
      label.append(base::NumberToString(line_));
      --spans_remaining_;
      ATrace_beginSection(label.c_str());
      span_ = true;
"""

def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Expected the exact reviewed trace label anchor")
    return text.replace(old, new, 1)

def stage(root):
    source = root / SOURCE
    data = source.read_bytes() if source.is_file() and not source.is_symlink() else b""
    if hashlib.sha256(data).hexdigest() != VERIFIED:
        raise ValueError("Unexpected #1761 task annotator source")
    before = data.decode("utf-8")
    result = once(once(before, INCLUDE_BEFORE, INCLUDE_AFTER), LABEL_BEFORE, LABEL_AFTER)
    if once(once(result, LABEL_AFTER, LABEL_BEFORE), INCLUDE_AFTER, INCLUDE_BEFORE) != before:
        raise ValueError("Trace label correction is not exactly reversible")
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(dir=source.parent, prefix=".trace-label-", delete=False) as f:
            temp_name = f.name
            f.write(result.encode("utf-8"))
        os.chmod(temp_name, source.stat().st_mode & 0o777)
        if source.read_bytes() != data:
            raise ValueError("Task annotator changed during trace staging")
        os.replace(temp_name, source)
        temp_name = None
    finally:
        if temp_name is not None:
            Path(temp_name).unlink(missing_ok=True)
    print("SANDIUM_SAFE_STARTUP_TRACE_LABEL_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
