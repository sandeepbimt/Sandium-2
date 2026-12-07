"""Stage bounded, URL-free source markers for a diagnostic-only Sandium APK."""

from pathlib import Path
import sys


ANDROID = "chrome/android/java/src/org/chromium/chrome/browser/compositor/"
VIEWHOLDER = ANDROID + "CompositorViewHolder.java"
COMPOSITOR = ANDROID + "CompositorView.java"
HOST_VIEW = "content/browser/renderer_host/render_widget_host_view_android.cc"
HOST = "content/browser/renderer_host/render_widget_host_impl.cc"
WIDGET = "third_party/blink/renderer/platform/widget/widget_base.cc"
VIZ = "components/viz/service/frame_sinks/compositor_frame_sink_support.cc"
JAVA_TAG = '"SandiumFrameGate"'
NATIVE_TAG = '"SandiumFrameGate '


def once(text, anchor, addition):
    if text.count(anchor) != 1:
        raise ValueError(f"Expected one startup trace source anchor: {anchor!r}")
    return text.replace(anchor, anchor + addition, 1)


def java_field(text, anchor, name):
    return once(text, anchor, f"""
    private static final java.util.concurrent.atomic.AtomicInteger {name} =
            new java.util.concurrent.atomic.AtomicInteger();
""")


def java_mark(text, anchor, name, stage, suffix=""):
    return once(text, anchor, f"""
        if ({name}.get() < 8 && {name}.getAndIncrement() < 8) {{
            android.util.Log.i({JAVA_TAG}, "{stage}"{suffix});
        }}
""")


def native_headers(text):
    if "#include <atomic>\n" not in text:
        text = once(text, "#include <algorithm>\n", "#include <atomic>\n")
    if '#include "base/logging.h"\n' not in text:
        # Use the same base dependency as Chromium's existing log checks.
        i = text.find('#include "base/')
        if i < 0:
            raise ValueError("Missing base include group")
        text = text[:i] + '#include "base/logging.h"\n' + text[i:]
    if '#include "build/build_config.h"\n' not in text:
        i = text.find('#include "cc/')
        if i < 0:
            raise ValueError("Missing compositor include group")
        text = text[:i] + '#include "build/build_config.h"\n' + text[i:]
    return text


def native_mark(text, anchor, stage, suffix="", indent="  ", condition=""):
    return once(text, anchor, f"""
#if BUILDFLAG(IS_ANDROID)
{indent}{{
{indent}  static std::atomic<unsigned> samples{{0}};
{indent}  if ({condition}samples.load(std::memory_order_relaxed) < 8 &&
{indent}      samples.fetch_add(1, std::memory_order_relaxed) < 8) {{
{indent}    LOG(WARNING) << {NATIVE_TAG}{stage}"{suffix};
{indent}  }}
{indent}}}
#endif
""")


def viewholder(text):
    text = java_field(text, "    @VisibleForTesting @Nullable Tab mTabVisible;\n",
                      "sSandiumTabContentSamples")
    return java_mark(
        text, "        if (mView == newView && mTabVisible == tab) return;\n",
        "sSandiumTabContentSamples", "android_selected_content",
        ' + " hasTab=" + (tab != null) + " hasView=" + (newView != null)')


def compositor(text):
    anchor = "    private boolean mOverlayVideoEnabled;\n"
    for name in ("sSandiumSurfaceSamples", "sSandiumSwapSamples"):
        text = java_field(text, anchor, name)
    text = java_mark(
        text, "    public void surfaceCreated(Surface surface) {\n"
              "        if (mNativeCompositorView == 0) return;\n",
        "sSandiumSurfaceSamples", "android_surface_created")
    return java_mark(
        text, "    private void didSwapBuffers(boolean swappedCurrentSize) {\n",
        "sSandiumSwapSamples", "android_browser_swap",
        ' + " currentSize=" + swappedCurrentSize')


def host_view(text):
    return native_mark(
        native_headers(text),
        "void RenderWidgetHostViewAndroid::NotifyHostAndDelegateOnWasShown(\n"
        "    std::optional<blink::RecordContentToVisibleTimeRequest>\n"
        "        visible_time_request) {\n",
        "android_widget_show",
        ' << " frameSink=" << host()->GetFrameSinkId().ToString()')


def host(text):
    text = native_headers(text)
    sink = ' << " frameSink=" << frame_sink_id_.ToString()'
    for anchor, name, suffix in (
        ("void RenderWidgetHostImpl::DidNavigate() {\n", "browser_did_navigate", sink),
        ("void RenderWidgetHostImpl::InitializePaintHolding(bool active) {\n",
         "browser_paint_holding", sink + ' << " active=" << active'),
        ("        viz_rir_client_remote) {\n",
         "browser_frame_sink_request", sink),
    ):
        text = native_mark(text, anchor, name, suffix)
    return text


def widget(text):
    text = native_headers(text)
    for anchor, name, suffix in (
        ("  Platform::EstablishGpuChannelCallback finish_callback =\n"
         "      base::BindOnce(&WidgetBase::FinishRequestNewLayerTreeFrameSink,\n"
         "                     weak_ptr_factory_.GetWeakPtr(), std::move(params));\n",
         "renderer_gpu_channel_requested", ""),
        ('  base::UmaHistogramBoolean("GPU.EarlyInitialFrameSinkUsed", has_initial_sink);\n',
         "renderer_gpu_channel_ready", ' << " earlySink=" << has_initial_sink'),
        ("  if (waiting_for_first_begin_frame_) {\n"
         "    base::TimeDelta latency = base::TimeTicks::Now() - frame_sink_bind_time_;\n",
         "renderer_first_begin_frame", ' << " sinkWaitMs=" << latency.InMilliseconds()'),
        ("void WidgetBase::DidCommitAndDrawCompositorFrame() {\n",
         "renderer_commit_draw", ""),
    ):
        text = native_mark(text, anchor, name, suffix,
                           indent="    " if name == "renderer_first_begin_frame" else "  ")
    return text


def viz(text):
    return native_mark(
        native_headers(text),
        "    return SubmitResult::INVALID_DISPLAY_TRANSFORM;\n  }\n",
        "viz_valid_frame_received",
        ' << " frameSink=" << frame_sink_id_.ToString()',
        condition="!is_root_ && !last_created_surface_id_.is_valid() && ")


TRANSFORMS = {
    VIEWHOLDER: viewholder, COMPOSITOR: compositor, HOST_VIEW: host_view,
    HOST: host, WIDGET: widget, VIZ: viz,
}


def stage(root):
    root = Path(root).resolve(strict=True)
    changes = {}
    for name, transform in TRANSFORMS.items():
        f = root / name
        if not f.is_file() or f.resolve(strict=True) != f:
            raise ValueError(f"Unexpected startup trace source path: {name}")
        before = f.read_text()
        if "SandiumFrameGate" in before:
            raise ValueError(f"Startup trace already staged: {name}")
        changes[f] = transform(before)
    # Fail on any anchor mismatch before touching the source tree.
    for f, text in changes.items():
        f.write_text(text)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
