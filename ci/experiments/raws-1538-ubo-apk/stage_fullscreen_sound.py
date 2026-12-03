"""Route an explicit Sandium volume-up gesture to the current native media player."""
from pathlib import Path

VIDEO = "chrome/android/java/src/org/chromium/chrome/browser/sandium/video/SandiumVideoSessionAdapter.java"
VALUES = "chrome/android/java/res/values/raws_welcome_palette.xml"
WCA = "content/browser/web_contents/web_contents_android"
WC = "content/public/android/java/src/org/chromium/content_public/browser/WebContents.java"
WCI = "content/public/android/java/src/org/chromium/content/browser/webcontents/WebContentsImpl.java"
BLINK = "third_party/blink/renderer/core/html/media/"
MOJO = "media/mojo/mojom/media_player.mojom"
STUBS = (
    "content/browser/media/media_web_contents_observer_unittest.cc",
    "content/browser/media/session/media_session_controller_unittest.cc",
    "content/browser/picture_in_picture/picture_in_picture_service_impl_unittest.cc",
    "third_party/blink/renderer/modules/webaudio/audio_context.h",
)


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected fullscreen sound anchor: " + repr(old))
    return s.replace(old, new, 1)


def java_adapter(s):
    s = once(s, 'import org.chromium.content_public.browser.WebContents;',
             'import org.chromium.chrome.R;\nimport org.chromium.content_public.browser.WebContents;')
    s = once(s, '    private static final int SEEK_RELATIVE = 2;', '''    private static final int SEEK_RELATIVE = 2;
    private static final int UNMUTE_VIDEO = 3;
    private static final double MIN_UNMUTE_FRACTION = .04;
    private static final long SOUND_CHECK_MS = 1200;
    private boolean mSoundCheckPending;
    private boolean mSoundHintShown;''')
    s = once(s, '''    @Override public void adjustVolume(double fraction) {
        if (!isEligible() || mAudio == null || mVolumeAtDown < 0) return;''',
             '''    @Override public void adjustVolume(double fraction) {
        // Called on a committed gesture release, never on entry, drag preview or cancel.
        if (!isEligible() || !Double.isFinite(fraction)
                || mAudio == null || mVolumeAtDown < 0) return;''')
    s = once(s, '            mAudio.setStreamVolume(AudioManager.STREAM_MUSIC, target, 0);',
             '''            mAudio.setStreamVolume(AudioManager.STREAM_MUSIC, target, 0);
            if (fraction >= MIN_UNMUTE_FRACTION && !mSoundCheckPending && !mContents.isAudioMuted()
                    && mAudio.getStreamVolume(AudioManager.STREAM_MUSIC) > 0
                    && !mAudio.isStreamMute(AudioManager.STREAM_MUSIC)) {
                mContents.runRawSFullscreenMediaAction(mToken, UNMUTE_VIDEO, 0);
                checkSoundAfterGesture();
            }''')
    return once(s, '    @Override public void clearPreview() {',
                '''    private void checkSoundAfterGesture() {
        final long ownerGeneration = generation();
        mSoundCheckPending = true;
        mActivity.getWindow().getDecorView().postDelayed(() -> {
            mSoundCheckPending = false;
            if (!isEligible() || ownerGeneration != generation() || mSoundHintShown
                    || mAudio == null || mAudio.getStreamVolume(AudioManager.STREAM_MUSIC) <= 0
                    || mAudio.isStreamMute(AudioManager.STREAM_MUSIC) || mContents.isAudioMuted()
                    || !mContents.isRawSFullscreenMediaPlaying(mToken)
                    || mContents.isRawSFullscreenSoundPresent(mToken)) {
                return;
            }
            // Silence is only a hint: the player might be in a quiet passage or use Web Audio.
            // Do not click arbitrary page controls, retry behind the user's back or auto-exit.
            mSoundHintShown = true;
            android.widget.Toast.makeText(mActivity,
                    R.string.raws_video_use_site_sound_control,
                    android.widget.Toast.LENGTH_SHORT).show();
        }, SOUND_CHECK_MS);
    }

    @Override public void clearPreview() {''')


def browser(s):
    s = once(s, 'void WebContentsAndroid::RunRawSFullscreenMediaAction(',
             '''bool WebContentsAndroid::IsRawSFullscreenSoundPresent(JNIEnv* env, int64_t token) {
  // This is only a fallback hint signal; audibility is measured for the tab.
  return token && token == GetRawSFullscreenMediaToken(env) &&
         !web_contents_->IsAudioMuted() && web_contents_->IsCurrentlyAudible();
}

void WebContentsAndroid::RunRawSFullscreenMediaAction(''')
    return once(s, '  const auto* position = observer->GetRawSMediaPosition(id);',
                '''  if (action == 3) {
    // Browser chrome owns the committed up gesture. Do not touch the tab mute
    // state or give the document general user activation.
    if (millis == 0 && !web_contents_->IsAudioMuted())
      player->RequestRawSFullscreenAudio();
    return;
  }
  const auto* position = observer->GetRawSMediaPosition(id);''')


def browser_java(s):
    s = once(s, "    @Override\n    public void runRawSFullscreenMediaAction(",
             '''    @Override
    public boolean isRawSFullscreenSoundPresent(long token) {
        return !isDestroyed()
                && WebContentsImplJni.get().isRawSFullscreenSoundPresent(
                        mNativeWebContentsAndroid, token);
    }

    @Override
    public void runRawSFullscreenMediaAction(''')
    return once(s, '        void runRawSFullscreenMediaAction(',
                '''        boolean isRawSFullscreenSoundPresent(long nativeWebContentsAndroid, long token);

        void runRawSFullscreenMediaAction(''')


def element_header(s):
    s = once(s, '  void RequestMute(bool mute) override;',
             '  void RequestRawSFullscreenAudio() override;\n  void RequestMute(bool mute) override;')
    return once(s, '\n private:\n  // Friend class for testing.',
                '''
 private:
  // These helpers share the normal DOM setters' events and media routing.
  void SetMuteForPlayback(bool, bool browser_fullscreen_user_action);
  void SetVolumeForPlayback(double,
                            ExceptionState&,
                            bool browser_fullscreen_user_action);

  // Friend class for testing.''')


def element(s):
    s = once(s, 'void HTMLMediaElement::setVolume(double vol, ExceptionState& exception_state) {',
             '''void HTMLMediaElement::setVolume(double vol, ExceptionState& exception_state) {
  SetVolumeForPlayback(vol, exception_state, /*browser_fullscreen_user_action=*/false);
}

void HTMLMediaElement::SetVolumeForPlayback(double vol,
                                            ExceptionState& exception_state,
                                            bool browser_fullscreen_user_action) {''')
    s = once(s, 'void HTMLMediaElement::setMuted(bool muted) {',
             '''void HTMLMediaElement::setMuted(bool muted) {
  SetMuteForPlayback(muted, /*browser_fullscreen_user_action=*/false);
}

void HTMLMediaElement::SetMuteForPlayback(bool muted, bool browser_fullscreen_user_action) {''')
    guard = '  if (EffectiveMediaVolume() && !autoplay_policy_->RequestAutoplayUnmute())'
    if s.count(guard) != 2:
        raise ValueError("Unexpected autoplay-unmute owner")
    s = s.replace(guard, '''  if (EffectiveMediaVolume() &&
      !autoplay_policy_->RequestAutoplayUnmute(browser_fullscreen_user_action))''')
    return once(s, 'void HTMLMediaElement::RequestMute(bool mute) {',
                '''void HTMLMediaElement::RequestRawSFullscreenAudio() {
  auto* video = DynamicTo<HTMLVideoElement>(this);
  if (!video || !video->IsRawSEffectivelyFullscreenForAudio() ||
      !GetDocument().IsActive() || !isConnected() || !HasAudio() ||
      (!muted() && volume() != 0.0)) {
    return;
  }
  // Mute and gain are separate. Restore a low gain only when the page set
  // it to zero; otherwise preserve the player's prior nonzero gain.
  if (volume() == 0.0) {
    SetVolumeForPlayback(0.20, ASSERT_NO_EXCEPTION,
                         /*browser_fullscreen_user_action=*/true);
  }
  if (muted()) {
    SetMuteForPlayback(false, /*browser_fullscreen_user_action=*/true);
  }
}

void HTMLMediaElement::RequestMute(bool mute) {''')


def autoplay(s):
    s = once(s, 'bool AutoplayPolicy::RequestAutoplayUnmute() {',
             'bool AutoplayPolicy::RequestAutoplayUnmute(bool browser_fullscreen_user_action) {')
    return once(s, '''  TryUnlockingUserGesture();

  if (was_autoplaying_muted) {
    if (IsGestureNeededForPlayback()) {''',
                '''  if (!browser_fullscreen_user_action)
    TryUnlockingUserGesture();

  if (was_autoplaying_muted) {
    // This one browser-owned fullscreen action is user initiated. Do not
    // unlock the document or give page script transient activation.
    if (!browser_fullscreen_user_action && IsGestureNeededForPlayback()) {''')


def stage(src):
    root = Path(src)
    source = {
        VIDEO: java_adapter,
        VALUES: lambda s: once(s, '</resources>', """    <string name="raws_video_use_site_sound_control">Still silent? Exit fullscreen and use the site’s sound control.</string>
</resources>"""),
        WCA + ".cc": browser,
        WCA + ".h": lambda s: once(s, '  void RunRawSFullscreenMediaAction(',
                                  '  bool IsRawSFullscreenSoundPresent(JNIEnv* env, int64_t token);\n'
                                  '  void RunRawSFullscreenMediaAction('),
        WC: lambda s: once(s, '    default void runRawSFullscreenMediaAction(',
                          '    default boolean isRawSFullscreenSoundPresent(long token) { return false; }\n'
                          '    default void runRawSFullscreenMediaAction('),
        WCI: browser_java,
        MOJO: lambda s: once(s, '  RequestRawSFullscreenSkip(mojo_base.mojom.TimeDelta offset);',
                            '  RequestRawSFullscreenSkip(mojo_base.mojom.TimeDelta offset);\n\n'
                            '  // Explicit browser fullscreen volume-up, not page autoplay.\n'
                            '  RequestRawSFullscreenAudio();'),
        BLINK + "html_media_element.h": element_header,
        BLINK + "html_media_element.cc": element,
        BLINK + "html_video_element.h": lambda s: once(s,
            '  void SetIsEffectivelyFullscreen(blink::WebFullscreenVideoStatus);',
            '  void SetIsEffectivelyFullscreen(blink::WebFullscreenVideoStatus);\n'
            '  bool IsRawSEffectivelyFullscreenForAudio() const {\n'
            '    return is_effectively_fullscreen_;\n  }'),
        BLINK + "autoplay_policy.cc": autoplay,
        BLINK + "autoplay_policy.h": lambda s: once(s, '  bool RequestAutoplayUnmute();',
            '  bool RequestAutoplayUnmute(bool browser_fullscreen_user_action = false);'),
    }
    for name in STUBS:
        source[name] = lambda s: once(s,
            '  void RequestRawSFullscreenSkip(base::TimeDelta offset) override {}',
            '  void RequestRawSFullscreenSkip(base::TimeDelta offset) override {}\n'
            '  void RequestRawSFullscreenAudio() override {}')
    changed = []
    for name, transform in source.items():
        p = root / name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Unexpected fullscreen sound source: " + name)
        changed.append((p, transform(p.read_text())))
    for p, output in changed:
        p.write_text(output)
