"""Split the measured cold browser/Viz handoff; markers only."""
from pathlib import Path
import sys

from stage_first_frame_demand_trace import mark, once

BROWSER = 'content/browser/renderer_host/'
COMPOSITOR = BROWSER + 'compositor_impl_android.cc'
CONNECT = BROWSER + 'compositor_dependencies_android.cc'
VIZ = 'components/viz/service/frame_sinks/frame_sink_manager_impl.cc'
ID = ' << " frameSink=" << frame_sink_id.ToString()'


def prepare(text, standard, first_include):
    text = once(text, '#include <' + standard + '>\n', '#include <atomic>\n')
    insert = ''
    if '#include "base/logging.h"\n' not in text:
        insert += '#include "base/logging.h"\n'
    if '#include "build/build_config.h"\n' not in text:
        insert += '#include "build/build_config.h"\n'
    if insert:
        text = once(text, first_include, insert)
    return text


def compositor(text):
    text = prepare(text, 'string', '#include "base/trace_event/trace_event.h"\n')
    root_id = ' << " frameSink=" << frame_sink_id_.ToString()'
    text = mark(
        text,
        '                         can_be_used_with_surface_control, host_input_token));\n',
        'android_root_surface_ready', root_id)
    text = mark(
        text,
        '  CHECK(is_offscreen_rendering_ || surface_handle_ != gpu::kNullSurfaceHandle,\n'
        '        base::NotFatalUntil::M153);\n',
        'android_root_gpu_request', root_id)
    text = mark(
        text,
        'void CompositorImpl::OnGpuChannelEstablished(\n'
        '    scoped_refptr<gpu::GpuChannelHost> gpu_channel_host) {\n',
        'android_root_gpu_callback', root_id + ' << " valid=" << !!gpu_channel_host')
    text = mark(
        text, '  root_params->refresh_rate = root_window_->GetRefreshRate();\n',
        'android_root_viz_create_ready', root_id)
    return text


def connect(text):
    text = prepare(text, 'utility', '#include "base/functional/bind.h"\n')
    return mark(
        text,
        'void CompositorDependenciesAndroid::TryEstablishVizConnectionIfNeeded() {\n',
        'android_host_viz_connect_probe',
        ' << " pending=" << !!pending_connect_viz_on_main_thread_')


def viz(text):
    text = prepare(text, 'algorithm', '#include "base/trace_event/trace_event.h"\n')
    text = mark(
        text, '  FrameSinkId frame_sink_id = params->frame_sink_id;\n',
        'viz_root_create_received', ID)
    text = mark(
        text,
        '  TRACE_EVENT("viz", "FrameSinkManagerImpl::CreateCompositorFrameSink",\n'
        '              "frame_sink_id", frame_sink_id);\n',
        'viz_child_create_received', ID)
    return mark(
        text, '  registered_sources_[source] = frame_sink_id;\n',
        'viz_root_source_registered', ID)


def stage(root):
    edits = []
    for name, adapt in ((COMPOSITOR, compositor), (CONNECT, connect), (VIZ, viz)):
        f = Path(root) / name
        if f.is_symlink() or not f.is_file():
            raise ValueError('Invalid source file: ' + name)
        edits.append((f, adapt(f.read_text())))
    for f, contents in edits:
        f.write_text(contents)


if __name__ == '__main__':
    stage(sys.argv[1])
