#!/usr/bin/env python3
"""Optional #1816 diagnostic A/B: make only 40 FrameGate warnings verbose.

Run AFTER the pinned source stages have completed. Does not touch quotas,
frame logic, existing tracing, application/extension state, or signing.
Absent verbose logging, Chromium's VLOG does not evaluate stream operands.
"""
from hashlib import sha256
from pathlib import Path
import argparse
import re

INVENTORY = (('cc/mojo_embedder/async_layer_tree_frame_sink.cc',
  ('LOG(WARNING) << "SandiumFrameGate renderer_sink_bound" << " auto=" << auto_needs_begin_frame_ << " '
   'manual=" << manual_begin_frame_;',
   'LOG(WARNING) << "SandiumFrameGate renderer_frame_demand" << " demand=" << needs_begin_frames << " '
   'auto=" << auto_needs_begin_frame_ << " manual=" << manual_begin_frame_;',
   'LOG(WARNING) << "SandiumFrameGate renderer_manual_kick" << " demand=" << needs_begin_frames_ << " '
   'bound=" << !!compositor_frame_sink_ptr_;',
   'LOG(WARNING) << "SandiumFrameGate renderer_impl_frame_received" << " source=" << '
   'args.frame_id.source_id << " seq=" << args.frame_id.sequence_number << " demand=" << '
   'needs_begin_frames_;',
   'LOG(WARNING) << "SandiumFrameGate renderer_frame_source_pause" << " paused=" << paused;')),
 ('cc/scheduler/scheduler.cc',
  ('LOG(WARNING) << "SandiumFrameGate cc_impl_frame_enter" << " source=" << args.frame_id.source_id << " '
   'seq=" << args.frame_id.sequence_number;',
   'LOG(WARNING) << "SandiumFrameGate cc_main_frame_dispatch" << " source=" << '
   'begin_main_frame_args_.frame_id.source_id << " seq=" << '
   'begin_main_frame_args_.frame_id.sequence_number;')),
 ('components/viz/host/gpu_host_impl.cc',
  ('LOG(WARNING) << "SandiumFrameGate browser_viz_connect_ipc_send" << " restart=" << '
   'params->restart_id;',)),
 ('components/viz/host/host_frame_sink_manager.cc',
  ('LOG(WARNING) << "SandiumFrameGate browser_child_ipc_send" << " frameSink=" << '
   'frame_sink_id.ToString() << " remote=" << frame_sink_manager_remote_.is_bound();',
   'LOG(WARNING) << "SandiumFrameGate browser_root_ipc_send" << " frameSink=" << '
   'frame_sink_id.ToString();')),
 ('components/viz/service/frame_sinks/compositor_frame_sink_support.cc',
  ('LOG(WARNING) << "SandiumFrameGate viz_valid_frame_received" << " frameSink=" << '
   'frame_sink_id_.ToString();',
   'LOG(WARNING) << "SandiumFrameGate viz_frame_source_set" << " frameSink=" << '
   'frame_sink_id_.ToString() << " attached=" << !!begin_frame_source;',
   'LOG(WARNING) << "SandiumFrameGate viz_frame_demand" << " frameSink=" << frame_sink_id_.ToString() << '
   '" demand=" << needs_begin_frame << " sourceAttached=" << !!begin_frame_source_;',
   'LOG(WARNING) << "SandiumFrameGate viz_frame_observer_added" << " frameSink=" << '
   'frame_sink_id_.ToString();',
   'LOG(WARNING) << "SandiumFrameGate viz_frame_source_pause" << " frameSink=" << '
   'frame_sink_id_.ToString() << " paused=" << paused;',
   'LOG(WARNING) << "SandiumFrameGate viz_frame_offer" << " frameSink=" << frame_sink_id_.ToString() << '
   '" source=" << args.frame_id.source_id << " seq=" << args.frame_id.sequence_number << " '
   'towardRenderer=" << (should_send_begin_frame && client_ && !handling_auto_needs_begin_frame_);')),
 ('components/viz/service/frame_sinks/frame_sink_manager_impl.cc',
  ('LOG(WARNING) << "SandiumFrameGate viz_root_create_received" << " frameSink=" << '
   'frame_sink_id.ToString();',
   'LOG(WARNING) << "SandiumFrameGate viz_child_create_received" << " frameSink=" << '
   'frame_sink_id.ToString();',
   'LOG(WARNING) << "SandiumFrameGate viz_root_source_registered" << " frameSink=" << '
   'frame_sink_id.ToString();',
   'LOG(WARNING) << "SandiumFrameGate viz_child_pipe_bound";')),
 ('components/viz/service/main/viz_main_impl.cc',
  ('LOG(WARNING) << "SandiumFrameGate viz_connect_ipc_received" << " restart=" << params->restart_id << '
   '" ready=" << (gpu_service_ && gpu_service_->is_initialized());',
   'LOG(WARNING) << "SandiumFrameGate viz_bind_task_post" << " restart=" << params->restart_id;')),
 ('content/browser/renderer_host/compositor_dependencies_android.cc',
  ('LOG(WARNING) << "SandiumFrameGate android_host_viz_connect_probe" << " pending=" << '
   '!!pending_connect_viz_on_main_thread_;',
   'LOG(WARNING) << "SandiumFrameGate browser_gpu_connect_dispatch";')),
 ('content/browser/renderer_host/compositor_impl_android.cc',
  ('LOG(WARNING) << "SandiumFrameGate android_root_surface_ready" << " frameSink=" << '
   'frame_sink_id_.ToString();',
   'LOG(WARNING) << "SandiumFrameGate android_root_gpu_request" << " frameSink=" << '
   'frame_sink_id_.ToString();',
   'LOG(WARNING) << "SandiumFrameGate android_root_gpu_callback" << " frameSink=" << '
   'frame_sink_id_.ToString() << " valid=" << !!gpu_channel_host;',
   'LOG(WARNING) << "SandiumFrameGate android_root_viz_create_ready" << " frameSink=" << '
   'frame_sink_id_.ToString();')),
 ('content/browser/renderer_host/render_widget_host_impl.cc',
  ('LOG(WARNING) << "SandiumFrameGate browser_did_navigate" << " frameSink=" << '
   'frame_sink_id_.ToString();',
   'LOG(WARNING) << "SandiumFrameGate browser_paint_holding" << " frameSink=" << '
   'frame_sink_id_.ToString() << " active=" << active;',
   'LOG(WARNING) << "SandiumFrameGate browser_frame_sink_request" << " frameSink=" << '
   'frame_sink_id_.ToString();',
   'LOG(WARNING) << "SandiumFrameGate browser_widget_dispatch" << " frameSink=" << '
   'view_->GetFrameSinkId().ToString();')),
 ('content/browser/renderer_host/render_widget_host_view_android.cc',
  ('LOG(WARNING) << "SandiumFrameGate android_widget_show" << " frameSink=" << '
   'host()->GetFrameSinkId().ToString();',)),
 ('third_party/blink/renderer/platform/widget/widget_base.cc',
  ('LOG(WARNING) << "SandiumFrameGate renderer_gpu_channel_requested";',
   'LOG(WARNING) << "SandiumFrameGate renderer_gpu_channel_ready" << " earlySink=" << has_initial_sink;',
   'LOG(WARNING) << "SandiumFrameGate renderer_first_begin_frame" << " sinkWaitMs=" << '
   'latency.InMilliseconds();',
   'LOG(WARNING) << "SandiumFrameGate renderer_commit_draw";',
   'LOG(WARNING) << "SandiumFrameGate blink_main_updates_defer" << " defer=" << defer;',
   'LOG(WARNING) << "SandiumFrameGate blink_commits_defer" << " defer=" << defer;',
   'LOG(WARNING) << "SandiumFrameGate blink_visual_surface_id" << " valid=" << '
   'new_local_surface_id.is_valid();')))

OLD='LOG(WARNING)'
NEW='VLOG(1)'
TAG=' << "SandiumFrameGate '
LOG_START=re.compile(r'^\s*(?:LOG\(WARNING\)|VLOG\(1\)) << "SandiumFrameGate ([a-z0-9_]+)"')
KEEP_ANDROID_ROOT=frozenset({'cold_direct_viz_prewarm_request',
                             'cold_direct_viz_prewarm_skipped',
                             'cold_direct_viz_prewarm_callback'})
ANDROID_ROOT='content/browser/renderer_host/compositor_impl_android.cc'


def log_label(statement):
    m=LOG_START.match(statement)
    if m is None:
        raise ValueError('Not a target diagnostic statement')
    return m.group(1)


def exact_log_sites(source):
    # Preserve line numbers, whitespace, line endings and UTF-8 bytes.
    return [(log_label(line),line) for line in source.splitlines(keepends=True)
            if LOG_START.match(line)]


def transform(path, before, statements, restore=False):
    source=before.decode('utf-8')
    expected={log_label(s):s for s in statements}
    if len(expected)!=len(statements):
        raise ValueError(f'{path}: duplicate labels in inventory')
    prior, later=(NEW,OLD) if restore else (OLD,NEW)
    seen=[]
    kept=[]
    sites=exact_log_sites(source)
    for label,line in sites:
        if label in expected:
            reference=prior+expected[label][len(OLD):]
            if line.strip()!=reference:
                raise ValueError(f'{path}: unexpected statement for {label}')
            seen.append(label)
        elif path==ANDROID_ROOT and label in KEEP_ANDROID_ROOT:
            if not line.lstrip().startswith(OLD+TAG):
                raise ValueError(f'{path}: unreviewed direct-web diagnostic {label}')
            kept.append(label)
        else:
            raise ValueError(f'{path}: unreviewed warning {label}')
    if sorted(seen)!=sorted(expected):
        raise ValueError(f'{path}: missing or duplicated FrameGate statement')
    if path==ANDROID_ROOT and sorted(kept)!=sorted(KEEP_ANDROID_ROOT):
        raise ValueError(f'{path}: missing or duplicated direct-web diagnostics')

    lines=[]
    for line in source.splitlines(keepends=True):
        m=LOG_START.match(line)
        if m and m.group(1) in expected:
            indent=len(line)-len(line.lstrip())
            lines.append(line[:indent]+later+line[indent+len(prior):])
        else:
            lines.append(line)
    return ''.join(lines).encode('utf-8')


def stage(root, check=False, restore=False):
    root=root.resolve(strict=True)
    changes=[]
    for rel,statements in INVENTORY:
        p=root/rel
        if p.is_symlink() or not p.is_file() or p.resolve(strict=True)!=p:
            raise ValueError(f'{rel}: unexpected source path')
        before=p.read_bytes()
        after=transform(rel,before,statements,restore=restore)
        if transform(rel,after,statements,restore=not restore)!=before:
            raise ValueError(f'{rel}: byte-for-byte reversal failed')
        changes.append((p,before,after))
    # Validate every preimage before writing any file.
    if not check:
        for p,before,after in changes:
            if p.read_bytes()!=before:
                raise ValueError(f'{p.relative_to(root)}: source changed after verification')
        for p,before,after in changes:
            p.write_bytes(after)
    for p,before,after in changes:
        print(p.relative_to(root), sha256(before).hexdigest(), sha256(after).hexdigest())
    print('SANDIUM_FRAME_GATE_AB_SITES=40', 'check='+str(check), 'restore='+str(restore), flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('--check',action='store_true')
    p.add_argument('--restore',action='store_true')
    a=p.parse_args()
    stage(a.src,check=a.check,restore=a.restore)
