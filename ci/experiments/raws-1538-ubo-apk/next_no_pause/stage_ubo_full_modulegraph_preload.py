#!/usr/bin/env python3
"""#1925 follow-on diagnostic: full, exact static signed uBO 1.78.0 graph preload.
No CRX bytes/signing, protection, requests outside pinned background, task
priority, permission/CSP/content verification or module evaluation changes.
Disable SandiumPinnedUboFullModuleGraphPreload to restore #1925 single preload.
Optional metadata-only trace records fixed public module ordinal + enqueue,
worker execution, reply after exact signed uBO background process admission.
No URLs/paths/keys, no profile data, no extra global trace category required.
Run after stage_pinned_ubo_modulepreload.py. Native build and device QA required.
"""
from pathlib import Path
from hashlib import sha256
import argparse, json, re, runpy, subprocess, zipfile

CHROME = Path('chrome/browser/chrome_content_browser_client.cc')
PROTOCOL = Path('extensions/browser/extension_protocols.cc')
PIN = Path('extensions/browser/raws_pinned_ubo.h')
PIN_SHA = '504738ffc9c04a764d4224dc09d0232018c6ac72f07739656a819ed063782b7e'
CRX_SHA = '5f2c1669a1307f2f9dbac6ff1473dab1f014ddf44cb0a460084a3dd006878d14'
OLD_CLASS_SHA = 'dfa0b63f9f546ff377debb7f3d0121b3fc5d7aef74026f99fbb0b233c0050d4c'
OLD_HOOK_SHA = '1d761b3e867132b1583e1cccdefbb2ec9808627c2f1e101f164b0e27052ba015'
PROTOCOL_SHA = '4f61dec96aadd183c9a5951a7a736e64188228ac90322761e4de5ef8805469d2'
GRAPH_SHA = 'f327ae79cd02c3ab60effe7cef3d330262d4a669fe38cdc3bc719b16a561a982' # sorted paths, LF after each

# BFS order, alphabetic within each depth; generated from SourceTextModule.moduleRequests.
DEPTH_GROUPS = (
'''js/start.js''',
'''js/assets.js
js/background.js
js/cachestorage.js
js/commands.js
js/console.js
js/contextmenu.js
js/filtering-engines.js
js/messaging.js
js/redirect-engine.js
js/reverselookup.js
js/scriptlet-filtering.js
js/static-ext-filtering.js
js/static-net-filtering.js
js/storage.js
js/tab.js
js/traffic.js
js/ublock.js
js/utils.js
js/vapi-background-ext.js
js/vapi-background.js
js/vapi-common.js
js/vapi-contexts.js''',
'''js/biditrie.js
js/broadcast.js
js/cosmetic-filtering.js
js/dynamic-net-filtering.js
js/filtering-context.js
js/hnswitches.js
js/hntrie.js
js/html-filtering.js
js/httpheader-filtering.js
js/i18n.js
js/logger.js
js/make-scriptlets.js
js/pagestore.js
js/publicsuffix.js
js/redirect-resources.js
js/regex-analyzer.js
js/resources/scriptlets.js
js/s14e-serializer.js
js/scriptlet-filtering-core.js
js/static-filtering-io.js
js/static-filtering-parser.js
js/tasks.js
js/text-encode.js
js/text-utils.js
js/trusted-sites.js
js/trusted-tokens.js
js/uri-utils.js
js/url-net-filtering.js
js/urlskip.js
js/vapi-network.js
js/vapi-scripting.js
js/vapi-toolbar.js
js/webext.js
lib/punycode.js
lib/regexanalyzer/regex.js''',
'''js/arglist-parser.js
js/jsonpath.js
js/make-utils.js
js/mrucache.js
js/resources/abort-current-script.js
js/resources/attribute.js
js/resources/base.js
js/resources/cookie.js
js/resources/create-html.js
js/resources/href-sanitizer.js
js/resources/json-edit.js
js/resources/json-prune.js
js/resources/localstorage.js
js/resources/noeval.js
js/resources/object-prune.js
js/resources/prevent-addeventlistener.js
js/resources/prevent-bab.js
js/resources/prevent-clipboard-write.js
js/resources/prevent-dialog.js
js/resources/prevent-fetch.js
js/resources/prevent-innerHTML.js
js/resources/prevent-navigation.js
js/resources/prevent-settimeout.js
js/resources/prevent-xhr.js
js/resources/proxy-apply.js
js/resources/replace-argument.js
js/resources/run-at.js
js/resources/safe-self.js
js/resources/set-constant.js
js/resources/spoof-css.js
js/resources/stack-trace.js
js/resources/utils.js
js/resources/vod.js
js/safe-replace.js
js/static-ext-filtering-db.js
lib/csstree/css-tree.js''',
'''js/resources/parse-replace.js
js/resources/shared.js''',
)
GRAPH = [(p,d) for d, g in enumerate(DEPTH_GROUPS) for p in g.splitlines()]
PATHS = [p for p,d in GRAPH]
LINKS = [f'</{p}>; rel=modulepreload; as=script' for p in PATHS]
HEADER = ', '.join(LINKS)

def digest(x):return sha256(x).hexdigest()
def require(ok, reason):
    if not ok:raise ValueError(reason)
def once(s,a,b):
    require(s.count(a)==1,'bad source anchor '+repr(a[:100]))
    return s.replace(a,b,1)
def apply_edits(s, edits):
    original=s
    for a,b in edits:s=once(s,a,b)
    check=s
    for a,b in reversed(edits):check=once(check,b,a)
    require(check==original,'reverse delta must equal preimage')
    return s

def verify_paths(graph):
    paths=[p for p,d in graph]
    require(len(paths)==96 and len(set(paths))==96,'unexpected graph size/duplicate')
    require([sum(d==k for p,d in graph) for k in range(5)]==[1,22,35,36,2], 'depth distribution changed')
    require(all(re.fullmatch(r'(?:js|lib)/[A-Za-z0-9_./-]+\.js', p) and all(x not in ('','.','..') for x in p.split('/')) for p in paths),'unsafe resource path')
    require(digest(('\n'.join(sorted(paths))+'\n').encode())==GRAPH_SHA,'graph digest mismatch')
    require(graph==GRAPH,'graph order/depth mismatch')
    require(HEADER.isascii() and len(HEADER)<8192 and len(LINKS)==96,'Link header bound')

OLD_FEATURE='''BASE_FEATURE(kSandiumPinnedUboBackgroundModulePreload,
             base::FEATURE_ENABLED_BY_DEFAULT);
'''
NEW_FEATURE='''
// Exact publisher-signed 1.78.0 static graph. Experimental rollback restores
// the existing single-module #1925 feature; no priority or execution changes.
BASE_FEATURE(kSandiumPinnedUboFullModuleGraphPreload,
             base::FEATURE_ENABLED_BY_DEFAULT);

constexpr char kSandiumPinnedUboFullModuleGraphLink[] =
'''+ '\n'.join('    "'+x+(', ' if i+1<len(LINKS) else '')+'"' for i,x in enumerate(LINKS)) + ';\nstatic_assert(sizeof(kSandiumPinnedUboFullModuleGraphLink) <= 8192);\n'
OLD_HEADER='''    response_head->headers->SetHeader(
        "Link", "</js/start.js>; rel=modulepreload; as=script");
    if (ATrace_isEnabled()) {
      ATrace_beginSection("SandiumUbo.ModulePreloadHeader");
      ATrace_endSection();
    }
'''
NEW_HEADER='''    const bool full_graph = base::FeatureList::IsEnabled(
        kSandiumPinnedUboFullModuleGraphPreload);
    response_head->headers->SetHeader(
        "Link", full_graph ? kSandiumPinnedUboFullModuleGraphLink
                           : "</js/start.js>; rel=modulepreload; as=script");
    if (ATrace_isEnabled()) {
      ATrace_beginSection("SandiumUbo.ModulePreloadHeader");
      ATrace_endSection();
      if (full_graph) {
        ATrace_beginSection("SandiumUbo.FullModuleGraphHeader.096");
        ATrace_endSection();
      }
    }
'''
START_CLASS='#if BUILDFLAG(IS_ANDROID) && BUILDFLAG(ENABLE_EXTENSIONS_CORE)\nnamespace {\n\n'+OLD_FEATURE
END_CLASS='std::vector<std::unique_ptr<blink::URLLoaderThrottle>>\nChromeContentBrowserClient::CreateURLLoaderThrottles('
HOOK_START='#if BUILDFLAG(IS_ANDROID) && BUILDFLAG(ENABLE_EXTENSIONS_CORE)\n  if (auto sandium_ubo_preload = MaybePinnedUboModulePreload('

def transform_chrome(raw):
    s=raw.decode('utf-8')
    require(s.count(START_CLASS)==1 and s.count(END_CLASS)==1,'unexpected #1925 class boundaries')
    start=s.index(START_CLASS);end=s.index(END_CLASS,start)
    require(digest(s[start:end].encode())==OLD_CLASS_SHA,'#1925 pinned background throttle guard drift')
    require(s.count(HOOK_START)==1,'#1925 hook missing/drifted')
    hstart=s.index(HOOK_START);hend=s.index('#endif\n',hstart)+len('#endif\n')
    require(digest(('\n'+s[hstart:hend]).encode())==OLD_HOOK_SHA,'#1925 scoped hook drift')
    require('SandiumPinnedUboFullModuleGraphPreload' not in s,'already staged')
    return apply_edits(s, [(OLD_FEATURE,OLD_FEATURE+NEW_FEATURE),(OLD_HEADER,NEW_HEADER)]).encode()

INC_ANCHOR='#include "build/build_config.h"\n'
INC='''#if BUILDFLAG(IS_ANDROID)
#include <android/trace.h>
#include "extensions/browser/extension_host.h"
#include "extensions/browser/process_manager.h"
#include "extensions/browser/raws_pinned_ubo.h"
#include "extensions/common/mojom/manifest.mojom-shared.h"
#endif
'''
HELP_ANCHOR='ResourceInfo ReadResourceInfo(const extensions::ExtensionResource& resource,\n'
HELP='''#if BUILDFLAG(IS_ANDROID)
// Stable public-resource ordinals only, not URLs or installed/profile paths.
constexpr std::string_view kSandiumUboStaticModulePaths[] = {
'''+ '\n'.join('    "/'+p+'",' for p in PATHS) + '''
};

// Scope to already-approved same-origin requests in the actual persistent
// pinned background renderer process. A process may host other extension
// contexts; this proves process ownership, not JavaScript callsite ownership.
int SandiumPinnedModuleOrdinal(content::BrowserContext* context,
                               const Extension* extension,
                               const network::ResourceRequest& request,
                               content::ChildProcessId render_process_id,
                               bool is_web_view_request) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  if (!ATrace_isEnabled() || !context || context->IsOffTheRecord() ||
      is_web_view_request || !extension || !extension->is_extension() ||
      extension->id() != raws_pinned_ubo::kExtensionId ||
      extension->manifest_version() != 2 ||
      extension->version().GetString() != raws_pinned_ubo::kVersion ||
      extension->public_key() != raws_pinned_ubo::kSigningPublicKey ||
      !BackgroundInfo::HasPersistentBackgroundPage(extension) ||
      !(extension->location() == mojom::ManifestLocation::kInternal ||
        (extension->location() == mojom::ManifestLocation::kExternalPref &&
         extension->was_installed_by_default())) ||
      request.method != "GET" ||
      request.destination != network::mojom::RequestDestination::kScript ||
      !request.url.SchemeIs(kExtensionScheme) ||
      request.url.host() != raws_pinned_ubo::kExtensionId ||
      request.url.has_query() || request.url.has_ref() ||
      !request.request_initiator ||
      !request.request_initiator->IsSameOriginWith(
          url::Origin::Create(request.url))) {
    return 0;
  }
  int ordinal = 0;
  bool matched = false;
  for (std::string_view expected : kSandiumUboStaticModulePaths) {
    ++ordinal;
    if (request.url.path() == expected) {
      matched = true;
      break;
    }
  }
  if (!matched) {
    return 0;
  }
  auto* registry = ExtensionRegistry::Get(context);
  if (!registry ||
      !registry->enabled_extensions().Contains(extension->id()) ||
      !registry->ready_extensions().Contains(extension->id())) {
    return 0;
  }
  const auto* process = content::RenderProcessHost::FromID(render_process_id);
  auto* manager = ProcessManager::Get(context);
  auto* host = manager ? manager->GetBackgroundHostForExtension(extension->id())
                       : nullptr;
  if (!host || host->browser_context() != context ||
      host->initial_url() != BackgroundInfo::GetBackgroundURL(extension) ||
      !process || host->render_process_host() != process) {
    return 0;
  }
  // Bound per browser process; repeated requests remain observable but cannot
  // generate unbounded trace volume. Fast path never touches installed files.
  static int remaining = 192;
  if (remaining == 0) {
    return 0;
  }
  --remaining;
  return ordinal;
}

void SandiumModuleInfoMark(const char* phase, int ordinal) {
  if (ordinal > 0 && ATrace_isEnabled()) {
    ATrace_beginSection(base::StringPrintf("%s.%03d", phase, ordinal).c_str());
    ATrace_endSection();
  }
}
#endif

'''
WRAPPER_ANCHOR='''    const auto& read_file_path = resource_info.file_path;
'''
WRAPPER_INSERT='''#if BUILDFLAG(IS_ANDROID)
    SandiumModuleInfoMark("SandiumUbo.ModuleInfo.Reply", sandium_ordinal);
#endif

'''
CALLBACK_OLD='''                          scoped_refptr<ContentVerifier> content_verifier,
                          const ResourceInfo& resource_info) {
'''
CALLBACK_NEW='''                          scoped_refptr<ContentVerifier> content_verifier,
                          [[maybe_unused]] int sandium_ordinal,
                          const ResourceInfo& resource_info) {
'''
OLD_TASK='''    base::ThreadPool::PostTaskAndReplyWithResult(
        FROM_HERE, {base::MayBlock()},
        base::BindOnce(&ReadResourceInfo, resource, directory_path),
        base::BindOnce(&ExtensionURLLoader::OnResourceInfoRead,
                       weak_ptr_factory_.GetWeakPtr(), resource,
                       extension->version(), std::move(headers),
                       std::move(content_verifier)));
'''
NEW_TASK='''    int sandium_ordinal = 0;
    auto read_resource_info =
        base::BindOnce(&ReadResourceInfo, resource, directory_path);
#if BUILDFLAG(IS_ANDROID)
    if (!g_test_handler) {
      sandium_ordinal = SandiumPinnedModuleOrdinal(
          browser_context_, extension.get(), request_, render_process_id_,
          is_web_view_request_);
    }
    if (sandium_ordinal != 0) {
      SandiumModuleInfoMark("SandiumUbo.ModuleInfo.Enqueue", sandium_ordinal);
      read_resource_info = base::BindOnce(
          [](const extensions::ExtensionResource& resource,
             const base::FilePath& directory_path, int ordinal) {
            const bool tracing = ATrace_isEnabled();
            if (tracing) {
              ATrace_beginSection(base::StringPrintf(
                  "SandiumUbo.ModuleInfo.Worker.%03d", ordinal).c_str());
            }
            auto result = ReadResourceInfo(resource, directory_path);
            if (tracing) {
              ATrace_endSection();
            }
            return result;
          },
          resource, directory_path, sandium_ordinal);
    }
#endif
    base::ThreadPool::PostTaskAndReplyWithResult(
        FROM_HERE, {base::MayBlock()}, std::move(read_resource_info),
        base::BindOnce(&ExtensionURLLoader::OnResourceInfoRead,
                       weak_ptr_factory_.GetWeakPtr(), resource,
                       extension->version(), std::move(headers),
                       std::move(content_verifier), sandium_ordinal));
'''

def transform_protocol(raw):
    require(digest(raw)==PROTOCOL_SHA, 'extension protocol preimage != pinned M158')
    s=raw.decode('utf-8')
    require('SandiumPinnedModuleOrdinal' not in s,'already staged')
    return apply_edits(s,[(INC_ANCHOR,INC_ANCHOR+INC),(HELP_ANCHOR,HELP+HELP_ANCHOR),(CALLBACK_OLD,CALLBACK_NEW),(WRAPPER_ANCHOR,WRAPPER_INSERT+WRAPPER_ANCHOR),(OLD_TASK,NEW_TASK)]).encode()

NODE_PARSE=r'''const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path').posix;
const sources=JSON.parse(fs.readFileSync(0,'utf8'));const depths=new Map([['js/start.js',0]]),queue=['js/start.js'];
for(let i=0;i<queue.length;i++){
 const n=queue[i],m=new vm.SourceTextModule(sources[n]);
 for(const r of m.moduleRequests){
  if(!/^\.\.?\//.test(r.specifier)||r.specifier.includes('?')||r.specifier.includes('#')||Object.keys(r.attributes).length||r.phase!=='evaluation')throw Error('unsupported static module request');
  const dest=path.normalize(path.join(path.dirname(n),r.specifier));
  if(!dest.endsWith('.js')||!Object.hasOwn(sources,dest))throw Error('missing module');
  if(!depths.has(dest)){depths.set(dest,depths.get(n)+1);queue.push(dest);}
 }
}
console.log(JSON.stringify([...depths].sort((a,b)=>a[1]-b[1]||(a[0]<b[0]?-1:1))));'''

def verify_crx(crx,node,baseline):
    raw=crx.read_bytes();require(len(raw)==4437751 and digest(raw)==CRX_SHA,'publisher CRX mismatch')
    baseline['verify_crx'](crx)
    with zipfile.ZipFile(crx) as z:
        names=z.namelist(); require(len(set(names))==len(names),'duplicate CRX members')
        sources={n:z.read(n).decode('utf-8-sig') for n in names if n.endswith('.js')}
        result=subprocess.run([node,'--experimental-vm-modules','-e',NODE_PARSE],input=json.dumps(sources),text=True,capture_output=True,check=True,timeout=45)
        parsed=[tuple(x) for x in json.loads(result.stdout)]
        verify_paths(parsed)
        print('Exact JS parser (no link/evaluation), 96 modules /',sum(len(z.read(p)) for p in PATHS),'bytes; depths 1/22/35/36/2; digest',GRAPH_SHA,'header bytes',len(HEADER))
    require(crx.read_bytes()==raw,'CRX byte preservation failed')

def check_source_invariants(chrome, protocol):
    require(chrome.count(b'SandiumUbo.FullModuleGraphHeader.096')==1,'full header marker')
    require(chrome.count(b'"Link", full_graph ?')==1,'feature branch')
    require(chrome.count(b'response_head->headers->HasHeader("Link")')==1,'existing link guard')
    require(chrome.count(b'redirected_ || response_url != expected_url_')==1,'wrong url/redirect guard')
    require(protocol.count(b'FROM_HERE, {base::MayBlock()}, std::move(read_resource_info)')==1,'unchanged scheduling')
    require(protocol.count(b'auto result = ReadResourceInfo(resource, directory_path);')==1,'one worker execution')
    require(protocol.count(b'ATrace_beginSection(base::StringPrintf(\n                  "SandiumUbo.ModuleInfo.Worker.%03d", ordinal)')==1,'worker marker')
    require(protocol.count(b'SandiumUbo.ModuleInfo.Enqueue')==1 and protocol.count(b'SandiumUbo.ModuleInfo.Reply')==1,'queue/reply markers')
    require(b'base::TaskPriority::' not in protocol,'unexpected priority change')

def reject(call):
    try:call()
    except ValueError:return
    raise AssertionError('negative accepted')

def main():
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);a.add_argument('--self-test',action='store_true');a.add_argument('--baseline-stage',type=Path);a.add_argument('--crx',type=Path);a.add_argument('--node',default='node');args=a.parse_args()
    verify_paths(GRAPH)
    if args.self_test:
        require(args.baseline_stage and args.crx,'self test needs #1925 baseline stage and exact CRX')
        baseline=runpy.run_path(str(args.baseline_stage));verify_crx(args.crx,args.node,baseline);baseline['selftest']()
        read=lambda p:(args.root/('m158__'+str(p).replace('\\','__').replace('/','__'))).read_bytes()
        chrome_pre=baseline['transform'](read(CHROME));protocol_pre=read(PROTOCOL)
    else:
        for r in (CHROME,PROTOCOL,PIN):
            f=args.root/r;require(f.is_file() and not f.is_symlink(),'non-regular source '+str(r))
        require(digest((args.root/PIN).read_bytes())==PIN_SHA,'runtime publisher pin changed')
        chrome_pre=(args.root/CHROME).read_bytes();protocol_pre=(args.root/PROTOCOL).read_bytes()
    chrome_post=transform_chrome(chrome_pre);protocol_post=transform_protocol(protocol_pre);check_source_invariants(chrome_post,protocol_post)
    if args.self_test:
        reject(lambda:transform_chrome(chrome_pre.replace(b'!navigation_id ||',b'navigation_id ||',1)))
        reject(lambda:transform_chrome(chrome_pre.replace(b'redirected_ || response_url',b'false || response_url',1)))
        reject(lambda:transform_chrome(chrome_pre.replace(b'HasHeader("Link")',b'HasHeader("Other")',1)))
        reject(lambda:transform_chrome(chrome_post))
        reject(lambda:transform_protocol(protocol_pre+b'\n'))
        reject(lambda:transform_protocol(protocol_post))
        reject(lambda:verify_paths(GRAPH[:-1]));reject(lambda:verify_paths(GRAPH[:-1]+[GRAPH[0]]));reject(lambda:verify_paths(GRAPH[:-1]+[('https://unrelated.com/x.js',4)]));reject(lambda:verify_paths(GRAPH[:-1]+[('js/../secret.js',4)]));reject(lambda:verify_paths(list(reversed(GRAPH))))
        print('11 negative source/graph tests, baseline guards and exact reverse-diff: PASS; native/device verification required')
    else:
        (args.root/CHROME).write_bytes(chrome_post);(args.root/PROTOCOL).write_bytes(protocol_post)
    print('SANDIUM_UBO_FULL_MODULEGRAPH',digest(chrome_pre),digest(chrome_post),digest(protocol_pre),digest(protocol_post))

if __name__=='__main__':main()
