# Bare78 adaptation review

Base: the exact signed Sandium #1679 checkout. All 37 source references reviewed across six groups. Bare 2.0.10 patches are donor references, not instructions to replace Sandium's UI.

- **Adapt:** 429 (address field Android Editor NPE only); 152 (extension keyboard shortcuts page only); 238 (explicit Stay on an automatic app link targeting the page already open); 272 (ambiguous indirect video selection only).
- **No new tab-transition code**: preserve #1679's current layout, toolbar, transitions, and webpage status bar. No donor chrome, global theme, or scrolling changes.
- **No new privacy changes**: keep existing policies; retain translation as a separate project.
- **Sandium-only:** approved one-line Lens color editor and grey pencil by the value, Retarget/Reset on that row. Prevailing chooser callbacks and separate Lens footer Reset are unchanged. Build status banners are logging-only.
- The later Autofill settings mock, separate Home-only status transparency, bundled extensions, and optional Bare feature groups are not included.

Local checks verify exact source replay and developer fixtures; Android and Oppo tests remain necessary.
