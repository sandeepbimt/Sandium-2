#!/usr/bin/env python3
"""Reuse the Brave-derived loader's two-phase read for the AMP prefix."""
import hashlib
from pathlib import Path
import sys

PATH = Path("chrome/browser/sandium_deamp/body_sniffer_url_loader.cc")
PRE = "c117c5d108b733f91de00a3dfc93afda5b368f0ebffdb8b3f9e2bac11cf547a3"
INCLUDE = '#include "base/notreached.h"\n'
OLD = """  size_t start_size = buffered_body_.size();
  size_t read_bytes = kReadBufferSize;
  buffered_body_.resize(start_size + read_bytes);
  MojoResult result = body_consumer_handle_->ReadData(
      MOJO_READ_DATA_FLAG_NONE,
      base::as_writable_byte_span(buffered_body_)
          .subspan(start_size, read_bytes),
      read_bytes);
  switch (result) {
    case MOJO_RESULT_OK:
      buffered_body_.resize(start_size + read_bytes);
      break;
    case MOJO_RESULT_FAILED_PRECONDITION:
      buffered_body_.resize(start_size);
      break;
    case MOJO_RESULT_SHOULD_WAIT:
      buffered_body_.resize(start_size);
      body_consumer_watcher_.ArmOrNotify();
      return;
    default:
      NOTREACHED();
  }"""
NEW = """  // Use the same two-phase input-pipe read as the forwarding path. Append
  // only bytes actually available, not a freshly zero-filled 64 KiB tail.
  base::span<const uint8_t> available;
  const MojoResult result = body_consumer_handle_->BeginReadData(
      MOJO_BEGIN_READ_DATA_FLAG_NONE, available);
  switch (result) {
    case MOJO_RESULT_OK: {
      const auto prefix = available.first(
          std::min(available.size(), static_cast<size_t>(kReadBufferSize)));
      buffered_body_.append(base::as_string_view(prefix));
      CHECK_EQ(body_consumer_handle_->EndReadData(prefix.size()), MOJO_RESULT_OK);
      break;
    }
    case MOJO_RESULT_FAILED_PRECONDITION:
      break;
    case MOJO_RESULT_SHOULD_WAIT:
      body_consumer_watcher_.ArmOrNotify();
      return;
    default:
      NOTREACHED();
  }"""


def main(root):
    target = root / PATH
    raw = target.read_bytes()
    if target.is_symlink() or hashlib.sha256(raw).hexdigest() != PRE:
        raise ValueError("Unexpected Brave-derived loader preimage")
    source = raw.decode()
    if any(source.count(a) != 1 for a in (OLD, INCLUDE, "#include <optional>\n")):
        raise ValueError("Expected exactly one prefix reader and include anchor")
    after = source.replace(OLD, NEW, 1)
    after = after.replace(INCLUDE, INCLUDE + '#include "base/strings/string_view_util.h"\n', 1)
    after = after.replace("#include <optional>\n", "#include <algorithm>\n#include <optional>\n", 1)
    target.write_bytes(after.encode())
    print("SANDIUM_BRAVE_PREFIX_READ_STAGED", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
