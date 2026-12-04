"""Apply Android fullscreen volume and window brightness during deliberate drags."""
from hashlib import sha256
from pathlib import Path

VIDEO_DIR = 'chrome/android/java/src/org/chromium/chrome/browser/sandium/video/'
ADAPTER = VIDEO_DIR + 'SandiumVideoSessionAdapter.java'
VIEW = VIDEO_DIR + 'SandiumVideoGestureView.java'
BEFORE = {
    ADAPTER: '4ead9ddb46a117094976af04d5d0dd75f98189f5272d542a4ac61b2aa88d1b24',
    VIEW: '26a55719fc39e0e74c4a50cff2cd6ef29a084879b063efc6ec944c320c37bf90',
}


def once(source, before, after):
    if source.count(before) != 1:
        raise ValueError('Unexpected fullscreen live-level source anchor: ' + before[:100])
    return source.replace(before, after, 1)


def adapter(source):
    source = once(source, '    private int mVolumeAtDown;', '''    private int mVolumeAtDown;
    private float mBrightnessOverrideAtDown;
    private float mLastLiveBrightness = Float.NaN;
    private int mLastLiveVolume = -1;
    private boolean mUnmuteRequestedThisDrag;''')
    source = once(source, '''        mDragStartMillis = -1;
        float brightness = mActivity.getWindow().getAttributes().screenBrightness;
''', '''        mDragStartMillis = -1;
        mUnmuteRequestedThisDrag = false;
        // Baselines are captured once; movement deltas are absolute, not cumulative.
        mBrightnessOverrideAtDown = mActivity.getWindow().getAttributes().screenBrightness;
        float brightness = mBrightnessOverrideAtDown;
''')
    source = once(source, '''    @Override public void preview(SandiumVideoGestureState.Kind kind, double delta) {
        if (isEligible()) mOwner.feedback(kind, delta);
    }
''', '''    @Override public void preview(SandiumVideoGestureState.Kind kind, double delta) {
        if (!isEligible()) return;
        if (kind == SandiumVideoGestureState.Kind.BRIGHTNESS) {
            applyBrightness(delta, false);
        } else if (kind == SandiumVideoGestureState.Kind.VOLUME) {
            applyVolume(delta, false);
        }
        mOwner.feedback(kind, delta);
    }
''')
    source = once(source, '''    @Override public void adjustBrightness(double fraction) {
        if (!isEligible()) return;
        WindowManager.LayoutParams params = mActivity.getWindow().getAttributes();
        params.screenBrightness = (float) brightnessTarget(mBrightnessAtDown, fraction);
        mActivity.getWindow().setAttributes(params);
        mBrightnessChanged = true;
    }
    @Override public void adjustVolume(double fraction) {
        // Called on a committed gesture release, never on entry, drag preview or cancel.
''', '''    @Override public void adjustBrightness(double fraction) {
        applyBrightness(fraction, true);
    }

    private void applyBrightness(double fraction, boolean commit) {
        if (!isEligible() || !Double.isFinite(fraction)) return;
        WindowManager.LayoutParams params = mActivity.getWindow().getAttributes();
        float target = (float) brightnessTarget(mBrightnessAtDown, fraction);
        if (Float.compare(params.screenBrightness, target) != 0) {
            params.screenBrightness = target;
            mActivity.getWindow().setAttributes(params);
            mBrightnessChanged = true;
            mLastLiveBrightness = target;
        }
        if (commit) mLastLiveBrightness = Float.NaN;
    }

    @Override public void adjustVolume(double fraction) {
        applyVolume(fraction, true);
    }

    private void applyVolume(double fraction, boolean commit) {
''')
    source = once(source, '''            int target = volumeTarget(mVolumeAtDown, fraction, min, max);
            mAudio.setStreamVolume(AudioManager.STREAM_MUSIC, target, 0);
            if (fraction >= MIN_UNMUTE_FRACTION && !mSoundCheckPending && !mContents.isAudioMuted()
''', '''            if (max <= min) return;
            int target = volumeTarget(mVolumeAtDown, fraction, min, max);
            // Do not issue the same quantized adjustment on every move.
            if ((commit || target != mLastLiveVolume)
                    && mAudio.getStreamVolume(AudioManager.STREAM_MUSIC) != target) {
                mAudio.setStreamVolume(AudioManager.STREAM_MUSIC, target, 0);
                mLastLiveVolume = target;
            }
            if (commit) mLastLiveVolume = -1;
            // A deliberate upward volume drag is the explicit unmute action.
            // Latch only on dispatch, once the Android media index is audible.
            if (!mUnmuteRequestedThisDrag && fraction >= MIN_UNMUTE_FRACTION
                    && !mContents.isAudioMuted()
''')
    source = once(source, '''                mContents.runRawSFullscreenMediaAction(mToken, UNMUTE_VIDEO, 0);
                checkSoundAfterGesture();
''', '''                mUnmuteRequestedThisDrag = true;
                mContents.runRawSFullscreenMediaAction(mToken, UNMUTE_VIDEO, 0);
                if (!mSoundCheckPending) checkSoundAfterGesture();
''')
    source = once(source, '''    @Override public void clearPreview() {
        mDragStartMillis = -1;
        mOwner.clearFeedback();
    }
''', '''    private void rollbackUncommittedLevels() {
        if (Float.isFinite(mLastLiveBrightness) && !mActivity.isDestroyed()) {
            WindowManager.LayoutParams params = mActivity.getWindow().getAttributes();
            // Do not overwrite a window brightness change that came from elsewhere.
            if (Float.compare(params.screenBrightness, mLastLiveBrightness) == 0) {
                params.screenBrightness = mBrightnessOverrideAtDown;
                mActivity.getWindow().setAttributes(params);
            }
        }
        if (mLastLiveVolume >= 0 && mAudio != null) {
            try {
                // Preserve any intervening adjustment from outside this drag.
                if (!mAudio.isVolumeFixed() && mLastLiveVolume != mVolumeAtDown
                        && mAudio.getStreamVolume(AudioManager.STREAM_MUSIC) == mLastLiveVolume) {
                    mAudio.setStreamVolume(AudioManager.STREAM_MUSIC, mVolumeAtDown, 0);
                }
            } catch (SecurityException ignored) {
                // Keep system restrictions in force.
            }
        }
        mLastLiveBrightness = Float.NaN;
        mLastLiveVolume = -1;
    }

    @Override public void clearPreview() {
        rollbackUncommittedLevels();
        mDragStartMillis = -1;
        mOwner.clearFeedback();
    }
''')
    return once(source, '''        if (mClosed) return;
        mClosed = true;
''', '''        if (mClosed) return;
        rollbackUncommittedLevels();
        mClosed = true;
''')


def gesture_view(source):
    return once(source,
        '        /** Preview only: called on moves; no playback seeks or setting writes until release. */',
        '        /** Show feedback on moves; adjust levels live but leave seeking until release. */')


def stage(root):
    writes = []
    for name, transform in ((ADAPTER, adapter), (VIEW, gesture_view)):
        p = Path(root) / name
        if p.is_symlink() or not p.is_file() or sha256(p.read_bytes()).hexdigest() != BEFORE[name]:
            raise ValueError(f'Unexpected #1669 live-level input: {name}')
        writes.append((p, transform(p.read_text())))
    for p, new in writes:
        p.write_text(new)
