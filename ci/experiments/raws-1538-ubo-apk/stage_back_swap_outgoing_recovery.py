"""Flush a fresh outgoing Android history viewport before a renderer is deleted."""
from hashlib import sha256
from pathlib import Path

FILE = "third_party/blink/renderer/core/loader/frame_loader.cc"
PRE = "49022d43f3e948a7935d26e76ed1e63bc06792c603bd372438a0a4822a863111"
POST = "60ecd3b54664e43a3d59c6dbf883531a5fb654beaf0e562c1b4ef73094113be5"

OLD = """  FrameNavigationDisabler navigation_disabler(*frame_);
  SaveScrollState();

  if (SVGImage::IsInSVGImage(frame_->GetDocument()))"""
NEW = """  FrameNavigationDisabler navigation_disabler(*frame_);
#if BUILDFLAG(IS_ANDROID)
  // RenderFrameImpl::Unload sends the previous serialized state before its
  // Blink frame swap starts. SaveScrollState below can recover a position
  // after that send, but its normal delayed IPC cannot outlive the frame.
  // Recover only a missing automatic position on real document-to-document
  // departures after a user scroll. Never replace an earlier nonzero sample
  // with a transient position from a page which is leaving.
  const auto* raws_outgoing =
      document_loader_ ? document_loader_->GetHistoryItem() : nullptr;
  const bool raws_recover_outgoing_viewport =
      will_commit_new_document_in_this_frame &&
      frame_->IsOutermostMainFrame() && frame_->View() && raws_outgoing &&
      frame_->GetDocument()->Url().ProtocolIsInHttpFamily() &&
      document_loader_->NavigationScrollAllowed() &&
      document_loader_->GetInitialScrollState().was_scrolled_by_user &&
      raws_outgoing->ScrollRestorationType() !=
          mojom::blink::ScrollRestorationType::kManual &&
      (!raws_outgoing->GetViewState() ||
       raws_outgoing->GetViewState()->scroll_offset_.IsZero());
#endif  // BUILDFLAG(IS_ANDROID)
  SaveScrollState();
#if BUILDFLAG(IS_ANDROID)
  if (raws_recover_outgoing_viewport && Client() &&
      raws_outgoing == document_loader_->GetHistoryItem() &&
      raws_outgoing->GetViewState() &&
      !raws_outgoing->GetViewState()->scroll_offset_.IsZero()) {
    Client()->NotifyCurrentHistoryItemChanged();
    TRACE_EVENT_INSTANT("navigation", "RawS.BackScroll.OutgoingSwapRecovery");
  }
#endif  // BUILDFLAG(IS_ANDROID)

  if (SVGImage::IsInSVGImage(frame_->GetDocument()))"""


def transform(source):
    if source.count(OLD) != 1:
        raise ValueError("Unexpected outgoing frame swap history anchor")
    return source.replace(OLD, NEW, 1)


def stage(src):
    path = Path(src).resolve() / FILE
    if not path.is_file() or path.resolve() != path:
        raise ValueError("Invalid outgoing frame swap history source")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != PRE:
        raise ValueError("Unexpected #1671 outgoing frame swap history preimage")
    after = transform(raw.decode("utf-8")).encode("utf-8")
    if sha256(after).hexdigest() != POST:
        raise ValueError("Unexpected outgoing frame swap history postimage")
    path.write_bytes(after)
