#!/usr/bin/env python3
"""Android De-AMP: pass already decidable ordinary HTML on its original body pipe.

Apply after the pinned #1898 response and streaming stages. The fallback
interceptor, classifier actions, 75 ms deadline and URL/referrer restrictions
are unchanged. Exact source bytes are required.
"""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile

BLINK = Path("third_party/blink")
DEAMP = Path("chrome/browser/sandium_deamp")

REWRITES = {
    BLINK / "public/common/loader/url_loader_throttle.h": (
        (
            b'#include <string>\n',
            b'#include <cstddef>\n#include <cstdint>\n#include <string>\n',
        ),
        (
            b'#include "base/memory/raw_ptr.h"\n',
            b'#include "base/containers/span.h"\n#include "base/memory/raw_ptr.h"\n',
        ),
        (
            b'    // Replaces the URLLoader and URLLoaderClient endpoints held by the\n',
            b'''    // Copies available bytes without consuming the response body. Only
    // available synchronously within WillProcessResponse(), before response
    // interception or another throttle's deferral. No wait; 0 if unavailable.
    virtual size_t PeekResponseBodyPrefix(base::span<uint8_t> buffer) {
      return 0;
    }

    // Replaces the URLLoader and URLLoaderClient endpoints held by the
''',
        ),
    ),
    BLINK / "common/loader/throttling_url_loader.cc": (
        (
            b'  void InterceptResponse(\n',
            b'''  void PermitResponseBodyPeek(bool permitted) {
    permit_response_body_peek_ = permitted;
  }

  size_t PeekResponseBodyPrefix(base::span<uint8_t> buffer) override {
    if (!loader_ || !permit_response_body_peek_ || !loader_->body_ ||
        buffer.empty()) {
      return 0;
    }
    constexpr size_t kMaxPeekBytes = 4096;
    size_t bytes_read = 0;
    const auto result = loader_->body_->ReadData(
        MOJO_READ_DATA_FLAG_PEEK,
        buffer.first(std::min(buffer.size(), kMaxPeekBytes)), bytes_read);
    return result == MOJO_RESULT_OK ? bytes_read : 0;
  }

  void InterceptResponse(
''',
        ),
        (
            b'    loader_->InterceptResponse(std::move(new_loader),\n',
            b'    permit_response_body_peek_ = false;\n'
            b'    loader_->InterceptResponse(std::move(new_loader),\n',
        ),
        (
            b'  const raw_ptr<URLLoaderThrottle> throttle_;\n',
            b'  const raw_ptr<URLLoaderThrottle> throttle_;\n'
            b'  bool permit_response_body_peek_ = false;\n',
        ),
        (
            b'''      throttle->WillProcessResponse(response_url_, response_head.get(),
                                    &throttle_deferred);
      if (!weak_ptr) {
        return;
      }
''',
            b'''      entry.delegate->PermitResponseBodyPeek(!deferred);
      throttle->WillProcessResponse(response_url_, response_head.get(),
                                    &throttle_deferred);
      if (!weak_ptr) {
        return;
      }
      entry.delegate->PermitResponseBodyPeek(false);
''',
        ),
    ),
    DEAMP / "amp_head.h": (
        (
            b'  std::optional<std::string_view> canonical;\n',
            b'  std::optional<std::string_view> canonical;\n'
            b'  bool ordinary_html_opener = false;\n',
        ),
        (
            b'    unsigned amp = 0, rel_count = 0, href_count = 0;\n',
            b'    unsigned amp = 0, rel_count = 0, href_count = 0;\n'
            b'    bool saw_amp_attribute = false;\n',
        ),
        (
            '      if ((Is(key, "amp") || key == "⚡") &&\n'.encode(),
            '''      const bool is_amp_attribute = Is(key, "amp") || key == "⚡";
      saw_amp_attribute |= is_amp_attribute;
      if (is_amp_attribute &&
'''.encode(),
        ),
        (
            b'      if (amp != 1 || i > kMarkerLimit) return finish();\n',
            b'''      if (amp != 1 || i > kMarkerLimit) {
        // Only a fully parsed opener without any AMP-shaped attribute is a
        // definitive negative for every extension of this byte prefix.
        out.ordinary_html_opener = !saw_amp_attribute && i <= kMarkerLimit;
        return finish();
      }
''',
        ),
    ),
    DEAMP / "body_sniffer_url_loader.h": (
        (
            b'#include "base/memory/scoped_refptr.h"\n',
            b'#include "base/containers/span.h"\n'
            b'#include "base/functional/function_ref.h"\n'
            b'#include "base/memory/scoped_refptr.h"\n',
        ),
        (
            b'                             bool* defer) = 0;\n\n  // Called before sending the content to the consumer.\n  virtual void OnBeforeSending() = 0;\n',
            b'''                             bool* defer) = 0;

  // Opt in only when the body prefix conclusively requires no interception
  // or other handler callbacks. The synchronous copier never consumes bytes.
  using PeekBodyPrefix = base::FunctionRef<size_t(base::span<uint8_t>)>;
  virtual bool CanSkipWithAvailableBodyPrefix(PeekBodyPrefix peek) const {
    return false;
  }

  // Called before sending the content to the consumer.
  virtual void OnBeforeSending() = 0;
''',
        ),
    ),
    DEAMP / "handler.h": (
        (
            b'  void OnBeforeSending() override {}\n',
            b'  bool CanSkipWithAvailableBodyPrefix(PeekBodyPrefix peek) const override;\n'
            b'  void OnBeforeSending() override {}\n',
        ),
    ),
    DEAMP / "handler.cc": (
        (
            b'#include <algorithm>\n',
            b'#include <algorithm>\n#include <array>\n',
        ),
        (
            b'#include "base/strings/string_util.h"\n',
            b'#include "base/strings/string_util.h"\n'
            b'#include "base/strings/string_view_util.h"\n',
        ),
        (
            b'Handler::Action Handler::OnBodyUpdated(const std::string& body, bool complete) {\n',
            b'''bool Handler::CanSkipWithAvailableBodyPrefix(PeekBodyPrefix peek) const {
  std::array<uint8_t, kMarkerLimit> buffer;
  const size_t length = peek(buffer);
  const bool original_pipe =
      length > 0 && length <= buffer.size() &&
      ScanHead(base::as_string_view(base::span(buffer).first(length)))
          .ordinary_html_opener;
  TRACE_EVENT_INSTANT("navigation", "SandiumDeAmp.PeekPrefixDecision",
                      "bytes", length, "original_pipe", original_pipe);
  return original_pipe;
}

Handler::Action Handler::OnBodyUpdated(const std::string& body, bool complete) {
''',
        ),
    ),
    DEAMP / "body_sniffer_throttle.cc": (
        (
            b'''    } else {
      *defer = *defer || d;
      handler->UpdateResponseHead(response_head);
''',
            b'''    } else if (!producer_ && body_handlers_.size() == 1u &&
               handler->CanSkipWithAvailableBodyPrefix(
                   [this](base::span<uint8_t> out) {
                     return delegate_->PeekResponseBodyPrefix(out);
                   })) {
      // No bytes were consumed. Keep the stock loader, client and body pipe.
      handler.reset();
    } else {
      *defer = *defer || d;
      handler->UpdateResponseHead(response_head);
''',
        ),
    ),
}

PINS = {'chrome/browser/sandium_deamp/amp_head.h': ('c20601bd2feeffd7ee759c6087ec166906518eb5e56992aa5c04afab90957199',
                                             'd2774a0ac98e71e85688c316c94a36c5388306549cc1223f3c14ea859c8b4b67'),
 'chrome/browser/sandium_deamp/body_sniffer_throttle.cc': ('7d5c6e9be1ce0c26e9c8c6ed64f69c62a1511f5893a72d6af369269188a1d832',
                                                           '2846561be052dc93d49c436d00cbb2b7a8062fde152284846a933d239cf86d64'),
 'chrome/browser/sandium_deamp/body_sniffer_url_loader.h': ('aed5586b6db4c3f2f2883de4c7b4349879111a4a6d2e433a3788ba2520a78ed0',
                                                            '20bcd2ea7739be3bf91eb4542805fc4ef02c2e3dcd664e78199a64ab8df1d3f9'),
 'chrome/browser/sandium_deamp/handler.cc': ('a93dc84957863ec81f16ebd9003394f8e3605cc9468cb6a1bfa129414444c939',
                                             'eb99aca63866a09f20b1c8e498853ee36f4fb1f74a8847f4e2553a6c6e90410b'),
 'chrome/browser/sandium_deamp/handler.h': ('fffd19e6b25881a7307216e03f5a74dcce8c8b9e7f2558d5cdfc544204c60b89',
                                            '010d7a4a52cb583c44ca85813ad811a7515f11bf8057ffeb814c71574a9e1471'),
 'third_party/blink/common/loader/throttling_url_loader.cc': ('b70c866bed068fd3c275b499da0550145a99e1576b7266f59c74e0f5d07f95b4',
                                                              'f5cb2775d8d15d56ed1acad8a264cbd2254149fafdd11aab5b62d44443079ed3'),
 'third_party/blink/public/common/loader/url_loader_throttle.h': ('3b13e3b7f8661c858f43e5a05189ed8b94f75e60478f3803ebe6fc904daba435',
                                                                  'd7962cfc223e67d1b55b4477e65abb5ea6395042f45ec5121c5cfe71ab7f6555')}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rewrite(raw, edits):
    updated = raw
    for old, new in edits:
        if updated.count(old) != 1:
            raise ValueError(f"Expected a single patch anchor: {old!r}")
        updated = updated.replace(old, new, 1)
    reverse = updated
    for old, new in reversed(edits):
        if reverse.count(new) != 1:
            raise ValueError(f"Expected a single reverse patch anchor: {new!r}")
        reverse = reverse.replace(new, old, 1)
    if reverse != raw:
        raise ValueError("Exact reverse verification failed")
    return updated


def stage(root, check=False):
    if set(PINS) != {path.as_posix() for path in REWRITES}:
        raise ValueError("Incomplete exact-source pin manifest")
    changes = []
    for rel, edits in REWRITES.items():
        p = root / rel
        if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Wrong checkout path: {rel}")
        before, after = PINS[rel.as_posix()]
        raw = p.read_bytes()
        if sha(raw) != before:
            raise ValueError(f"Unexpected source SHA-256: {rel} {sha(raw)}")
        updated = rewrite(raw, edits)
        if sha(updated) != after:
            raise ValueError(f"Unexpected result SHA-256: {rel} {sha(updated)}")
        changes.append((p, raw, updated))
    if not check:
        staged = []
        try:
            for p, raw, updated in changes:
                with tempfile.NamedTemporaryFile(
                        dir=p.parent, prefix=".sandium-ordinary-html-", delete=False) as dest:
                    staged.append((p, Path(dest.name), raw))
                    dest.write(updated)
                os.chmod(staged[-1][1], p.stat().st_mode & 0o777)
            if any(p.read_bytes() != raw for p, _, raw in staged):
                raise ValueError("Checkout changed during staging")
            for p, temp, _ in staged:
                temp.replace(p)
        finally:
            for _, temp, _ in staged:
                temp.unlink(missing_ok=True)
    print(f"SANDIUM_DEAMP_ORDINARY_HTML_ORIGINAL_PIPE_STAGED files={len(changes)} check={check}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    stage(args.root, args.check)
