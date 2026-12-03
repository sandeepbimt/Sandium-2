"""One bounded Android history restore grace period for late-rendered feeds."""

from hashlib import sha256
from pathlib import Path

DOCUMENT = "third_party/blink/renderer/core/dom/document.cc"
HEADER = "third_party/blink/renderer/core/dom/document.h"
LOADER = "third_party/blink/renderer/core/loader/frame_loader.cc"
LOADER_HEADER = "third_party/blink/renderer/core/loader/document_loader.h"
SCROLLER = "third_party/blink/renderer/core/paint/paint_layer_scrollable_area.h"


# Exact live inputs after production recipe, desktop Android, both ordered UI
# patch manifests and #1658's later stagers. Three are recipe postimages; the
# remaining two are unchanged 52bdd217 Chromium source.
PINS = {
    DOCUMENT: (
        "7a308bf5e408f5b66887b6fcc9bdd2ac2f0b738f9bf0d4dc6ef251ae5d1a115c",
        "6e38d7e5df95ec3867cc4a879c48be9779e95394c83b8cc95d46e05cdbe69c4b",
    ),
    HEADER: (
        "4a8f978796d4d08f74e24d74f85f2489eae19c3b0ebdc23e4fcba6e523eb1d88",
        "260e2b1af6917b1ce7138bc20628cdc80ee815ce2faebdae9e238bd3a0ed9ec6",
    ),
    SCROLLER: (
        "d531a167b825ec42396f973cccf88fc3f5b04db504e5a2cec294b58b2f2a2e6d",
        "378394577073d708cd23e3d628db51f9834c31cd7aa9d572254aa49b035d3f07",
    ),
    LOADER: (
        "e754122e748f7bd3dfcfb2325890097bdc801e343e43daab15e5ae667ca43712",
        "807443701d97316c5499af971e5e2c938eb0db87eb6cbdfbdac597bef8c7aed8",
    ),
    LOADER_HEADER: (
        "de5a018b8a3122164bb51f8c1b428fc7075eccf865438035a1027d2600e2cd0d",
        "60210b9a1e6bb040295aed363055575ca6fe460614e7ab2e3bb5e77ac6bbeeaf",
    ),
}


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Back scroll recovery source anchor mismatch: {old[:120]!r}')
    return text.replace(old, new)


def transform_doc(text):
    r = replace_once
    if '#include "third_party/blink/renderer/core/loader/history_item.h"' not in text:
        text = r(
            text,
            '#include "third_party/blink/renderer/core/loader/frame_loader.h"',
            '#include "third_party/blink/renderer/core/loader/frame_loader.h"\n'
            '#include "third_party/blink/renderer/core/loader/history_item.h"',
        )
    text = r(text, 'void Document::ApplyScrollRestorationLogic() {', r'''
#if BUILDFLAG(IS_ANDROID)
namespace {

// Native anchors may be compound selectors. Only a simple, unique element ID
// is evidence that a specific missing/repositioned feed item is still pending.
String RawSSimpleHistoryAnchorId(const String& selector) {
  if (selector.length() < 2 || selector.length() > 128 || selector[0] != '#')
    return String();
  for (unsigned i = 1; i < selector.length(); ++i) {
    const UChar c = selector[i];
    if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
          (c >= '0' && c <= '9') || c == '_' || c == '-')) {
      return String();
    }
  }
  return selector.Substring(1);
}

constexpr base::TimeDelta kRawSBackScrollGrace = base::Milliseconds(450);

}  // namespace

void Document::RawSFinishDeferredHistoryScroll(int64_t item_sequence) {
  auto* frame = GetFrame();
  auto* loader = frame ? frame->Loader().GetDocumentLoader() : nullptr;
  auto* item = loader ? loader->GetHistoryItem() : nullptr;
  if (!IsActive() || !IsPageVisible() || !View() || !item ||
      item->ItemSequenceNumber() != item_sequence ||
      loader->GetInitialScrollState().raws_history_restore_item != item_sequence ||
      loader->GetInitialScrollState().was_scrolled_by_user ||
      !View()->GetScrollableArea()->HasPendingHistoryRestoreScrollOffset()) {
    return;
  }
  // A quiet page may not trigger another frame on its own. Schedule the
  // existing Blink restore path once, no timers or scrolling from page JS.
  View()->ScheduleAnimation();
}
#endif  // BUILDFLAG(IS_ANDROID)

void Document::ApplyScrollRestorationLogic() {'''.lstrip('\n'))
    text = r(
        text,
        """  if (!history_item || !history_item->GetViewState())
    return;""",
        """  if (!history_item || !history_item->GetViewState()) {
#if BUILDFLAG(IS_ANDROID)
    if (frame->IsOutermostMainFrame() && Url().ProtocolIsInHttpFamily() &&
        document_loader->GetInitialScrollState().raws_history_restore_item) {
      TRACE_EVENT_INSTANT("navigation", "RawS.BackScroll.MissingViewState");
    }
#endif  // BUILDFLAG(IS_ANDROID)
    return;
  }""",
    )
    text = r(
        text,
        "  auto& scroll_offset = history_item->GetViewState()->scroll_offset_;",
        """#if BUILDFLAG(IS_ANDROID)
  auto* layout_viewport = View()->LayoutViewport();
  const bool raws_history_request =
      frame->IsOutermostMainFrame() && Url().ProtocolIsInHttpFamily() &&
      document_loader->NavigationScrollAllowed() && layout_viewport &&
      document_loader->GetInitialScrollState().raws_history_restore_item &&
      document_loader->GetInitialScrollState().raws_history_restore_item ==
          history_item->ItemSequenceNumber() &&
      !document_loader->GetInitialScrollState().did_restore_from_history;
  const auto* saved_view_state =
      raws_history_request ? layout_viewport->RawSPendingHistoryScrollViewState()
                           : nullptr;
  // Scripts can update the live history item's state before the first restore.
  // Use the immutable native pending copy for this navigation, not that edit.
  const auto& restore_state =
      saved_view_state ? *saved_view_state : *history_item->GetViewState();
#else
  const auto& restore_state = *history_item->GetViewState();
#endif  // BUILDFLAG(IS_ANDROID)
  const auto scroll_offset = restore_state.scroll_offset_;""",
    )
    text = r(text, '''  bool can_restore_without_annoying_user =
      !document_loader->GetInitialScrollState().was_scrolled_by_user &&''', '''#if BUILDFLAG(IS_ANDROID)
  if (raws_history_request && saved_view_state && !scroll_offset.IsZero()) {
    const int64_t sequence = history_item->ItemSequenceNumber();
    const bool prior_grace_for_entry =
        !raws_history_scroll_deadline_.is_null() &&
        raws_history_scroll_entry_ == sequence;
    if (prior_grace_for_entry && !should_restore_scroll) {
      // The returning document may have elected manual scrolling after the
      // original native request was queued. Discard only our delayed position.
      layout_viewport->RawSDiscardPendingHistoryScrollOffset();
      auto* root_scroller = View()->GetScrollableArea();
      if (root_scroller != layout_viewport) {
        root_scroller->SetPendingHistoryRestoreScrollOffset(
            *history_item->GetViewState(), false,
            mojom::blink::ScrollBehavior::kAuto);
        root_scroller->ApplyPendingHistoryRestoreScrollOffset();
      }
      return;
    }

    if (should_restore_scroll && IsPageVisible() &&
        !document_loader->GetInitialScrollState().was_scrolled_by_user) {
      const String selector = restore_state.scroll_anchor_data_.selector_;
      const String anchor_id = RawSSimpleHistoryAnchorId(selector);
      const AtomicString id(anchor_id);
      const bool ambiguous = !anchor_id.IsEmpty() &&
                             ContainsMultipleElementsWithId(id);
      Element* anchor = !anchor_id.IsEmpty() && !ambiguous
                            ? getElementById(id)
                            : nullptr;
      const bool expect_late_anchor =
          !anchor_id.IsEmpty() && !ambiguous &&
          (!anchor || !anchor->GetLayoutObject());
      // Blink waits while loading when the native pixel target cannot fit.
      // Do not start our budget until that native wait would fall back, or
      // until it could consume a pixel offset before a known ID is available.
      const bool would_consume_position =
          can_restore_without_clamping || !frame->IsLoading();
      if (would_consume_position &&
          (!can_restore_without_clamping || expect_late_anchor)) {
        const base::TimeTicks now = base::TimeTicks::Now();
        if (raws_history_scroll_deadline_.is_null()) {
          raws_history_scroll_entry_ = sequence;
          raws_history_scroll_deadline_ = now + kRawSBackScrollGrace;
          GetTaskRunner(TaskType::kInternalLoading)->PostDelayedTask(
              FROM_HERE,
              BindOnce(&Document::RawSFinishDeferredHistoryScroll,
                       WrapWeakPersistent(this), sequence),
              kRawSBackScrollGrace);
          TRACE_EVENT_INSTANT("navigation", "RawS.BackScroll.WaitForLayout",
                              "pixel_clamped", !can_restore_without_clamping,
                              "missing_stable_id", expect_late_anchor);
        }
        if (raws_history_scroll_entry_ == sequence &&
            now < raws_history_scroll_deadline_) {
          return;
        }
      }
      if (ambiguous &&
          (can_restore_without_clamping || !frame->IsLoading())) {
        // Never let a duplicate ID select a different feed card. Keep the
        // native pixel fallback and leave navigation/zoom state untouched.
        auto state = restore_state;
        state.scroll_anchor_data_ = ScrollAnchorData(WebString(),
                                                    gfx::PointF(), 0);
        layout_viewport->SetPendingHistoryRestoreScrollOffset(
            state, true, mojom::blink::ScrollBehavior::kAuto);
      }
    }
  }
#endif  // BUILDFLAG(IS_ANDROID)

  bool can_restore_without_annoying_user =
      !document_loader->GetInitialScrollState().was_scrolled_by_user &&''')
    return r(text,
             '''  document_loader->GetInitialScrollState().did_restore_from_history = true;
}''',
             '''  document_loader->GetInitialScrollState().did_restore_from_history = true;
#if BUILDFLAG(IS_ANDROID)
  if (!raws_history_scroll_deadline_.is_null() &&
      raws_history_scroll_entry_ == history_item->ItemSequenceNumber()) {
    TRACE_EVENT_INSTANT("navigation", "RawS.BackScroll.AppliedAfterWait",
                        "pixel_target_matched",
                        layout_scroller->GetScrollOffset() == scroll_offset);
  }
#endif  // BUILDFLAG(IS_ANDROID)
}''')


def transform_header(text):
    return replace_once(text, '  bool applying_scroll_restoration_logic_ = false;',
                        '''  bool applying_scroll_restoration_logic_ = false;
#if BUILDFLAG(IS_ANDROID)
  // Only one extension to native restoration per document. Identity is the
  // existing session-history item, never a URL, and nothing new is persisted.
  void RawSFinishDeferredHistoryScroll(int64_t item_sequence);
  base::TimeTicks raws_history_scroll_deadline_;
  int64_t raws_history_scroll_entry_ = 0;
#endif''')


def transform_scroller_header(text):
    if '#include "build/build_config.h"' not in text:
        text = replace_once(
            text,
            '#include "base/task/single_thread_task_runner.h"',
            '#include "base/task/single_thread_task_runner.h"\n'
            '#include "build/build_config.h"',
        )
    return replace_once(text, '  void ApplyPendingHistoryRestoreScrollOffset() override;',
                        '''  void ApplyPendingHistoryRestoreScrollOffset() override;

#if BUILDFLAG(IS_ANDROID)
  void RawSDiscardPendingHistoryScrollOffset() { pending_view_state_.reset(); }
  const HistoryItem::ViewState* RawSPendingHistoryScrollViewState() const {
    return pending_view_state_ ? &pending_view_state_->state : nullptr;
  }
#endif''')

def transform_loader(text):
    if '#include "build/build_config.h"' not in text:
        text = replace_once(
            text,
            '#include "base/unguessable_token.h"',
            '#include "base/unguessable_token.h"\n'
            '#include "build/build_config.h"',
        )
    return replace_once(
        text,
        """  // For cross-document navigations (which take this path) the animation is
  // suppressed by default.
  RestoreScrollPositionAndViewState(""",
        """  // For cross-document navigations (which take this path) the animation is
  // suppressed by default.
#if BUILDFLAG(IS_ANDROID)
  // The frame loader resets LoadType to kStandard when loading completes,
  // before the renderer consumes the pending position. Capture the existing
  // history identity here while the cross-document intent is authoritative.
  if (frame_->IsOutermostMainFrame() &&
      GetDocumentLoader()->LoadType() == WebFrameLoadType::kBackForward) {
    GetDocumentLoader()->GetInitialScrollState().raws_history_restore_item =
        GetDocumentLoader()->GetHistoryItem()->ItemSequenceNumber();
  }
#endif  // BUILDFLAG(IS_ANDROID)
  RestoreScrollPositionAndViewState(""",
    )


def transform_loader_header(text):
    if '#include "build/build_config.h"' not in text:
        text = replace_once(
            text,
            '#include "base/uuid.h"',
            '#include "base/uuid.h"\n'
            '#include "build/build_config.h"',
        )
    return replace_once(
        text,
        """    bool did_restore_from_history;
  };""",
        """    bool did_restore_from_history;
#if BUILDFLAG(IS_ANDROID)
    int64_t raws_history_restore_item = 0;
#endif  // BUILDFLAG(IS_ANDROID)
  };""",
    )


def stage(src):
    src = Path(src).resolve()
    edits = {}
    for rel, transform in (
        (DOCUMENT, transform_doc),
        (HEADER, transform_header),
        (SCROLLER, transform_scroller_header),
        (LOADER, transform_loader),
        (LOADER_HEADER, transform_loader_header),
    ):
        path = src / rel
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f'Unsafe Back scroll recovery path: {rel}')
        old = path.read_bytes()
        old_pin, new_pin = PINS[rel]
        if sha256(old).hexdigest() != old_pin:
            raise ValueError(f'Back scroll recovery unexpected preimage: {rel}')
        data = transform(old.decode('utf-8')).encode('utf-8')
        if sha256(data).hexdigest() != new_pin:
            raise ValueError(f'Back scroll recovery unexpected postimage: {rel}')
        edits[path] = data
    for path, data in edits.items():
        path.write_bytes(data)
