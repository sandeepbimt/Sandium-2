"""Extend only eligible Android legacy desktop flings without changing launch velocity."""
from hashlib import sha256
from pathlib import Path

CONTROLLER = "components/input/fling_controller.cc"
WEB_SOURCE = "ui/events/gestures/blink/web_gesture_curve_impl.cc"
WEB_HEADER = "ui/events/gestures/blink/web_gesture_curve_impl.h"
LEGACY_SOURCE = "ui/events/gestures/fling_curve.cc"
LEGACY_HEADER = "ui/events/gestures/fling_curve.h"
PRE = {
    "components/input/fling_controller.cc": "492c9de2a19b504953f6fe60ee6e701ae0b6aa7ac2fa8de04712a3d63e267e90",
    "ui/events/gestures/blink/web_gesture_curve_impl.cc": "345e03f82beb20785cbba600443d630d00f7919dcf133219940b12d8e8a45651",
    "ui/events/gestures/blink/web_gesture_curve_impl.h": "75a52cbeda07e9b6160234dd5fa3b67ba94a0cff93e0fd8ba1e778784405f61f",
    "ui/events/gestures/fling_curve.cc": "16bb22f367170387d1c85b4caea68254b37fb4a374a33f166b79781b26d69ebe",
    "ui/events/gestures/fling_curve.h": "bdf9733320341d14e9506d9237aad4966465a3271b42fb4538eb26d18264619e"
}
POST = {
    "components/input/fling_controller.cc": "8ece674e6d76e60d65fdff014c27a161eaccf9c3dc033b30fa78cf68292886f3",
    "ui/events/gestures/blink/web_gesture_curve_impl.cc": "c504d074c1f304485592e8d925fc341728fb3a70210aa0f49a13e8d5f03e0cda",
    "ui/events/gestures/blink/web_gesture_curve_impl.h": "49e99140545fe4f461640ed065b487fd993c9e8ad8d69b7cd9a840a70c12014f",
    "ui/events/gestures/fling_curve.cc": "21f8ea15f8785ff1b9c152719bc8e2b56bdef6dfbfc28aedd01ad40dca4f6630",
    "ui/events/gestures/fling_curve.h": "c4bd57e7aaa0a2279b165f872a0a28a963c192473755e476b228e3cbe03dd89c"
}

RAMP = """// A measured Sandium comparison fit the legacy exponential branch, not the
// mobile spline. Increase only deliberate vertical legacy flings. Time and
// distance stretch together downstream, preserving the release derivative.
float SandiumLegacyVerticalFlingTimeScale(blink::WebGestureDevice device,
                                         bool legacy_curve,
                                         bool explicit_desktop_override,
                                         const gfx::Vector2dF& raw_velocity) {
  if (!legacy_curve || explicit_desktop_override ||
      device != blink::WebGestureDevice::kTouchscreen) {
    return 1.0f;
  }
  const float x = std::abs(raw_velocity.x());
  const float y = std::abs(raw_velocity.y());
  if (!std::isfinite(x) || !std::isfinite(y) || y <= 1800.0f) {
    return 1.0f;
  }
  const float ramp = std::clamp((y - 1800.0f) / 3000.0f, 0.0f, 1.0f);
  const float axis = x == 0.0f
                         ? 1.0f
                         : std::clamp((y - 2.0f * x) / (1.5f * x),
                                      0.0f, 1.0f);
  const float eased = ramp * ramp * (3.0f - 2.0f * ramp);
  return 1.0f + 0.60f * eased * axis;
}
"""

CHOICE = """  float legacy_fling_time_scale = 1.0f;
#if BUILDFLAG(IS_ANDROID)
  if (current_fling_parameters_.source_device ==
      blink::WebGestureDevice::kTouchscreen) {
    const bool legacy_curve = !use_mobile_curve &&
        !base::FeatureList::IsEnabled(::features::kExperimentalFlingAnimation);
    const auto* feature_list = base::FeatureList::GetInstance();
    const bool explicit_desktop_override = !feature_list ||
        feature_list->IsFeatureOverriddenFromCommandLine(
            ::features::kDesktopFlingCurveOnAndroid.name);
    legacy_fling_time_scale = SandiumLegacyVerticalFlingTimeScale(
        current_fling_parameters_.source_device, legacy_curve,
        explicit_desktop_override, velocity_from_gfs);
    TRACE_EVENT_INSTANT(
        "input", "SandiumTouchFlingCurveChoice",
        perfetto::NamedTrack::FromPointer(
            perfetto::StaticString(kFlingTraceName), this),
        "raw_vx", velocity_from_gfs.x(), "raw_vy", velocity_from_gfs.y(),
        "effective_vx", current_fling_parameters_.velocity.x(), "effective_vy",
        current_fling_parameters_.velocity.y(), "mobile_curve", use_mobile_curve,
        "legacy_curve", legacy_curve, "explicit_desktop_override",
        explicit_desktop_override, "legacy_time_scale", legacy_fling_time_scale,
        "friction_scale", friction_scale);
  }
#endif
"""

def once(s, a, b):
    if s.count(a) != 1:
        raise ValueError("Unexpected Android legacy fling anchor: " + repr(a))
    return s.replace(a, b, 1)


def transform(name, s):
    if name == CONTROLLER:
        s = once(s, '#include "base/time/default_tick_clock.h"',
                 '#include "base/feature_list.h"\n#include "base/time/default_tick_clock.h"')
        s = once(s, '#include "ui/events/gestures/blink/web_gesture_curve_impl.h"',
                 '#include "ui/events/gestures/blink/web_gesture_curve_impl.h"\n'
                 '#if BUILDFLAG(IS_ANDROID)\n#include "ui/base/ui_base_features.h"\n#endif')
        s = once(s, '#endif  // BUILDFLAG(IS_ANDROID)\n\nconst char* kFlingTraceName',
                 '\n' + RAMP + '#endif  // BUILDFLAG(IS_ANDROID)\n\nconst char* kFlingTraceName')
        s = once(s, '  fling_curve_ = ui::WebGestureCurveImpl::CreateFromDefaultPlatformCurve(',
                 CHOICE + '  fling_curve_ = ui::WebGestureCurveImpl::CreateFromDefaultPlatformCurve(')
        return once(s, '          boost_multiplier, root_widget_viewport_size, friction_scale);',
                    '          boost_multiplier, root_widget_viewport_size, friction_scale,\n'
                    '          legacy_fling_time_scale);')
    if name == WEB_HEADER:
        return once(s, '      float mobile_fling_friction_scale = 1.0f);',
                    '      float mobile_fling_friction_scale = 1.0f,\n'
                    '      float legacy_fling_time_scale = 1.0f);')
    if name == WEB_SOURCE:
        # Each declaration is pinned to its uniquely named size argument.
        s = once(s, '    const gfx::Size& bounding_size,\n    float mobile_fling_friction_scale) {',
                 '    const gfx::Size& bounding_size,\n    float mobile_fling_friction_scale,\n'
                 '    float legacy_fling_time_scale) {')
        s = once(s, '    const gfx::Size& viewport_size,\n    float mobile_fling_friction_scale) {',
                 '    const gfx::Size& viewport_size,\n    float mobile_fling_friction_scale,\n'
                 '    float legacy_fling_time_scale) {')
        s = once(s, '  return std::make_unique<FlingCurve>(initial_velocity, base::TimeTicks());',
                 '  return std::make_unique<FlingCurve>(initial_velocity, base::TimeTicks(),\n'
                 '                                      legacy_fling_time_scale);')
        return once(s, '                                 mobile_fling_friction_scale),',
                    '                                 mobile_fling_friction_scale,\n'
                    '                                 legacy_fling_time_scale),')
    if name == LEGACY_HEADER:
        s = once(s, '  FlingCurve(const gfx::Vector2dF& velocity, base::TimeTicks start_timestamp);',
                 '  FlingCurve(const gfx::Vector2dF& velocity,\n'
                 '             base::TimeTicks start_timestamp,\n'
                 '             float time_and_distance_scale = 1.0f);')
        return once(s, '  const float curve_duration_;', '  const float curve_duration_;\n'
                    '  const float time_and_distance_scale_;')
    if name == LEGACY_SOURCE:
        s = once(s, '                       base::TimeTicks start_timestamp)\n'
                 '    : curve_duration_(GetTimeAtVelocity(0)),',
                 '                       base::TimeTicks start_timestamp,\n'
                 '                       float time_and_distance_scale)\n'
                 '    : curve_duration_(GetTimeAtVelocity(0)),\n'
                 '      time_and_distance_scale_(time_and_distance_scale),')
        s = once(s, '  double offset_time = elapsed_time.InSecondsF() + time_offset_;',
                 '  // x(t) = scale * x_native(t / scale); velocity is x_native\'s derivative.\n'
                 '  double offset_time =\n'
                 '      elapsed_time.InSecondsF() / time_and_distance_scale_ + time_offset_;')
        return once(s, '  *offset = gfx::ScaleVector2d(displacement_ratio_, scalar_offset);',
                    '  *offset = gfx::ScaleVector2d(displacement_ratio_,\n'
                    '                               scalar_offset * time_and_distance_scale_);')
    raise ValueError("Unexpected legacy fling source: " + name)


def stage(src):
    outputs = {}
    for name, before in PRE.items():
        target = Path(src) / name
        if target.is_symlink() or not target.is_file():
            raise ValueError("Missing legacy fling source: " + name)
        raw = target.read_bytes()
        if sha256(raw).hexdigest() != before:
            raise ValueError("Legacy fling source preimage mismatch: " + name)
        new = transform(name, raw.decode("utf-8")).encode("utf-8")
        if sha256(new).hexdigest() != POST[name]:
            raise ValueError("Legacy fling source postimage mismatch: " + name)
        outputs[target] = new
    for target, new in outputs.items():
        target.write_bytes(new)
