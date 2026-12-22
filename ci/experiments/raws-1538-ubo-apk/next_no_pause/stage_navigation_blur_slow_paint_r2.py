#!/usr/bin/env python3
"""Function-scoped patch after prior Sandium navigation handoff.

Require exact hold, fade, first-paint, expiry, timer and cleanup lifecycle
anchors, and preserve every byte outside the one reviewed function.
Full source hash is recorded before and after; unrelated prior reviewed
source patches must not invalidate the same hold function.
"""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile
TARGET = 'content/browser/navigation_transitions/blur_transition_animation_manager.cc'
OLD = b'static base::TimeDelta GetBlurHoldDuration() {\n  static const base::TimeDelta duration = base::Milliseconds(\n      features::kAndroidNavigationAnimationBlurHoldDuration.Get());\n  return duration;\n}\n'
NEW = b'static base::TimeDelta GetBlurHoldDuration() {\n  static const base::TimeDelta duration = base::Milliseconds(\n      features::kAndroidNavigationAnimationBlurHoldDuration.Get());\n  // This is the fallback deadline, not a minimum visible animation time.\n  // Preserve the outgoing blur through a slow first paint for up to two\n  // additional seconds; a ready destination still fades immediately.\n  return std::max(duration, std::min(duration + base::Seconds(2),\n                                     base::Seconds(3)));\n}\n'
GUARDS = [('GetBlurFadeOutDuration', b'static base::TimeDelta GetBlurFadeOutDuration() {\n  static const base::TimeDelta duration = base::Milliseconds(\n      features::kAndroidNavigationAnimationFadeOutDuration.Get());\n  return duration;\n}\n'), ('DidFirstVisuallyNonEmptyPaint', b'void BlurTransitionAnimationManager::DidFirstVisuallyNonEmptyPaint() {\n  // If the page is ready before the blur hold timer expires, start the reveal.\n  // Since other paths reset `navigation_id_`, this specifically handles the\n  // direct transition from the blur layer to fade out.\n  if (navigation_id_ != 0) {\n    SignalExit(TransitionExitReason::kFinished,\n               /*should_animate_out=*/true);\n    return;\n  }\n\n  if (animation_state_ != AnimationState::kFadeOut &&\n      (blur_layer_ || fallback_color_layer_)) {\n    // If the timer already expired, we still need to trigger the final\n    // fade out of the fallback layer now that the new page is ready.\n    StartFadeOut();\n  }\n}\n'), ('StartFadeOut', b'void BlurTransitionAnimationManager::StartFadeOut() {\n  blur_hold_timer_.Stop();\n\n  // If we haven\'t started fading to the fallback color yet, ensure the\n  // fallback layer is hidden so it doesn\'t "pop" in during the reveal.\n  if (animation_state_ != AnimationState::kFadeToFallbackColor &&\n      animation_state_ != AnimationState::kFallbackShown &&\n      fallback_color_layer_) {\n    fallback_color_layer_->SetOpacity(0.0f);\n  }\n\n  SetAnimationState(AnimationState::kFadeOut);\n  RequestAnimate();\n}\n'), ('OnBlurHoldTimerExpired', b'void BlurTransitionAnimationManager::OnBlurHoldTimerExpired() {\n  ResetNavigationState(TransitionExitReason::kAnimationTimerExpired);\n  SetAnimationState(AnimationState::kFadeToFallbackColor);\n  RequestAnimate();\n}\n'), ('DestroyLayer', b"void BlurTransitionAnimationManager::DestroyLayer() {\n  ignore_input_scope_.reset();\n  blur_hold_timer_.Stop();\n  HideBlurTransitionLayer();\n  // Releasing the layer here drops the reference to the viz::SurfaceId,\n  // allowing the old page's pixel buffers to be garbage collected.\n  blur_layer_.reset();\n  fallback_color_layer_.reset();\n  animation_state_ = AnimationState::kNone;\n  window_observation_.Reset();\n  view_observation_.Reset();\n}\n"), ('TimerStart', b'  blur_hold_timer_.Start(\n      FROM_HERE, GetBlurHoldDuration(),\n      base::BindOnce(&BlurTransitionAnimationManager::OnBlurHoldTimerExpired,\n                     weak_factory_.GetWeakPtr()));'), ('AlgorithmInclude', b'#include <algorithm>\n')]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def stage(root, check=False):
    p=root/TARGET
    if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
        raise ValueError('Invalid reviewed blur target')
    raw=p.read_bytes()
    print('SANDIUM_BLUR_PREIMAGE_SHA256='+sha(raw),flush=True)
    if raw.count(OLD)!=1 or raw.count(NEW):
        raise ValueError('Unexpected reviewed blur hold-function anchor')
    for name,guard in GUARDS:
        if raw.count(guard)!=1:
            raise ValueError('Unexpected reviewed blur lifecycle guard: '+name)
    post=raw.replace(OLD,NEW,1)
    if post.count(NEW)!=1 or post.replace(NEW,OLD,1)!=raw:
        raise ValueError('Unexpected blur postimage')
    print('SANDIUM_BLUR_POSTIMAGE_SHA256='+sha(post),flush=True)
    if not check:
        with tempfile.NamedTemporaryFile(dir=p.parent,prefix='.sandium-blur-',delete=False) as f:
            tmp=Path(f.name)
            f.write(post)
        try:
            os.chmod(tmp,p.stat().st_mode & 0o777)
            if p.read_bytes()!=raw:
                raise ValueError('Blur target changed during stage')
            tmp.replace(p)
        finally:
            tmp.unlink(missing_ok=True)
    print('SANDIUM_NAVIGATION_BLUR_SLOW_PAINT_STAGED check='+str(check),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    stage(args.root,args.check)
