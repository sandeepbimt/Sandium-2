"""Set the Android profile default without overwriting saved webpage text choices."""
from pathlib import Path
import sys

BROWSER_CLIENT = Path("chrome/browser/chrome_content_browser_client.cc")
ANCHOR = "  registry->RegisterIntegerPref(kRawSPageTextPolicy, 100);"
REPLACEMENT = """  // Low byte: text size percent. Bit 8: justify article text.
  registry->RegisterIntegerPref(kRawSPageTextPolicy, 90 | (1 << 8));"""


def verify_first_layout_path(root):
    def source(path):
        return (root / path).read_text()

    def order(text, *anchors):
        cursor = 0
        for anchor in anchors:
            index = text.find(anchor, cursor)
            if index < 0:
                raise ValueError(f"Missing pre-layout webpage text anchor: {anchor}")
            cursor = index + len(anchor)

    order(source("content/browser/renderer_host/navigation_request.cc"),
          "// Capture on the canonical request before making the send clone.",
          "GetRawSPageTextPolicyForNavigation(",
          "auto commit_params = commit_params_.Clone();")
    order(source("content/renderer/render_frame_impl.cc"),
          "navigation_params->raws_page_text_policy = commit_params.raws_page_text_policy;")
    order(source("third_party/blink/renderer/core/loader/frame_loader.cc"),
          "void FrameLoader::CommitNavigation(",
          "SetRawSPageTextPolicyForCommit(navigation_params->raws_page_text_policy)",
          "MakeGarbageCollected<DocumentLoader>")
    order(source("third_party/blink/renderer/core/dom/document.cc"),
          "void Document::Initialize()",
          "settings->RawSPageTextScalePercent()",
          "text-align:justify !important;",
          'InjectSheet(AtomicString("raws-page-text-v1"), sheet,',
          "GetStyleResolver().StyleForViewport()")


def stage(root):
    path = root / BROWSER_CLIENT
    if path.is_symlink():
        raise ValueError("Unexpected symlink for ChromeContentBrowserClient")
    source = path.read_text()
    if (source.count(ANCHOR) != 1 or
            source.count('"sandium.page_text.policy_v2"') != 1 or
            source.count("prefs->GetInteger(kRawSPageTextPolicy)") != 1):
        raise ValueError("Unexpected existing Android webpage text preference wiring")
    verify_first_layout_path(root)
    path.write_text(source.replace(ANCHOR, REPLACEMENT, 1))
    print("SANDIUM_WEBPAGE_TEXT_DEFAULTS_STAGED", flush=True)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
