# Address bar group, against exact Sandium #1679

| Bare ID | Decision | Rationale |
| --- | --- | --- |
| 208 | Exclude | Port hardcodes Bare's layout/measurement model: moving MV2 into the URL field, reserving a 52dp share slot, and using left/right window coordinates. This would disturb Sandium's centered URL, Lens/MV2 control locations, and tested #1679 layout; no current equivalent overlap demonstrated. |
| 226 | Already covered / exclude donor layout | #1679/073 already exposes native Copy/Edit/Share for loaded pages on phones, and Sandium separately handles Paste on blank Home. Bare replaces the user-tested action card with shared toolbar buttons and modifies Fusebox edit/selection policy. Keep Sandium paths unchanged. |
| 260 | Hold | Bare's swipe logic substitutes the stored toolbar preference for its actual presentation. Sandium Home, search, or tab transitions may override position; using the preference can invert the gesture. No evidence of a regression on confirmed #1679. |
| 370 | Already covered | Bare toggles its own rest-vs-focus flag off, restoring resting centering. Sandium's flat/centered rest layout is already independent of that flag and confirmed; do not replace it. |
| 371 | Exclude | Always forcing start-of-text for an over-width URL can hide the registrable domain. Sandium fits safe ASCII origins within bounds and falls back to Chromium native end-of-domain visibility for extreme and bidirectional/non-ASCII origins. Keep protections. |
| 372 | Exclude | Donor turns on trailing ellipsis outside the toolbar-refactor gate; together with start alignment this can conceal the actual origin. Sandium already has a scoped trailing fade/fit. No global truncation change. |
| 429 | Local candidate (narrowed) | Both overloads skip a failed long press only when the originating exception frame is Android's Editor or an inner class. Other exceptions, native copy/paste, successful long press handling and origin display unchanged. Device crash reproduction/coverage remains unverified. |

Replay exact pinned #1679 UrlBar after next-ui layers; no later #1679 stage touches this file. Integrate this patch in the new post-#1679 stage only with the candidate digest and exact pre/post checks. Android build/device not run. If evidence from an affected device shows the framework null dereference originates in another class, capture and review the actual stack instead of broadening exception catching blindly.
