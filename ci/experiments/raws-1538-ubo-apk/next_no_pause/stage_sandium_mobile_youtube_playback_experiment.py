"""Stage exp-only Android playback control without repacking the pinned CRX."""
from hashlib import sha256
from pathlib import Path
import sys

RENDER = 'chrome/renderer/chrome_content_renderer_client.cc'
FLAGS = 'chrome/browser/about_flags.cc'
META = 'chrome/browser/flag-metadata.json'
GN = 'chrome/common/BUILD.gn'
HEADER = 'chrome/common/sandium_youtube_playback_feature.h'
FEATURE = 'chrome/common/sandium_youtube_playback_feature.cc'
KEY = 'sandium-experimental-youtube-playback'
PREIMAGE = 'e64329b92bcf583efa63ed473fcaad0188fb5bbcb56ecec41a553b67b06c6f43'
ANCHOR = '    const GURL url(document.Url());\n    const auto host_piece = url.host();'
CHROME_FEATURES = '#include "chrome/common/chrome_features.h"'
OWN_HEADER = f'#include "{HEADER}"'
NOTICE = '''// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

'''
HEADER_CONTENT = NOTICE + '''#ifndef CHROME_COMMON_SANDIUM_YOUTUBE_PLAYBACK_FEATURE_H_
#define CHROME_COMMON_SANDIUM_YOUTUBE_PLAYBACK_FEATURE_H_

#include "base/component_export.h"
#include "base/feature_list.h"

namespace features {

COMPONENT_EXPORT(CHROME_FEATURES)
BASE_DECLARE_FEATURE(kSandiumExperimentalYouTubePlayback);

}  // namespace features

#endif  // CHROME_COMMON_SANDIUM_YOUTUBE_PLAYBACK_FEATURE_H_
'''
FEATURE_CONTENT = NOTICE + OWN_HEADER + '''

namespace features {

BASE_FEATURE(kSandiumExperimentalYouTubePlayback,
             base::FEATURE_ENABLED_BY_DEFAULT);

}  // namespace features
'''
SCRIPT = r'''(() => {
// SPDX-License-Identifier: GPL-3.0-or-later
// Playback strategy reference: TBK/yt-mobile-filters, ffccc416bdd82cf115dbda8b1853528f8416c3b9.
// Sandium implementation: bounded payloads, exact origin, no integrity-token changes.
function sandiumYouTubeMobilePlayback() {
    'use strict';
    const origin = 'https://m.youtube.com';
    if (self !== top || location.origin !== origin ||
        typeof DecompressionStream !== 'function' ||
        typeof CompressionStream !== 'function') { return; }
    const request = Request;
    const NativeURL = URL;
    const nativeFetch = self.fetch;
    const own = (v, k) => Object.prototype.hasOwnProperty.call(v, k);
    const object = v => v !== null && typeof v === 'object' && !Array.isArray(v);
    const cap = 64 * 1024;
    const decoder = new TextDecoder('utf-8', {fatal: true});
    const encoder = new TextEncoder();
    const within = async (stream, signal, limit = cap) => {
        const reader = stream.getReader();
        const chunks = [];
        let len = 0;
        let finished = false;
        const cancel = () => { void reader.cancel().catch(() => {}); };
        signal.addEventListener('abort', cancel, {once: true});
        try {
            while (true) {
                signal.throwIfAborted();
                const {value, done} = await reader.read();
                signal.throwIfAborted();
                if (done) { finished = true; break; }
                len += value.length;
                if (len > limit) { throw new RangeError('Body too large'); }
                chunks.push(value);
            }
        } finally {
            signal.removeEventListener('abort', cancel);
            if (!finished) { cancel(); }
            reader.releaseLock();
        }
        const result = new Uint8Array(len);
        let at = 0;
        for (const chunk of chunks) { result.set(chunk, at); at += chunk.length; }
        return result;
    };
    const edit = payload => {
        if (!object(payload)) { return false; }
        const p = own(payload, 'playerRequest') ? payload.playerRequest : payload;
        if (!object(p)) { return false; }
        const c = p.playbackContext?.contentPlaybackContext;
        if ((p.context ?? payload.context)?.client?.clientName !== 'MWEB' ||
            typeof p.videoId !== 'string' || !/^[a-zA-Z0-9_-]{11}$/.test(p.videoId) ||
            !object(c) || [payload, p, c].some(o =>
                own(o, 'serviceIntegrityDimensions') || own(o, 'integrityToken') ||
                own(o, 'poToken')) ||
            (own(p, 'params') && typeof p.params !== 'string') ||
            (own(c, 'lactMilliseconds') && typeof c.lactMilliseconds !== 'string')) {
            return false;
        }
        p.params = '8AUB';
        c.lactMilliseconds = String(Date.now());
        return true;
    };
    const headerName = (r, name) => (r.headers.get(name) || '').toLowerCase().trim();
    const prepare = async r => {
        const {signal} = r;
        const encoding = headerName(r, 'content-encoding');
        const bytes = await within(r.clone().body, signal);
        const gzipped = bytes[0] === 0x1f && bytes[1] === 0x8b;
        if ((encoding === 'gzip' && !gzipped) || (encoding === 'identity' && gzipped)) {
            return;
        }
        const plain = gzipped ? await within(
            new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')), signal
        ) : bytes;
        const payload = JSON.parse(decoder.decode(plain));
        if (!edit(payload)) { return; }
        const updated = encoder.encode(JSON.stringify(payload));
        if (updated.length > cap) { return; }
        const body = gzipped ? await within(
            new Blob([updated]).stream().pipeThrough(new CompressionStream('gzip')), signal, cap + 1024
        ) : updated;
        const headers = new Headers(r.headers);
        headers.delete('content-length');
        signal.throwIfAborted();
        return new request(r.clone(), {headers, body, signal});
    };
    self.fetch = new Proxy(nativeFetch, {
        apply(target, receiver, args) {
            const r = args[0];
            const dispatch = a => Reflect.apply(target, receiver, a);
            if (!(r instanceof request) || args[1] !== undefined || r.method !== 'POST' ||
                r.bodyUsed || !r.body) { return dispatch(args); }
            const url = new NativeURL(r.url);
            if (url.origin !== origin ||
                !['/youtubei/v1/player', '/youtubei/v1/get_watch'].includes(url.pathname)) {
                return dispatch(args);
            }
            const type = headerName(r, 'content-type').split(';')[0].trim();
            if (!['application/json', 'application/octet-stream'].includes(type) ||
                !['', 'identity', 'gzip'].includes(headerName(r, 'content-encoding')) ||
                r.integrity) { return dispatch(args); }
            return prepare(r).catch(() => undefined).then(replacement => {
                r.signal.throwIfAborted();
                // Dispatch exactly once, including on HTTP/network error.
                return dispatch(replacement ? [replacement] : args);
            });
        },
    });
}
sandiumYouTubeMobilePlayback();
})();
'''

def once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError(f'Unexpected Chromium source anchor: {anchor!r}')
    return text.replace(anchor, replacement, 1)


def stage(src):
    src = Path(src)
    paths = [src / name for name in (RENDER, FLAGS, META, GN)]
    if any(p.is_symlink() or not p.is_file() for p in paths):
        raise ValueError('Expected ordinary pinned Chromium source files')
    if any((src / name).exists() or (src / name).is_symlink() for name in (HEADER, FEATURE)):
        raise ValueError('Unexpected preexisting YouTube experiment source')
    render, flags, meta, gn = [p.read_bytes().decode('utf-8') for p in paths]
    if sha256(render.encode('utf-8')).hexdigest() != PREIMAGE:
        raise ValueError('Wrong renderer source or non-stock YouTube navigation')
    if KEY in flags or f'"name": "{KEY}"' in meta:
        raise ValueError('Duplicate YouTube experiment flag')
    if SCRIPT.count(')SANDIUMYT"') or '#include "chrome/renderer/process_state.h"' not in render:
        raise ValueError('Unexpected YouTube experiment preconditions')
    hook = '''    // No navigation interception. Only an eligible MWEB player request
    // may be edited in a normal, top-level mobile YouTube document.
    if (url.SchemeIs("https") && url.host() == "m.youtube.com" &&
        url.EffectiveIntPort() == 443 && !url.has_username() &&
        !url.has_password() && !process_state::IsIncognitoProcess() &&
        base::FeatureList::IsEnabled(
            features::kSandiumExperimentalYouTubePlayback)) {
      static constexpr char kSandiumYouTubePlaybackScript[] = R"SANDIUMYT(
''' + SCRIPT + ''')SANDIUMYT";
      frame->ExecuteScript(blink::WebScriptSource(
          blink::WebString::FromUtf8(kSandiumYouTubePlaybackScript)));
    }
'''
    render = once(render, ANCHOR, ANCHOR + '\n' + hook.rstrip('\n'))
    render = once(render, CHROME_FEATURES, CHROME_FEATURES + '\n' + OWN_HEADER)
    blink_frame = '#include "third_party/blink/public/web/web_local_frame.h"'
    render = once(render, blink_frame, blink_frame + '\n'
                  '#include "third_party/blink/public/web/web_script_source.h"')
    flags = once(flags, CHROME_FEATURES, CHROME_FEATURES + '\n' + OWN_HEADER)
    entries = '#include "chrome/browser/unexpire_flags_gen.inc"\n'
    flags = once(flags, entries, entries + '''#if BUILDFLAG(IS_ANDROID)
    {"sandium-experimental-youtube-playback",
     "Sandium: Faster mobile YouTube (experimental)",
     "Try a playback-start workaround on mobile YouTube. Defaults to on "
     "in this test build. Set Disabled and restart to turn it off.",
     kOsAndroid, FEATURE_VALUE_TYPE(features::kSandiumExperimentalYouTubePlayback)},
#endif  // BUILDFLAG(IS_ANDROID)
''')
    marker = '  {\n    "name": "schedule-window-cleaning",'
    meta = once(meta, marker, '''  {
    "name": "sandium-experimental-youtube-playback",
    "owners": [ "sandeepbimt@users.noreply.github.com" ],
    "expiry_milestone": 160
  },
''' + marker)
    gn = once(gn, '    "chrome_features.h",\n',
              '    "chrome_features.h",\n'
              '    "sandium_youtube_playback_feature.cc",\n'
              '    "sandium_youtube_playback_feature.h",\n')
    for p, contents in zip(paths, (render, flags, meta, gn), strict=True):
        p.write_bytes(contents.encode('utf-8'))
    (src / HEADER).write_text(HEADER_CONTENT, encoding='utf-8')
    (src / FEATURE).write_text(FEATURE_CONTENT, encoding='utf-8')
    print('SANDIUM_MOBILE_YOUTUBE_PLAYBACK_EXPERIMENT_STAGED=default-on', flush=True)


if __name__ == '__main__':
    stage(sys.argv[1])
