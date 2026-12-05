# Background traffic and privacy: exact #1679 review

| Bare ID | Decision | Compatibility |
|---|---|---|
| 131 | Exclude | Would change DNS interception and enterprise policy behavior. |
| 142 | Hold | Narrow keyless stock Translate-language-list candidate exists and replays, but translation is an explicitly separate project. Do not alter its behavior in this build. |
| 148 | Already covered | #1679 has a narrower Android gate for the default endpoint only when neither a usable API key nor a bearer token is available; explicit endpoints are unaffected. |
| 160 | Hold | Narrow keyless stock translation-ranker candidate exists and replays. Keep separate with the translation work; no implicit default-model downgrade. |
| 359 | Exclude | Would disable unrelated proxy/leak-prevention capabilities in the donor mix. |
| 388 | Exclude | Would disable geolocation permission-prediction delivery globally rather than skipping a proved unnecessary request. |

No new background-traffic code, feature default, or authentication/privacy policy change in this build.
