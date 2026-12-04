"""Send the outgoing native scroll state before opening an Android web link."""
from hashlib import sha256
from pathlib import Path

LOADER = "third_party/blink/renderer/core/loader/frame_loader.cc"
DOCUMENT = "third_party/blink/renderer/core/dom/document.cc"
PINS = {
    LOADER: ("807443701d97316c5499af971e5e2c938eb0db87eb6cbdfbdac597bef8c7aed8", "5e95d2ac8ed1174769be871ee29d343d7beeaf49c71589872dcc6523034e704e"),
    DOCUMENT: ("0ccc0fe903c1752bfcad7586c2d6954c9a557b909152b3d58aeb1dd7599d4712", "fe96de955d0f9af50657ead353875a89b5af61d5431c5512ab1ed6c806e9cc7d"),
}

def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Back follow-up source anchor mismatch")
    return text.replace(before, after)

OUTGOING = """#if BUILDFLAG(IS_ANDROID)
  // A scrolled feed may be ineligible for BFCache. Ship its existing native
  // HistoryItem state before starting this user navigation, rather than relying
  // only on the delayed scroll-state IPC or final unload. This does not cache
  // response data, change author scroll policy, or add a new store.
  if (frame_->IsOutermostMainFrame() && frame_->View() && document_loader_ &&
      frame_load_type == WebFrameLoadType::kStandard && !is_form_submission &&
      request.GetNavigationPolicy() == kNavigationPolicyCurrentTab &&
      resource_request.HasUserGesture() && url.ProtocolIsInHttpFamily() &&
      frame_->GetDocument()->Url().ProtocolIsInHttpFamily() &&
      document_loader_->NavigationScrollAllowed() &&
      (!NeedsHistoryItemRestore(document_loader_->LoadType()) ||
       document_loader_->GetInitialScrollState().was_scrolled_by_user)) {
    HistoryItem* outgoing = document_loader_->GetHistoryItem();
    auto* viewport = frame_->View()->LayoutViewport();
    if (outgoing && viewport &&
        outgoing->ScrollRestorationType() !=
            mojom::blink::ScrollRestorationType::kManual) {
      const auto offset = viewport->GetScrollOffset();
      if (!offset.IsZero()) {
        const auto* saved = outgoing->GetViewState();
        const bool refreshed = !saved || saved->scroll_offset_ != offset;
        // Reuse the stock capture path only if needed. Otherwise preserve its
        // serialized anchor and merely flush any queued PageState update.
        if (refreshed)
          SaveScrollState();
        Client()->NotifyCurrentHistoryItemChanged();
        TRACE_EVENT_INSTANT("navigation", "RawS.BackScroll.OutgoingSync",
                            "refreshed_state", refreshed);
      }
    }
  }
#endif  // BUILDFLAG(IS_ANDROID)
"""

def loader(text):
    anchor = '''  Client()->BeginNavigation(
      resource_request, request.GetRequestorBaseURL(), request.GetFrameType(),'''
    text = replace_once(text, anchor, OUTGOING + "\n" + anchor)
    return replace_once(text, '''void FrameLoader::RestoreScrollPositionAndViewState() {
  if (!frame_->GetPage()''', '''void FrameLoader::RestoreScrollPositionAndViewState() {
#if BUILDFLAG(IS_ANDROID)
  // A missing native state never gets as far as the deferred restore path.
  const auto* back_loader = GetDocumentLoader();
  if (frame_->IsOutermostMainFrame() && back_loader &&
      back_loader->LoadType() == WebFrameLoadType::kBackForward &&
      frame_->GetDocument() &&
      frame_->GetDocument()->Url().ProtocolIsInHttpFamily()) {
    const auto* back_item = back_loader->GetHistoryItem();
    TRACE_EVENT_INSTANT("navigation", "RawS.BackScroll.CrossDocumentIntent",
                        "has_view_state", back_item && back_item->GetViewState(),
                        "scroll_allowed", back_loader->NavigationScrollAllowed());
    if (back_item && back_item->GetViewState()) {
      TRACE_EVENT_INSTANT("navigation", "RawS.BackScroll.DestinationState",
                          "saved_offset_nonzero",
                          !back_item->GetViewState()->scroll_offset_.IsZero(),
                          "manual",
                          back_item->ScrollRestorationType() ==
                              mojom::blink::ScrollRestorationType::kManual);
    }
  }
#endif  // BUILDFLAG(IS_ANDROID)
  if (!frame_->GetPage()''')

def document(text):
    text = replace_once(text, '''  auto* layout_scroller = View()->LayoutViewport();
  layout_scroller->ApplyPendingHistoryRestoreScrollOffset();''', '''  auto* layout_scroller = View()->LayoutViewport();
#if BUILDFLAG(IS_ANDROID)
  const bool trace_raws_native_apply = raws_history_request && saved_view_state;
#endif  // BUILDFLAG(IS_ANDROID)
  layout_scroller->ApplyPendingHistoryRestoreScrollOffset();''')
    return replace_once(text, '''  if (!raws_history_scroll_deadline_.is_null() &&
      raws_history_scroll_entry_ == history_item->ItemSequenceNumber()) {
    TRACE_EVENT_INSTANT("navigation", "RawS.BackScroll.AppliedAfterWait",''', '''  if (trace_raws_native_apply) {
    TRACE_EVENT_INSTANT("navigation", "RawS.BackScroll.NativeApply",
                        "position_matches_saved",
                        layout_scroller->GetScrollOffset() == scroll_offset,
                        "position_nonzero",
                        !layout_scroller->GetScrollOffset().IsZero());
  }
  if (!raws_history_scroll_deadline_.is_null() &&
      raws_history_scroll_entry_ == history_item->ItemSequenceNumber()) {
    TRACE_EVENT_INSTANT("navigation", "RawS.BackScroll.AppliedAfterWait",''')

def stage(src):
    src = Path(src).resolve()
    edits = {}
    for rel, transform in ((LOADER, loader), (DOCUMENT, document)):
        path = src / rel
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f"Unsafe Back follow-up source path: {rel}")
        original = path.read_bytes()
        pre, post = PINS[rel]
        if sha256(original).hexdigest() != pre:
            raise ValueError(f"Unexpected Back follow-up preimage: {rel}")
        result = transform(original.decode("utf-8")).encode("utf-8")
        if sha256(result).hexdigest() != post:
            raise ValueError(f"Unexpected Back follow-up postimage: {rel}")
        if rel == LOADER:
            # Repair the C++ binding only after verifying the exact reviewed
            # intermediate; the pinned Chromium API returns optional by ref.
            result = replace_once(
                result.decode("utf-8"),
                "        const auto* saved = outgoing->GetViewState();",
                "        const auto& saved = outgoing->GetViewState();",
            ).encode("utf-8")
        edits[path] = result
    for path, result in edits.items():
        path.write_bytes(result)
