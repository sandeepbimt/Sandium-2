"""Use the actual Android BeginFrame interval to recover late touch flings."""
from hashlib import sha256
from pathlib import Path

CONTROLLER = "components/input/fling_controller.cc"
HEADER = "components/input/fling_controller.h"
BROWSER = "content/browser/renderer_host/input/fling_scheduler_android.cc"
VIZ = "components/viz/service/input/fling_scheduler_android.cc"
PRE = {
    CONTROLLER: "5323dfad25d513a6bda56ccfb9c78a3afa11255cbd8cac242e99fb95a9f69736",
    HEADER: "d42cae9042520f2f546bc9b94288d9459199bce60cddcdea76ec96e09ab9cda2",
    BROWSER: "e424bda0e80d951e4faed54a7172e74497c932a2a20b2e723be713d8a43b528c",
    VIZ: "ed55bf334494222390e5ed7704be7f3b34db3f462042c4899738779b209fd52d",
}
POST = {
    "components/input/fling_controller.cc": "492c9de2a19b504953f6fe60ee6e701ae0b6aa7ac2fa8de04712a3d63e267e90",
    "components/input/fling_controller.h": "e7aee34f56aec5a38f73b7c9e83dfdc4fb56219b23ea380f73f330a1e3674249",
    "content/browser/renderer_host/input/fling_scheduler_android.cc": "ee6f73b41552a6b40c7468fe5d90a05c6879b0fa51a8f041402b65b34cad47bb",
    "components/viz/service/input/fling_scheduler_android.cc": "4ada73bb4bfe3d5dcfff3fdd93d0a5783613c216b32abe5ac0e1307911ebb066"
}

OLD_RECOVERY = """    if (current_time >= current_fling_parameters_.start_time +
                            kMaxMicrosecondsFromFlingTimestampToFirstProgress) {
      current_fling_parameters_.start_time = current_time - kFrameDelta;
    }"""
NEW_RECOVERY = """    auto recovery_step = kFrameDelta;
    auto late_start_threshold = kMaxMicrosecondsFromFlingTimestampToFirstProgress;
#if BUILDFLAG(IS_ANDROID)
    // Keep the old fallback for immediate/input-only progress and unusual
    // cadence. A real touchscreen BeginFrame provides a tighter bound on the
    // first dispatched delta, especially at 90/120 Hz.
    if (current_fling_parameters_.source_device ==
            blink::WebGestureDevice::kTouchscreen &&
        frame_interval >= base::Milliseconds(4) &&
        frame_interval <= base::Milliseconds(34)) {
      recovery_step = frame_interval;
      late_start_threshold = 2 * frame_interval;
    }
#endif
    if (current_time >=
        current_fling_parameters_.start_time + late_start_threshold) {
      current_fling_parameters_.start_time = current_time - recovery_step;
#if BUILDFLAG(IS_ANDROID)
      if (current_fling_parameters_.source_device ==
          blink::WebGestureDevice::kTouchscreen) {
        TRACE_EVENT_INSTANT(
            "input", "SandiumTouchFlingLateStart",
            perfetto::NamedTrack::FromPointer(
                perfetto::StaticString(kFlingTraceName), this),
            "frame_interval_us", frame_interval.InMicroseconds(),
            "recovery_step_us", recovery_step.InMicroseconds());
      }
#endif
    }"""


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Unexpected Android fling timing anchor: " + repr(old))
    return source.replace(old, new, 1)


def transform(name, s):
    if name == CONTROLLER:
        s = once(
            s,
            "    std::optional<base::TimeTicks> first_coalesced_frame_begin_time) {",
            "    std::optional<base::TimeTicks> first_coalesced_frame_begin_time,\n"
            "    [[maybe_unused]] base::TimeDelta frame_interval) {",
        )
        return once(s, OLD_RECOVERY, NEW_RECOVERY)
    if name == HEADER:
        return once(
            s,
            "                         first_coalesced_frame_begin_time = std::nullopt);",
            """                         first_coalesced_frame_begin_time = std::nullopt,
                     base::TimeDelta frame_interval = base::TimeDelta());""",
        )
    if name == BROWSER:
        return once(
            s,
            "                                     first_coalesced_frame_begin_time);",
            "                                     first_coalesced_frame_begin_time,\n"
            "                                     frame_interval);",
        )
    if name == VIZ:
        return once(
            s,
            "  fling_controller_->ProgressFling(args.frame_time);",
            "  fling_controller_->ProgressFling(args.frame_time, std::nullopt, args.interval);",
        )
    raise ValueError("Unexpected Android fling timing file: " + name)


def stage(src):
    outputs = {}
    for name, before in PRE.items():
        target = Path(src) / name
        if target.is_symlink() or not target.is_file():
            raise ValueError("Missing Android fling timing source: " + name)
        raw = target.read_bytes()
        if sha256(raw).hexdigest() != before:
            raise ValueError("Android fling timing preimage mismatch: " + name)
        new = transform(name, raw.decode("utf-8")).encode("utf-8")
        if sha256(new).hexdigest() != POST[name]:
            raise ValueError("Android fling timing postimage mismatch: " + name)
        outputs[target] = new
    for target, new in outputs.items():
        target.write_bytes(new)
