from __future__ import annotations
import argparse
from hashlib import sha256
from pathlib import Path

# Only the exact, already staged #1724 sources are accepted. Markers do not
# change Mojo dispatch, queue order, initialization, frame or policy state.
HOST = "content/browser/renderer_host/render_widget_host_impl.cc"
ANDROID = "content/browser/renderer_host/compositor_dependencies_android.cc"
MGR = "components/viz/host/host_frame_sink_manager.cc"
GPU = "components/viz/host/gpu_host_impl.cc"
VIZ = "components/viz/service/main/viz_main_impl.cc"
VIZ_MGR = "components/viz/service/frame_sinks/frame_sink_manager_impl.cc"
PINS = {
    HOST: "075c38adf9c58596dec4956e70a156340458116bac2b4ce82e8f4bdce2abec4f",
    ANDROID: "14d67f15c665767a9de264432625a36d3490191980d79a985cbc0b3a1a6b0397",
    MGR: "2bf8710715bedfc50a17dfe2eb4249796b33ff78f01410bab5e4c96c71559c1d",
    GPU: "8df4a6333e9798208fe005229fca9b06dbb2053f8e1aad61045a80748d114e48",
    VIZ: "6030b8707c28c9cdb3eeb59f0ae03195442a8277d4095564f94cb9b8005173e0",
    VIZ_MGR: "2c7b445b9eefac4d9917b58a19ccad915f107b7e75ce7e85f5e7c162c91d0466",
}
SINK = ' << " frameSink=" << frame_sink_id.ToString()'
D = {
    HOST: (
        ('  // Arm before the CreateCompositorFrameSink() call in\n', 'browser_widget_dispatch',
         ' << " frameSink=" << view_->GetFrameSinkId().ToString()', False),
    ),
    ANDROID: (
        ('  gpu_process_host->gpu_host()->ConnectFrameSinkManager(\n', 'browser_gpu_connect_dispatch', '', False),
    ),
    MGR: (
        ('  frame_sink_manager_->CreateCompositorFrameSink(\n', 'browser_child_ipc_send',
         SINK + ' << " remote=" << frame_sink_manager_remote_.is_bound()', False),
        ('  frame_sink_manager_->CreateRootCompositorFrameSink(std::move(params));\n', 'browser_root_ipc_send', SINK, False),
    ),
    GPU: (
        ('  viz_main_->CreateFrameSinkManager(std::move(params));\n', 'browser_viz_connect_ipc_send',
         ' << " restart=" << params->restart_id', False),
    ),
    VIZ: (
        ('void VizMainImpl::CreateFrameSinkManager(\n    mojom::FrameSinkManagerParamsPtr params) {\n', 'viz_connect_ipc_received',
         ' << " restart=" << params->restart_id << " ready=" << (gpu_service_ && gpu_service_->is_initialized())', True),
        ('  viz_compositor_thread_runner_->CreateFrameSinkManager(std::move(params),\n', 'viz_bind_task_post',
         ' << " restart=" << params->restart_id', False),
    ),
    VIZ_MGR: (
        ('             frame_sink_manager_receiver_);\n  client_remote_.Bind(std::move(client));\n',
         'viz_child_pipe_bound', '', True),
    ),
}
BASE = '#include "base/functional/bind.h"\n'

def once(src, old, new, mode):
    if src.count(old) != 1:
        raise ValueError(f"Anchor {old!r} does not occur exactly once")
    return src.replace(old, old + new if mode else new + old)

def marker(label, fields):
    return f'''#if BUILDFLAG(IS_ANDROID)
  {{
    static std::atomic<unsigned> sandium_mojo_samples{{0}};
    if (sandium_mojo_samples.load(std::memory_order_relaxed) < 8 &&
        sandium_mojo_samples.fetch_add(1, std::memory_order_relaxed) < 8) {{
      LOG(WARNING) << "SandiumFrameGate {label}"{fields};
    }}
  }}
#endif
'''

def transform(name, src):
    if '#include <atomic>\n' not in src:
        src = once(src, '#include <utility>\n', '#include <atomic>\n', False) if '#include <memory>\n' not in src else once(src, '#include <memory>\n', '#include <atomic>\n', False)
    for header in ('base/logging.h', 'build/build_config.h'):
        h = f'#include "{header}"\n'
        if h not in src:
            src = once(src, BASE, h, True)
    for anchor, label, fields, after in D[name]:
        src = once(src, anchor, marker(label, fields), after)
    return src

def stage(root, check):
    edits = {}
    for name, want in PINS.items():
        f = root / name
        if f.is_symlink() or not f.is_file():
            raise ValueError(f"Unexpected source path: {name}")
        raw = f.read_bytes()
        if sha256(raw).hexdigest() != want:
            raise ValueError(f"Exact preimage mismatch: {name}")
        edits[f] = transform(name, raw.decode()).encode()
    for f, data in edits.items():
        if not check:
            f.write_bytes(data)
        print("SANDIUM_MOJO_FRAME_OWNER_READY=1", f.relative_to(root), sha256(data).hexdigest())

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    stage(args.root, args.check)
