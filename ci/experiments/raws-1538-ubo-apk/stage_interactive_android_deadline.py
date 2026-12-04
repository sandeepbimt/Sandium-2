"""Prefer the Android-approved presentation slot for interactive frames with headroom."""
from hashlib import sha256
from pathlib import Path

TARGET = "components/viz/service/display/display_scheduler.cc"
PREIMAGE = "a352cfa48b49075bbe94c410d3959ae48d68c86f30c0e4327343dd7a578ded48"

HELPER = r'''#if BUILDFLAG(IS_ANDROID)
bool ShouldPreferSandiumInteractiveDeadline(
    base::TimeTicks now,
    base::TimeTicks frame_time,
    base::TimeTicks last_targeted_latch_time,
    base::TimeDelta interval,
    const PossibleDeadline& selected,
    const PossibleDeadline& os_preferred,
    bool is_handling_interaction,
    std::optional<base::TimeTicks> earliest_input_time) {
  if (!is_handling_interaction || !earliest_input_time ||
      !interval.is_positive() || *earliest_input_time > now ||
      now - *earliest_input_time > 4 * interval) {
    return false;
  }
  const auto advance = selected.present_delta - os_preferred.present_delta;
  const auto latch_advance = selected.latch_delta - os_preferred.latch_delta;
  const auto half_interval = interval / 2;
  const auto max_advance = interval + interval / 4;
  // Move at most one slot, and only to the timeline preferred by Android.
  if (advance < half_interval || advance > max_advance ||
      latch_advance < half_interval || latch_advance > max_advance) {
    return false;
  }
  const auto os_latch_time = frame_time + os_preferred.latch_delta;
  // Keep time for GPU submission. Avoid reusing the preceding slot even if
  // clock/interval rounding assigns it a slightly different timestamp.
  return os_latch_time - now >= half_interval &&
         (last_targeted_latch_time.is_null() ||
          os_latch_time - last_targeted_latch_time >= half_interval);
}
#endif  // BUILDFLAG(IS_ANDROID)
'''

OVERRIDE = r'''#if BUILDFLAG(IS_ANDROID)
    const auto& os_preferred = deadlines.GetOSPreferredDeadline();
    if (!use_platform_preferred_deadlines_ &&
        ShouldPreferSandiumInteractiveDeadline(
            NowTicks(), begin_frame_args.frame_time, last_targeted_latch_time_,
            begin_frame_args.interval, *selected_deadline, os_preferred,
            is_handling_interaction, earliest_input_time)) {
      TRACE_EVENT_INSTANT(
          "viz", "SandiumInteractiveDeadline",
          "advance_us", (selected_deadline->present_delta -
                         os_preferred.present_delta).InMicroseconds());
      selected_deadline = &os_preferred;
    }
#endif  // BUILDFLAG(IS_ANDROID)
'''


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected interactive deadline anchor: " + repr(old))
    return text.replace(old, new, 1)


def stage(src):
    target = Path(src) / TARGET
    if target.is_symlink() or not target.is_file():
        raise ValueError("Unexpected interactive deadline source")
    data = target.read_bytes()
    if sha256(data).hexdigest() != PREIMAGE:
        raise ValueError("Wrong pinned interactive deadline source")
    s = data.decode("utf-8")
    anchor = "base::TimeDelta ComputeAdpfTarget(const BeginFrameArgs& args) {"
    s = once(s, anchor, HELPER + "\n" + anchor)
    anchor = "    last_targeted_latch_time_ =\n"
    s = once(s, anchor, OVERRIDE + anchor)
    target.write_bytes(s.encode("utf-8"))
