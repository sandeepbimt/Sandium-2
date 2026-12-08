'use strict';
function config(pkg) {
 if(!['io.github.sandeepbimt.raws','com.brave.browser'].includes(pkg))throw Error('Unreviewed trace package');
 return `buffers {size_kb: 24576 fill_policy: RING_BUFFER}
buffers {size_kb: 3072 fill_policy: RING_BUFFER}
duration_ms: 8000
data_sources { config {
 name: "linux.ftrace" target_buffer: 0
 ftrace_config {
  ftrace_events: "sched/sched_switch"
  ftrace_events: "sched/sched_waking"
  ftrace_events: "sched/sched_process_exit"
  ftrace_events: "power/cpu_frequency"
  ftrace_events: "power/cpu_idle"
  atrace_categories: "am"
  atrace_categories: "wm"
  atrace_categories: "view"
  atrace_categories: "gfx"
  atrace_categories: "dalvik"
  atrace_apps: "${pkg}"
  buffer_size_kb: 2048
  drain_period_ms: 125
 }
}}
data_sources { config { name: "linux.process_stats" target_buffer: 1 process_stats_config { scan_all_processes_on_start: true } }}
data_sources { config { name: "android.surfaceflinger.frametimeline" target_buffer: 0 }}
data_sources { config {
 name: "android.log" target_buffer: 1
 android_log_config {
  log_ids: LID_DEFAULT
  filter_tags: "SandiumFullLoad"
  filter_tags: "SandiumFrameGate"
  filter_tags: "SandiumStartupGate"
  filter_tags: "SandiumStartupJava"
  filter_tags: "chromium"
 }
}}
`;
}
module.exports={config};
