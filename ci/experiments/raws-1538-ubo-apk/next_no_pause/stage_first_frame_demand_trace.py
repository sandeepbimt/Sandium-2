"""Bounded Android startup probes: frame demand, Viz delivery and main deferral.

No scheduling changes. No URLs, documents, or identifiers other than existing
numeric compositor frame/sink identifiers for matching a local launch replay.
"""
from pathlib import Path
import sys

ASYNC = "cc/mojo_embedder/async_layer_tree_frame_sink.cc"
VIZ = "components/viz/service/frame_sinks/compositor_frame_sink_support.cc"
SCHED = "cc/scheduler/scheduler.cc"
WIDGET = "third_party/blink/renderer/platform/widget/widget_base.cc"


def once(text, anchor, addition):
    if text.count(anchor) != 1:
        raise ValueError("Expected one frame-demand trace anchor: " + repr(anchor))
    return text.replace(anchor, anchor + addition, 1)


def headers(text, stl):
    if "#include <atomic>\n" not in text:
        text = once(text, "#include <" + stl + ">\n", "#include <atomic>\n")
    if '#include "base/logging.h"\n' not in text:
        text = once(text, '#include "base/functional/bind.h"\n', '#include "base/logging.h"\n')
    if '#include "build/build_config.h"\n' not in text:
        text = once(text, '#include "base/trace_event/traced_value.h"\n',
                    '#include "build/build_config.h"\n')
    return text


def mark(text, anchor, label, fields="", guard="", indent="  "):
    check = (guard + " && ") if guard else ""
    return once(text, anchor, f"""
#if BUILDFLAG(IS_ANDROID)
{indent}{{
{indent}  static std::atomic<unsigned> sandium_samples{{0}};
{indent}  if ({check}sandium_samples.load(std::memory_order_relaxed) < 16 &&
{indent}      sandium_samples.fetch_add(1, std::memory_order_relaxed) < 16) {{
{indent}    LOG(WARNING) << "SandiumFrameGate {label}"{fields};
{indent}  }}
{indent}}}
#endif
""")


def advance_async(text):
    text = headers(text, "utility")
    for anchor, label, fields in (
        ("  compositor_frame_sink_ptr_->SetThreads(threads);\n", "renderer_sink_bound",
         ' << " auto=" << auto_needs_begin_frame_ << " manual=" << manual_begin_frame_'),
        ("void AsyncLayerTreeFrameSink::OnNeedsBeginFrames(bool needs_begin_frames) {\n",
         "renderer_frame_demand", ' << " demand=" << needs_begin_frames'
         ' << " auto=" << auto_needs_begin_frame_ << " manual=" << manual_begin_frame_'),
        ("void AsyncLayerTreeFrameSink::SendManualBeginFrame() {\n", "renderer_manual_kick",
         ' << " demand=" << needs_begin_frames_ << " bound=" << !!compositor_frame_sink_ptr_'),
        ("    std::vector<viz::ReturnedResource> resources) {\n"
         "  viz::BeginFrameArgs adjusted_args = args;\n", "renderer_impl_frame_received",
         ' << " source=" << args.frame_id.source_id'
         ' << " seq=" << args.frame_id.sequence_number << " demand=" << needs_begin_frames_'),
        ("void AsyncLayerTreeFrameSink::OnBeginFramePausedChanged(bool paused) {\n",
         "renderer_frame_source_pause", ' << " paused=" << paused'),
    ):
        text = mark(text, anchor, label, fields)
    return text


def advance_viz(text):
    text = headers(text, "algorithm")
    sink = ' << " frameSink=" << frame_sink_id_.ToString()'
    for anchor, label, fields in (
        ("void CompositorFrameSinkSupport::SetBeginFrameSource(\n"
         "    BeginFrameSource* begin_frame_source) {\n", "viz_frame_source_set",
         ' << " attached=" << !!begin_frame_source'),
        ("void CompositorFrameSinkSupport::SetNeedsBeginFrame(bool needs_begin_frame) {\n",
         "viz_frame_demand", ' << " demand=" << needs_begin_frame'
         ' << " sourceAttached=" << !!begin_frame_source_'),
        ("void CompositorFrameSinkSupport::StartObservingBeginFrameSource() {\n",
         "viz_frame_observer_added", ""),
        ("void CompositorFrameSinkSupport::OnBeginFrameSourcePausedChanged(bool paused) {\n",
         "viz_frame_source_pause", ' << " paused=" << paused'),
        ("      ShouldSendBeginFrame(args.frame_id, adjusted_args.frame_time,\n"
         "                           args.interval) &&\n"
         "      (client_ || layer_context_);\n", "viz_frame_offer",
         ' << " source=" << args.frame_id.source_id << " seq=" << args.frame_id.sequence_number'
         ' << " towardRenderer=" << (should_send_begin_frame && client_ &&'
         ' !handling_auto_needs_begin_frame_)'),
    ):
        text = mark(text, anchor, label, sink + fields, "!is_root_")
    return text


def advance_scheduler(text):
    text = headers(text, "algorithm")
    text = mark(text, "bool Scheduler::OnBeginFrameDerivedImpl(const viz::BeginFrameArgs& args) {\n",
                "cc_impl_frame_enter", ' << " source=" << args.frame_id.source_id'
                ' << " seq=" << args.frame_id.sequence_number')
    return mark(text, "      case SchedulerStateMachine::Action::SEND_BEGIN_MAIN_FRAME:\n",
                "cc_main_frame_dispatch", ' << " source=" << begin_main_frame_args_.frame_id.source_id'
                ' << " seq=" << begin_main_frame_args_.frame_id.sequence_number', indent="        ")


def advance_widget(text):
    text = headers(text, "algorithm")
    text = mark(text, "void WidgetBase::OnDeferMainFrameUpdatesChanged(bool defer) {\n",
                "blink_main_updates_defer", ' << " defer=" << defer')
    text = mark(text, "                                       cc::PaintHoldingReason reason) {\n",
                "blink_commits_defer", ' << " defer=" << defer')
    return mark(text, "    const gfx::Rect& compositor_viewport_pixel_rect,\n"
                "    const display::ScreenInfos& screen_infos) {\n"
                "  display::ScreenInfos new_screen_infos = screen_infos;\n",
                "blink_visual_surface_id", ' << " valid=" << new_local_surface_id.is_valid()')


def stage(root):
    paths = []
    for name, apply in ((ASYNC, advance_async), (VIZ, advance_viz),
                        (SCHED, advance_scheduler), (WIDGET, advance_widget)):
        p = Path(root) / name
        if p.is_symlink() or not p.is_file():
            raise ValueError(f"Invalid frame-demand trace input: {name}")
        text = p.read_text()
        paths.append((p, apply(text)))
    for p, text in paths:
        p.write_text(text)


if __name__ == "__main__":
    stage(sys.argv[1])
