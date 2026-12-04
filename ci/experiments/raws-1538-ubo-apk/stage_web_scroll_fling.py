"""Extend medium and fast vertical Android webpage glides after release."""
from hashlib import sha256
from pathlib import Path

CONTROLLER = "components/input/fling_controller.cc"
CURVE_HEADER = "ui/events/gestures/blink/web_gesture_curve_impl.h"
CURVE_SOURCE = "ui/events/gestures/blink/web_gesture_curve_impl.cc"

PREIMAGES = {
    CONTROLLER: "a48b31067922d7d538f3e6028df55791ca9ce4341845433ddbef6afc84634651",
    CURVE_HEADER: "2b9fab1839b579693409af746af0b2951dc477dc10e4abbfa017fe892d21e3bc",
    CURVE_SOURCE: "fe2f7f4643e4dc8501666902af3fff92cafea3905046af878907e56b8abf5826",
}


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected webpage fling anchor: " + repr(old))
    return text.replace(old, new, 1)


def controller(s):
    s = once(s, '#include "components/input/fling_controller.h"\n',
             '#include "components/input/fling_controller.h"\n\n'
             '#include <algorithm>\n#include <cmath>\n')
    s = once(s, '#include "base/trace_event/trace_event.h"\n',
             '#include "base/trace_event/trace_event.h"\n#include "build/build_config.h"\n')
    s = once(s, 'const char* kFlingTraceName =', '''#if BUILDFLAG(IS_ANDROID)
// Use the reported gesture, not boosted continuation velocity. A slow follow-up
// should not engage the extra travel just because an old fling was still moving.
float SandiumMobileFlingFrictionScale(blink::WebGestureDevice device,
                                     bool use_mobile_curve,
                                     const gfx::Vector2dF& raw_velocity) {
  if (use_mobile_curve && device == blink::WebGestureDevice::kTouchscreen) {
    const float x = std::abs(raw_velocity.x());
    const float y = std::abs(raw_velocity.y());
    if (std::isfinite(x) && std::isfinite(y) && y > 900.0f) {
      const float speed = std::clamp((y - 900.0f) / 1500.0f, 0.0f, 1.0f);
      // Fade in between 1.5:1 and 2.5:1 vertical dominance.
      const float axis = x == 0.0f
                             ? 1.0f
                             : std::clamp((y - 1.5f * x) / x, 0.0f, 1.0f);
      // Keep the existing ramp and add a smooth, bounded extension for
      // deliberate mid-speed vertical flicks. Do not change launch speed.
      const float glide = std::clamp((y - 900.0f) / 850.0f, 0.0f, 1.0f);
      const float eased_glide = glide * glide * (3.0f - 2.0f * glide);
      return 1.0f - (0.24f * speed + 0.13f * eased_glide) * axis;
    }
  }
  return 1.0f;
}
#endif  // BUILDFLAG(IS_ANDROID)

const char* kFlingTraceName =''')
    s = once(s, '  fling_curve_ = ui::WebGestureCurveImpl::CreateFromDefaultPlatformCurve(',
             '''  const bool use_mobile_curve = scheduler_client_->ShouldUseMobileFlingCurve();
  float friction_scale = 1.0f;
#if BUILDFLAG(IS_ANDROID)
  friction_scale = SandiumMobileFlingFrictionScale(
      current_fling_parameters_.source_device, use_mobile_curve,
      velocity_from_gfs);
  if (friction_scale < 1.0f) {
    TRACE_EVENT_INSTANT("input", "SandiumMobileFlingGlide", "raw_vx",
                        velocity_from_gfs.x(), "raw_vy",
                        velocity_from_gfs.y(), "friction_scale",
                        friction_scale);
  }
#endif
  fling_curve_ = ui::WebGestureCurveImpl::CreateFromDefaultPlatformCurve(''')
    s = once(s, '          scheduler_client_->ShouldUseMobileFlingCurve(),',
             '          use_mobile_curve,')
    return once(s, '          boost_multiplier, root_widget_viewport_size);',
                '          boost_multiplier, root_widget_viewport_size, friction_scale);')


def header(s):
    return once(s, '      const gfx::Size& bounding_size);',
                '''      const gfx::Size& bounding_size,
      // Optional browser-side adjustment; other callers retain native friction.
      float mobile_fling_friction_scale = 1.0f);''')


def curve(s):
    s = once(s, 'const gfx::Size& bounding_size) {',
             'const gfx::Size& bounding_size,\n    float mobile_fling_friction_scale) {')
    s = once(s, '    MobileScroller::Config config;\n',
             '    MobileScroller::Config config;\n'
             '    config.fling_friction *= mobile_fling_friction_scale;\n')
    s = once(s, 'const gfx::Size& viewport_size) {',
             'const gfx::Size& viewport_size,\n    float mobile_fling_friction_scale) {')
    return once(s, '                                 boost_multiplier, viewport_size),',
                '                                 boost_multiplier, viewport_size,\n'
                '                                 mobile_fling_friction_scale),')


def stage(src):
    changes = {}
    for name, transform in ((CONTROLLER, controller), (CURVE_HEADER, header),
                            (CURVE_SOURCE, curve)):
        target = Path(src) / name
        if target.is_symlink() or not target.is_file():
            raise ValueError("Unexpected webpage fling source path: " + name)
        data = target.read_bytes()
        if sha256(data).hexdigest() != PREIMAGES[name]:
            raise ValueError("Wrong pinned webpage fling source: " + name)
        changes[target] = transform(data.decode("utf-8")).encode("utf-8")
    for target, data in changes.items():
        target.write_bytes(data)
