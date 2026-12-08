# One full page-load trace

This test-only bundle retains both #1729 probes: main-thread work before the first Android traversal, and pinned uBlock storage queue/read/reply timings. The native replacement adds primary-frame navigation, commit/error, DOM ready and document onload markers. It installs no observers and emits no URL, cookies, extension rules, page data, or account values.

- **Device clock (Perfetto):** before launch through the first frame and settle: activity start/draw, main-thread scheduling, CPU contention, Android view/render traversal, frame timeline, app markers, uBlock startup/queue, and native page milestones. Verify process, run nonce, and layer/frame identities before linking rows. Static markers cannot disambiguate multiple concurrently loading tabs; reject ambiguous runs. Save bounded raw test traces only in the authorized local location; share only extracted own-test markers and timings.
- **Browser clock (navigation-relative):** request, first byte, response completion, CSS/image/control script timing, parsing milestones, DOM ready, load, first paint and first contentful paint, largest contentful paint, long tasks, raw non-input layout shifts, frame gaps and observation duration. The host independently records each exact fixture request, its response and parser-initiated ad/legitimate controls. A blocked ad is not a request reached and hidden by CSS; an extra document/POST or failed control invalidates the result.
- **Limitations:** missing events are missing, not zero. On loopback, DNS/TLS timing is not representative. This does not reproduce every real site's server/cache/network conditions or record unrelated browsing. Keep host, Android and page clocks distinct unless joined through a validated common event with known resolution; do not sum parent spans and children. Chromium tracing instrumentation and full system capture can add overhead: run separate matched control legs without Perfetto, never compare traced Sandium with untraced Brave.

Use the scope-limited runner only after validating the actual device (unlocked and not in use), exact reviewed signed APK and available local disk. Both browser apps must already be present. Set aside a separate segment for DNS/TLS/network on an owned HTTPS fixture; this local test isolates CPU, paint and first-page ad behavior. Use Chrome/Perfetto stock renderer or net events where available; if a source is absent, do not guess phase ownership. Run both apps on the same page, contrast cold process and verified retained warm PID, and separately capture the variant with a synthetic ad and a legitimate parser control. Keep the user's settings and uBlock rule lists unchanged. The runner cleans only known synthetic tab URLs; if a browser is no longer debuggable, report the unconfirmed cleanup rather than altering other tabs.

```text
node device.cjs <adb> <serial> <existing-test-output-dir> <signed-Sandium-sha256> capture no
node device.cjs <adb> <serial> <existing-test-output-dir> <signed-Sandium-sha256> capture ad
node device.cjs <adb> <serial> <existing-test-output-dir> <signed-Sandium-sha256> control no
```

The host fixture tests exercise trusted synthetic data only; no Android result is implied by passing them.
