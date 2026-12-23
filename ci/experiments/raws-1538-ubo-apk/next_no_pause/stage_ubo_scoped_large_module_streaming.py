#!/usr/bin/env python3
"""#1926 follow-on: scope the existing Chromium script-streaming machinery to
13 large exact publisher-signed uBO 1.78 modules on Android. Never enable
kScriptStreamingForNonHTTP globally. Browser header only after unchanged normal
content-verification job creation, exact identity and complete-file checks.
Blink does not drain the body for streaming without exact same-origin response
proof, and explicitly refuses early background-response processing in the non-
HTTP-disabled case. CSP, error/fallback, content verifier, execution and gate
remain stock. Independent feature SandiumPinnedUboScopedModuleStreaming.
"""
from pathlib import Path
import argparse, hashlib, runpy, re, zipfile, json

CHROMIUM='52bdd21723d5db0c9ab11716d38feac74828cf84'
PIN=Path('extensions/browser/raws_pinned_ubo.h')
PIN_SHA='504738ffc9c04a764d4224dc09d0232018c6ac72f07739656a819ed063782b7e'
CRX_SHA='5f2c1669a1307f2f9dbac6ff1473dab1f014ddf44cb0a460084a3dd006878d14'
GRAPH_STAGE_SHA='c33ba605e0bbab2a107db6950af412e70354dedac17a88b4b73b58a74c60e3c0'
FEATURE_H=Path('third_party/blink/public/common/features.h')
FEATURE_CC=Path('third_party/blink/common/features.cc')
RESOURCE=Path('third_party/blink/renderer/core/loader/resource/script_resource.cc')
PROTOCOL=Path('extensions/browser/extension_protocols.cc')
V8=Path('third_party/blink/renderer/bindings/core/v8/v8_script_runner.cc')
PRE={FEATURE_H:'44de491aa8fe4bb7e4cc3ba8ba76eb6a203556d0f92ca165249714ea7f9c08f1',FEATURE_CC:'d991fda0acd83c73868d6c59c64faeafb46a7b65c29ce957a55a1ab10f9f3e9a',RESOURCE:'1bb5481893ee0a717b1d0d1f17fe40829d0db68594a2760f2a40c5022a8237d4',PROTOCOL:'651b7b073bbf77469b8c5c041412c46c185200d2c533ec38302c516b33f1a8c6',V8:'a34351890034aac2b23553c256881a98f9c7bdc93aab816d608988c80e8bcfdf'}
# Pinned full-graph ordinals are derived in self test; sizes from signed CRX.
LARGE=(
 ('js/assets.js',51936),('js/messaging.js',62271),('js/static-net-filtering.js',201973),('js/storage.js',61120),('js/traffic.js',47335),('js/vapi-background.js',38372),('js/cosmetic-filtering.js',33187),('js/resources/scriptlets.js',74035),('js/s14e-serializer.js',38957),('js/static-filtering-parser.js',170336),('lib/regexanalyzer/regex.js',72046),('js/resources/json-edit.js',51889),('lib/csstree/css-tree.js',202812),
)
# Directly copied immutable public path ordinal list from #1926 signed graph.
ORDINALS=(2,9,14,15,17,21,26,40,41,44,58,69,94)
# Blink ParkableString precomputed SHA-256: decoded string representation
# bytes followed by width flag (1 Latin1, 0 UTF16 LE); never records content.
SOURCE_DIGESTS=(
    ('5c96eea7ec698ede0f908cd695649c5d687cb1876a85091966ce3bd708f4b67e', '7fec0219d065e9cbc0a100ffb013d049e6d9b53da2069be92a4ce6e1e56ac569'),
    (None, '744e1b9d60746e0104cf98cdce117183a01383ce348b9f4a79fbbaca89ffd7f9'),
    ('e5dabea8a67a7075d85affb62064f1c5aefeeef9f5d5c252517599632d5e4c99', '8dd9a70d327a53743fb6125fccb6b4ec797bb62ab0e5f18f1092f6d1b8013bd0'),
    ('f89daf38278626e74b5a275be4ed0001aa2f38e372250154e581bee2da06f92a', 'ca00f61be4c9ff16549ba6129af9cff04dceceafee06d19484e720d07d6cf52c'),
    ('ada10aa88bc1871482ca998e7b9ff31f2b55bb0645fe6544d3e9800e40b8bef3', 'c327458bf7b8a5c794fd98a4130291a037328d4c4266ec0aa4ae3e3ccae76bde'),
    ('9aab81658296fcbd780762713bc82216a4f5e27ec0c6dd6ae469c64221104d66', 'd2a70d23f82fc375b7335c41902c5d95fbd91444092120b6d6e3bfbb7242e7ae'),
    ('e443f6a693155de767ff4b9973d0b4b3717c895f0ac210c46a3c01292beb0032', 'cf624795f316661789276e1a6d703d31464c5a020b194578f14803a7308f6c63'),
    (None, '0c0ed703e4063dd4917606ab3833f32fff2d168bc0c332bcbed3d543ca2a807d'),
    ('3bc86b8ea7ae643b548ec04f5635b7dd74613f87bdaa5a364f8143572ead3166', 'cc0ecfc2453f647cf57e77e67b9a4c2555d40ab211f5c6c4a4c53208567672b7'),
    ('d52419793e9a921d090509aa412dc5060b4f28bfb3f3109855a7342cab5778c8', '184a6dac4bc4f7305f5939e5b83a08bde627298400711c97ff21bbdefef189dd'),
    ('132568a31bb70a5bd23c4f479254cf9fa15086d6eae91ebe43342322edaeb84a', 'e055ddc6421ca7df77861dd724126aab810109e04a06b3ff14fcc1a38406724b'),
    ('bb53c62553fd96505d9dbaa8f713c7bf27bc95b0476fa053e6a29450214fdd03', '4c750e6fbf7b2a23676d86eb56d144f0a5022df46f84259aaf1d76d46634b2b5'),
    ('4fd6a702b080286888b9ea3116c769a89960af86ad79ec739ce0d3b2d738909e', '22336dbcdface742817cc0c3ed32e4f69f2b65396004ce1b7d120a976e605fc6'),
)
ID='fkgkibajhfbepljeaefdnfnegdcjomkh'
HEADER='X-Sandium-Ubo-Module-Streaming'

def need(x,m):
    if not x:raise ValueError(m)
def digest(x):return hashlib.sha256(x).hexdigest()
def once(s,a,b):
    need(s.count(a)==1,'source anchor drift '+repr(a[:110]));return s.replace(a,b,1)
def edit(raw,path,edits):
    need(digest(raw)==PRE[path],'exact preimage differs '+str(path));s=raw.decode();post=s
    for a,b in edits:post=once(post,a,b)
    rev=post
    for a,b in reversed(edits):rev=once(rev,b,a)
    need(rev==s,'reverse-diff mismatch '+str(path));return post.encode()

FH='BLINK_COMMON_EXPORT BASE_DECLARE_FEATURE(kScriptStreamingForNonHTTP);\n'
FHNEW=FH+'BLINK_COMMON_EXPORT BASE_DECLARE_FEATURE(kSandiumPinnedUboScopedModuleStreaming);\n'
FC='''BASE_FEATURE(kScriptStreamingForNonHTTP,
#if BUILDFLAG(IS_ANDROID)
             base::FEATURE_DISABLED_BY_DEFAULT
#else
             base::FEATURE_ENABLED_BY_DEFAULT
#endif
);
'''
FCNEW=FC+'''// Local, exact uBO background modules only. Admission requires the browser
// protocol's verified-resource marker, not the general non-HTTP feature.
BASE_FEATURE(kSandiumPinnedUboScopedModuleStreaming,
#if BUILDFLAG(IS_ANDROID)
             base::FEATURE_ENABLED_BY_DEFAULT
#else
             base::FEATURE_DISABLED_BY_DEFAULT
#endif
);
'''

# Browser existing #1926 guard is reused, not relaxed. Split tracing budget from
# exact identity so the feature can work with tracing OFF; preserve old markers.
PI='''#include <android/trace.h>
#include "extensions/browser/extension_host.h"
'''
PINEW='''#include <android/trace.h>
#include "third_party/blink/public/common/features.h"
#include "extensions/browser/extension_host.h"
'''
PG='''  if (!ATrace_isEnabled() || !context || context->IsOffTheRecord() ||
      is_web_view_request || !extension || !extension->is_extension() ||
'''
PGNEW='''  if (!context || context->IsOffTheRecord() || is_web_view_request ||
      !extension || !extension->is_extension() ||
'''
PBOUND='''  // Bound per browser process; repeated requests remain observable but cannot
  // generate unbounded trace volume. Fast path never touches installed files.
  static int remaining = 192;
  if (remaining == 0) {
    return 0;
  }
  --remaining;
  return ordinal;
}
'''
PBOUNDNEW='''  return ordinal;
}

int SandiumTraceModuleOrdinal(int ordinal) {
  if (ordinal == 0 || !ATrace_isEnabled()) {
    return 0;
  }
  // Keep the existing per-process tracing cap independent of compilation.
  static int remaining = 192;
  if (remaining == 0) {
    return 0;
  }
  --remaining;
  return ordinal;
}

int64_t SandiumPinnedModuleStreamSize(int ordinal) {
  switch (ordinal) {
'''+''.join(f'    case {o}: return {size};\n' for o,(_,size) in zip(ORDINALS,LARGE))+'''    default: return 0;
  }
}
'''
PCALLBACK='''                          [[maybe_unused]] int sandium_ordinal,
                          const ResourceInfo& resource_info) {
'''
PCALLBACKNEW='''                          [[maybe_unused]] int sandium_ordinal,
                          [[maybe_unused]] int sandium_stream_ordinal,
                          const ResourceInfo& resource_info) {
'''
PBEFORE='''    const auto& read_file_path = resource_info.file_path;
'''
PBEFORENEW='''#if BUILDFLAG(IS_ANDROID)
    if (sandium_stream_ordinal != 0) {
      // The resource-info callback may have waited while the extension or
      // background host changed. Re-check signed ownership before converting
      // the original extension URL to the file URL.
      const auto* registry = ExtensionRegistry::Get(browser_context_);
      const auto* extension = registry ? registry->enabled_extensions().GetByID(
          resource.extension_id()) : nullptr;
      if (SandiumPinnedModuleOrdinal(browser_context_, extension, request_,
                                      render_process_id_, is_web_view_request_) !=
          sandium_stream_ordinal) {
        sandium_stream_ordinal = 0;
      }
    }
#endif
'''+PBEFORE
PJOB='''    if (content_verifier && should_verify_content) {
      verify_job = ContentVerifier::CreateAndStartJobFor(
          resource.extension_id(), resource.extension_root(), extension_version,
          resource.relative_path(), content_verifier);
    }
'''
PJOBNEW=PJOB+'''
#if BUILDFLAG(IS_ANDROID)
    if (sandium_stream_ordinal != 0) {
      // This is an optimization-only admission marker, never a substitute
      // for content verification. Keep full-file checks and the original
      // verifier observer. A different/missing resource uses stock parsing.
      if (verify_job && resource_info.size ==
                            SandiumPinnedModuleStreamSize(sandium_stream_ordinal) &&
          !headers->HasHeader("X-Sandium-Ubo-Module-Streaming")) {
        headers->SetHeader("X-Sandium-Ubo-Module-Streaming",
                           base::NumberToString(sandium_stream_ordinal));
        SandiumModuleInfoMark("SandiumUbo.ModuleStream.Header",
                              sandium_stream_ordinal);
      } else {
        headers->RemoveHeader("X-Sandium-Ubo-Module-Streaming");
      }
    }
#endif
'''
PINIT='''    int sandium_ordinal = 0;
'''
PINITNEW=PINIT+'''    int sandium_stream_ordinal = 0;
'''
PSELECT='''    if (!g_test_handler) {
      sandium_ordinal = SandiumPinnedModuleOrdinal(
          browser_context_, extension.get(), request_, render_process_id_,
          is_web_view_request_);
    }
'''
PSELECTNEW='''    const bool sandium_streaming_enabled = base::FeatureList::IsEnabled(
        blink::features::kSandiumPinnedUboScopedModuleStreaming);
    if (!g_test_handler && (ATrace_isEnabled() || sandium_streaming_enabled)) {
      const int ordinal = SandiumPinnedModuleOrdinal(
          browser_context_, extension.get(), request_, render_process_id_,
          is_web_view_request_);
      sandium_ordinal = SandiumTraceModuleOrdinal(ordinal);
      if (sandium_streaming_enabled && SandiumPinnedModuleStreamSize(ordinal) > 0 &&
          !request_.headers.HasHeader(net::HttpRequestHeaders::kRange)) {
        sandium_stream_ordinal = ordinal;
      }
    }
'''
PPOST='''                       std::move(content_verifier), sandium_ordinal));
'''
PPOSTNEW='''                       std::move(content_verifier), sandium_ordinal,
                       sandium_stream_ordinal));
'''

RI='#include "base/metrics/histogram_macros.h"\n'
RINEW=RI+'''#include "base/strings/stringprintf.h"
#include "build/build_config.h"
#if BUILDFLAG(IS_ANDROID)
#include <android/trace.h>
#endif
'''
RO='#include "third_party/blink/renderer/platform/weborigin/scheme_registry.h"\n'
RONEW=RO+'#include "third_party/blink/renderer/platform/weborigin/security_origin.h"\n'
RHELP='''namespace blink {

namespace {
'''
RHELPNEW=RHELP+'''
#if BUILDFLAG(IS_ANDROID)
struct SandiumPublicModuleStream {
  const char* url;
  int ordinal;
  int64_t bytes;
};

// Thirteen >=32 KiB modules only, exact signed graph identities; no wildcard.
constexpr SandiumPublicModuleStream kSandiumLargePinnedModules[] = {
'''+''.join(f'    {{"chrome-extension://{ID}/{p}", {o}, {n}}},\n' for o,(p,n) in zip(ORDINALS,LARGE))+'''};

const SandiumPublicModuleStream* SandiumScopedStreamCandidate(
    const ResourceRequestHead& request,
    mojom::blink::ScriptType script_type) {
  if (!base::FeatureList::IsEnabled(
          features::kSandiumPinnedUboScopedModuleStreaming) ||
      base::FeatureList::IsEnabled(features::kScriptStreamingForNonHTTP) ||
      !IsMainThread() || script_type != mojom::blink::ScriptType::kModule ||
      request.HttpMethod() != "GET" ||
      !request.Url().ProtocolIs("chrome-extension") ||
      !request.RequestorOrigin() ||
      request.RequestorOrigin()->ToString() !=
          "chrome-extension://fkgkibajhfbepljeaefdnfnegdcjomkh") {
    return nullptr;
  }
  for (const auto& candidate : kSandiumLargePinnedModules) {
    if (request.Url().GetString() == candidate.url) {
      return &candidate;
    }
  }
  return nullptr;
}

bool SandiumScopedStreamingResponse(
    const SandiumPublicModuleStream* candidate,
    const ResourceResponse& response,
    size_t redirect_count) {
  return candidate && redirect_count == 0 &&
         response.HttpStatusCode() == 200 &&
         !response.WasFetchedViaServiceWorker() &&
         !response.FromSyntheticResponse() &&
         response.CurrentRequestUrl().GetString() == candidate->url &&
         response.ResponseUrl().GetString() == candidate->url &&
         response.ExpectedContentLength() == candidate->bytes &&
         MIMETypeRegistry::IsSupportedJavaScriptMIMEType(response.MimeType()) &&
         response.HttpHeaderField(AtomicString("X-Sandium-Ubo-Module-Streaming")) ==
             String::Number(candidate->ordinal);
}

void SandiumModuleStreamMark(const char* phase, int ordinal) {
  if (ATrace_isEnabled()) {
    ATrace_beginSection(base::StringPrintf("%s.%03d", phase, ordinal).c_str());
    ATrace_endSection();
  }
}
#endif
'''
RCTOR='''             !script_streaming_for_non_http_enabled) {
    DisableStreaming(ScriptStreamer::NotStreamingReason::kNotHTTP);
  }
'''
RCTORNEW='''             !script_streaming_for_non_http_enabled) {
#if BUILDFLAG(IS_ANDROID)
    if (!SandiumScopedStreamCandidate(resource_request,
                                      initial_request_script_type)) {
      DisableStreaming(ScriptStreamer::NotStreamingReason::kNotHTTP);
    }
#else
    DisableStreaming(ScriptStreamer::NotStreamingReason::kNotHTTP);
#endif
  }
'''
RBODY='''  // Checked in the constructor.
  CHECK(Url().ProtocolIsInHttpFamily() ||
        base::FeatureList::IsEnabled(features::kScriptStreamingForNonHTTP));
  CHECK(base::FeatureList::IsEnabled(features::kScriptStreaming));
'''
RBODYNEW='''  // The local candidate must be proven by the browser-authenticated response
  // before the ordinary streamer may drain any byte. Anything uncertain uses
  // the existing non-streamed path. Non-HTTP remains disabled globally.
  bool sandium_scoped_streaming = false;
#if BUILDFLAG(IS_ANDROID)
  const auto* sandium_candidate = SandiumScopedStreamCandidate(
      GetResourceRequest(), initial_request_script_type_);
  if (!Url().ProtocolIsInHttpFamily() &&
      !base::FeatureList::IsEnabled(features::kScriptStreamingForNonHTTP)) {
    if (!SandiumScopedStreamingResponse(sandium_candidate, GetResponse(),
                                       RedirectChainSize())) {
      DisableStreaming(ScriptStreamer::NotStreamingReason::kNotHTTP);
      return;
    }
    sandium_scoped_streaming = true;
  }
#endif
  CHECK(Url().ProtocolIsInHttpFamily() ||
        base::FeatureList::IsEnabled(features::kScriptStreamingForNonHTTP) ||
        sandium_scoped_streaming);
  CHECK(base::FeatureList::IsEnabled(features::kScriptStreaming));
'''
RPIPE='''  AdvanceStreamingState(StreamingState::kStreaming);
'''
RPIPENEW=RPIPE+'''#if BUILDFLAG(IS_ANDROID)
  if (sandium_scoped_streaming) {
    SandiumModuleStreamMark("SandiumUbo.ModuleStream.Pipe",
                            sandium_candidate->ordinal);
  }
#endif
'''
RTAKE='''  DisableStreaming(
      ScriptStreamer::NotStreamingReason::kSecondScriptResourceUse);
  return streamer;
'''
RTAKENEW='''#if BUILDFLAG(IS_ANDROID)
  const auto* candidate = SandiumScopedStreamCandidate(
      GetResourceRequest(), initial_request_script_type_);
  if (SandiumScopedStreamingResponse(candidate, GetResponse(),
                                     RedirectChainSize()) &&
      !streamer->IsStreamingSuppressed() &&
      streamer->GetScriptType() == v8::ScriptType::kModule) {
    SandiumModuleStreamMark("SandiumUbo.ModuleStream.Taken", candidate->ordinal);
  }
#endif
'''+RTAKE
RBG='''ScriptResource::MaybeCreateBackgroundResponseProcessorFactory() {
  if (!features::kBackgroundScriptResponseProcessor.Get()) {
'''
RBGNEW='''ScriptResource::MaybeCreateBackgroundResponseProcessorFactory() {
  // Background processor can run BEFORE ResponseReceived. The scoped local
  // exception may only use the normal gated data-pipe path, never that early
  // processor. Stock non-HTTP-disabled streams already return nullptr.
  if (!Url().ProtocolIsInHttpFamily() &&
      !base::FeatureList::IsEnabled(features::kScriptStreamingForNonHTTP)) {
    return nullptr;
  }
  if (!features::kBackgroundScriptResponseProcessor.Get()) {
'''

# Independent witness at the actual module compiler, after streamer acceptance
# and a successful CompileModule. No JS source, URL, args or cache data traced.
VINC='#include "build/build_config.h"\n'
VINCNEW=VINC+'''#include "base/containers/span.h"
#include "base/strings/stringprintf.h"
#if BUILDFLAG(IS_ANDROID)
#include <android/trace.h>
#endif
'''
VGUARD='''  ScriptStreamer* streamer = params.GetScriptStreamer();
  if (streamer) {
'''

def digest_initializer(h):
    return '{'+', '.join('0x'+h[i:i+2] for i in range(0,64,2))+'}'

VGUARDNEW='''  ScriptStreamer* streamer = params.GetScriptStreamer();
#if BUILDFLAG(IS_ANDROID)
  int sandium_verified_stream_ordinal = 0;
  if (streamer && base::FeatureList::IsEnabled(
          features::kSandiumPinnedUboScopedModuleStreaming) &&
      !base::FeatureList::IsEnabled(features::kScriptStreamingForNonHTTP) &&
      params.SourceURL().ProtocolIs("chrome-extension")) {
    // Header is an optimization hint, not a cryptographic security boundary.
    // Independently require exact decoded signed source before consuming a
    // local streamer. Reuse Blink's already-computed ParkableString SHA-256.
    // This compares the *actual* code being compiled and preserves ordinary
    // fallback if the URL, decoder width, or source does not match.
    const ParkableString& source = params.GetSourceText();
    int ordinal = 0;
    base::span<const uint8_t> expected_digest;
'''+''.join(f'    if (params.SourceURL().GetString() ==\n        "chrome-extension://{ID}/{p}") {{\n      ordinal = {o};\n'+
   (f'      static constexpr uint8_t kLatin1[] =\n          {digest_initializer(h8)};\n' if h8 else '')+
   f'      static constexpr uint8_t kUtf16[] =\n          {digest_initializer(h16)};\n      if (!source.IsNull()) {{\n        expected_digest = source.Is8Bit() ? '+('base::span<const uint8_t>(kLatin1)' if h8 else 'base::span<const uint8_t>()')+' : base::span<const uint8_t>(kUtf16);\n      }\n    }\n' for o,(p,n),(h8,h16) in zip(ORDINALS,LARGE,SOURCE_DIGESTS))+'''    if (ordinal != 0) {
      bool digest_matches = false;
      if (expected_digest.size() == kSha256Bytes) {
        const auto digest_holder = source.Digest();
        const auto& actual_digest = digest_holder.Get();
        // Both sizes are checked; the WTF Vector-to-span conversion keeps
        // the exact source digest's storage lifetime and bounds.
        digest_matches = base::span(actual_digest) == expected_digest;
      }
      if (digest_matches) {
        sandium_verified_stream_ordinal = ordinal;
      } else {
        // Same fully loaded source still follows the normal non-streaming
        // compile path. Never execute a mismatched stream as the exact pin.
        streamer = nullptr;
        if (ATrace_isEnabled()) {
          ATrace_beginSection(base::StringPrintf(
              "SandiumUbo.ModuleStream.DigestRejected.%03d", ordinal).c_str());
          ATrace_endSection();
        }
      }
    }
  }
#endif
  if (streamer) {
'''
VANCHOR='''    script = v8::ScriptCompiler::CompileModule(
        isolate->GetCurrentContext(), streamer->Source(v8::ScriptType::kModule),
        code, origin);
'''
VNEW=VANCHOR+'''#if BUILDFLAG(IS_ANDROID)
    if (!script.IsEmpty() && sandium_verified_stream_ordinal != 0 &&
        ATrace_isEnabled()) {
      ATrace_beginSection(base::StringPrintf(
          "SandiumUbo.ModuleStream.Compile.%03d",
          sandium_verified_stream_ordinal).c_str());
      ATrace_endSection();
    }
#endif
'''

EDITS={FEATURE_H:[(FH,FHNEW)],FEATURE_CC:[(FC,FCNEW)],PROTOCOL:[(PI,PINEW),(PG,PGNEW),(PBOUND,PBOUNDNEW),(PCALLBACK,PCALLBACKNEW),(PBEFORE,PBEFORENEW),(PJOB,PJOBNEW),(PINIT,PINITNEW),(PSELECT,PSELECTNEW),(PPOST,PPOSTNEW)],RESOURCE:[(RI,RINEW),(RO,RONEW),(RHELP,RHELPNEW),(RCTOR,RCTORNEW),(RBODY,RBODYNEW),(RPIPE,RPIPENEW),(RTAKE,RTAKENEW),(RBG,RBGNEW)],V8:[(VINC,VINCNEW),(VGUARD,VGUARDNEW),(VANCHOR,VNEW)]}

def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('invalid input accepted')

def validate_graph(stage,crx):
    need(digest(stage.read_bytes())==GRAPH_STAGE_SHA,'graph stage drift');data=runpy.run_path(str(stage));paths=data['PATHS'];need(len(paths)==96,'wrong graph size')
    need(digest(crx.read_bytes())==CRX_SHA,'wrong public CRX')
    with zipfile.ZipFile(crx) as z:
        actual=tuple((p,z.getinfo(p).file_size) for p in paths if z.getinfo(p).file_size>=32768)
        ords=tuple(paths.index(p)+1 for p,n in LARGE)
        need(actual==LARGE and ords==ORDINALS,'large graph size/order/ordinal drift '+repr((actual,ords)))
        need(sum(n for _,n in LARGE)==1106269 and len(LARGE)==13,'unexpected streaming scope')
        for (name,_),(h8,h16) in zip(LARGE,SOURCE_DIGESTS):
            t=z.read(name).decode('utf-8-sig')
            expect8=digest(t.encode('latin-1')+b'\1') if all(ord(c)<256 for c in t) else None
            expect16=digest(t.encode('utf-16-le')+b'\0')
            need((h8,h16)==(expect8,expect16),'exact signed decoded digest drift')
            need(digest((t+'!').encode('utf-16-le')+b'\0')!=h16,'changed source accepted')
            need(digest(t.encode('utf-16-le')+b'\1')!=h16,'wrong-width digest accepted')
        print('13 exact signed decoded-source digest pairs + 26 modified-source/width negatives PASS')
    return data

def model_tests():
    x=dict(feature=True,global_nonhttp=False,exact_url=True,module=True,main=True,origin=True,identity=True,owned=True,verifier=True,range=False,full_size=True,verified_header=True,status=200,js_mime=True,redirect=False,service_worker=False,synthetic=False,existing_header=False,streaming_allowed=True,streaming_global=True,valid_pipe=True)
    def allow(**kw):
        y={**x,**kw};return all(y[k] for k in ('feature','exact_url','module','main','origin','identity','owned','verifier','full_size','verified_header','js_mime','streaming_allowed','streaming_global','valid_pipe')) and not any(y[k] for k in ('global_nonhttp','range','redirect','service_worker','synthetic','existing_header')) and y['status']==200
    need(allow(),'positive scenario');n=0
    for k,v in x.items():
        if k=='status':need(not allow(status=206) and not allow(status=304),'non200 admitted');n+=2
        else:need(not allow(**{k:not v}),'guard rejected '+k);n+=1
    print(f'{n} modeled negative guards and positive scoped streaming path PASS; native compile/device validation required')

def main():
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);a.add_argument('--self-test',action='store_true');a.add_argument('--graph-stage',type=Path);a.add_argument('--crx',type=Path);a.add_argument('--public-root',type=Path);args=a.parse_args()
    if args.self_test:
        need(args.graph_stage and args.crx and args.public_root,'self-test requires exact #1926 stage, public CRX, original M158 source root');data=validate_graph(args.graph_stage,args.crx)
        def read(p):
            key='m158__'+str(p).replace('\\','__').replace('/','__');q=args.root/key
            if not q.is_file():q=args.public_root/key
            return q.read_bytes()
        raw={p:read(p) for p in EDITS};raw[PROTOCOL]=data['transform_protocol'](raw[PROTOCOL]);model_tests()
    else:
        need(digest((args.root/PIN).read_bytes())==PIN_SHA,'exact runtime uBO pin mismatch')
        for p in EDITS:need((args.root/p).is_file() and not (args.root/p).is_symlink(),'invalid input file '+str(p))
        raw={p:(args.root/p).read_bytes() for p in EDITS}
    post={p:edit(raw[p],p,edits) for p,edits in EDITS.items()}
    # Chromium existing feature disabled on Android remains exactly unchanged.
    need(FC.encode() in post[FEATURE_CC],'global nonHTTP feature changed')
    # Streaming only changes scope/transport, never resource verification or CSP.
    need(PJOB.encode() in post[PROTOCOL],'stock verifier job not retained')
    need(b'base::span(actual_digest) == expected_digest' in post[V8] and b'expected_digest.size() == kSha256Bytes' in post[V8] and b'expected_digest[i]' not in post[V8] and b'const uint8_t* expected_digest' not in post[V8],'unbounded digest comparison')
    need(post[V8].count(b'base::span<const uint8_t>(kUtf16)')==13 and post[V8].count(b'base::span<const uint8_t>(kLatin1)')==11 and post[V8].count(b'base::span<const uint8_t>()')==2,'digest span width coverage changed')
    for marker in (b'SandiumUbo.ModuleStream.Header',b'SandiumUbo.ModuleStream.Pipe',b'SandiumUbo.ModuleStream.Taken',b'SandiumUbo.ModuleStream.Compile',b'SandiumUbo.ModuleStream.DigestRejected'):
        need(any(marker in b for b in post.values()),'missing marker')
    if args.self_test:
        for p in EDITS:reject(lambda p=p:edit(raw[p]+b'\n',p,EDITS[p]));reject(lambda p=p:edit(post[p],p,EDITS[p]))
        print('10 exact source drift/double-stage negatives, exact reverse diffs: PASS')
    else:
        for p,b in post.items():(args.root/p).write_bytes(b)
    for p,b in post.items():print('SANDIUM_SCOPED_UBO_MODULE_STREAMING',p,digest(raw[p]),digest(b))
if __name__=='__main__':main()
