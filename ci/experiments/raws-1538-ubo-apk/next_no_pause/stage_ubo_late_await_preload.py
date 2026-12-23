#!/usr/bin/env python3
"""Exact #1932 signed uBO 1.78.2 late-await resource hints (experimental).
Run after stage_reviewed_ubo_1782_migration.py. Does not touch CRX bytes,
listener readiness, suspension, cache/list state, permissions or other URLs.
Toggle SandiumPinnedUboLateAwaitPreload independently of the existing root hint.
"""
from pathlib import Path
from hashlib import sha256
import argparse, json, zipfile

CHROME = 'chrome/browser/chrome_content_browser_client.cc'
PIN = 'extensions/browser/raws_pinned_ubo.h'
PRE = '9bcb393d9ee657c8a7afa7ccca8dbe81b660906734ddb7bc34ec7fa5dba93c40'
PIN_SHA = 'b3a286d2e47716a0420daeafa051f37b3eb33f42533734552b49cf226ddba5cc'
CRX_SHA = 'c72ff916ad89b734a95c9b958306a2433c70456dacc0665036939904e7815590'
RESOURCES = {
    'js/scriptlet-begin.template.js': '65431ac25935b36c12f0f60c4d0c64bb260210c440f2a703dfe687e8b9f790b8',
    'js/scriptlet.template.js': '5e21dc810f09e4e29503cb8e554cc67fcd9662612894735e7b569f309e241c3b',
    'js/scriptlet-end.template.js': '4ce731ec3fc9421c085470bf3484947b22ada5b2446e44e6b6e1bd229bb33959',
    'lib/publicsuffixlist/publicsuffixlist.js': '282288bb44a4fd0a8cf2157ab64ea82963820cce4e7fd5483ecdd266e6755eeb',
}

ROOT_LINK = '</js/start.js>; rel=modulepreload; as=script'
TEMPLATE_LINKS = [f'</{p}>; rel=preload; as=fetch; crossorigin=anonymous' for p in list(RESOURCES)[:3]]
PSL_LINK = '</lib/publicsuffixlist/publicsuffixlist.js>; rel=modulepreload; as=script; crossorigin=anonymous'
FULL_LINKS = ', '.join([ROOT_LINK, *TEMPLATE_LINKS, PSL_LINK])

EDITS = (
('''BASE_FEATURE(kSandiumPinnedUboBackgroundModulePreload,
             base::FEATURE_ENABLED_BY_DEFAULT);''', '''BASE_FEATURE(kSandiumPinnedUboBackgroundModulePreload,
             base::FEATURE_ENABLED_BY_DEFAULT);
BASE_FEATURE(kSandiumPinnedUboLateAwaitPreload,
             base::FEATURE_ENABLED_BY_DEFAULT);'''),
('''  explicit SandiumPinnedUboModulePreloadThrottle(const GURL& expected_url)
      : expected_url_(expected_url) {}''', '''  SandiumPinnedUboModulePreloadThrottle(const GURL& expected_url,
                                       bool late_await_preload)
      : expected_url_(expected_url), late_await_preload_(late_await_preload) {}'''),
('''    // Relative URL is resolved against the already-verified extension root.
    // Never add any origins, credentials, scripts, or content bytes.
    response_head->headers->SetHeader(
        "Link", "</js/start.js>; rel=modulepreload; as=script");''', '''    // Relative URLs resolve against the already-verified extension root. Use
    // the same request mode and credentials as the exact signed 1.78.2 default
    // fetch() calls and dynamic import. No script executes via these hints.
    // The Chromium distribution uses the JS fallback PSL implementation.
    if (late_await_preload_) {
      response_head->headers->SetHeader(
          "Link", "</js/start.js>; rel=modulepreload; as=script, "
                  "</js/scriptlet-begin.template.js>; rel=preload; as=fetch; "
                  "crossorigin=anonymous, "
                  "</js/scriptlet.template.js>; rel=preload; as=fetch; "
                  "crossorigin=anonymous, "
                  "</js/scriptlet-end.template.js>; rel=preload; as=fetch; "
                  "crossorigin=anonymous, "
                  "</lib/publicsuffixlist/publicsuffixlist.js>; "
                  "rel=modulepreload; as=script; crossorigin=anonymous");
      if (ATrace_isEnabled()) {
        ATrace_beginSection("SandiumUbo.LateAwaitPreloadHeader");
        ATrace_endSection();
      }
    } else {
      response_head->headers->SetHeader(
          "Link", "</js/start.js>; rel=modulepreload; as=script");
    }'''),
(''' private:
  const GURL expected_url_;
  bool redirected_ = false;''', ''' private:
  const GURL expected_url_;
  const bool late_await_preload_;
  bool redirected_ = false;'''),
('''  return std::make_unique<SandiumPinnedUboModulePreloadThrottle>(request.url);''', '''  return std::make_unique<SandiumPinnedUboModulePreloadThrottle>(
      request.url,
      extension->version().GetString() == extensions::raws_pinned_ubo::kVersion &&
          base::FeatureList::IsEnabled(kSandiumPinnedUboLateAwaitPreload));'''),
)

def digest(data): return sha256(data).hexdigest()
def need(cond, message):
    if not cond: raise ValueError(message)
def once(s,a,b):
    need(s.count(a) == 1, 'exact source anchor mismatch: '+repr(a[:100]))
    return s.replace(a,b,1)

def transform(raw):
    need(digest(raw)==PRE,'wrong exact #1932 postimage')
    s=raw.decode(); out=s
    for a,b in EDITS: out=once(out,a,b)
    reverse=out
    for a,b in reversed(EDITS): reverse=once(reverse,b,a)
    need(reverse==s,'transform not exactly reversible')
    need(out.count('SandiumUbo.LateAwaitPreloadHeader')==1,'missing trace marker')
    need(len(FULL_LINKS) < 512 and len(set(RESOURCES)) == 4,'bad header')
    return out.encode()


PROTOCOL = 'extensions/browser/extension_protocols.cc'
PROTOCOL_PRE = '4f61dec96aadd183c9a5951a7a736e64188228ac90322761e4de5ef8805469d2'
PROTOCOL_INC = '''#include "build/build_config.h"
'''
PROTOCOL_NEW_INC = PROTOCOL_INC + '''#if BUILDFLAG(IS_ANDROID)
#include <android/trace.h>
#include "extensions/browser/extension_host.h"
#include "extensions/browser/process_manager.h"
#include "extensions/browser/raws_pinned_ubo.h"
#include "extensions/common/mojom/manifest.mojom-shared.h"
#endif
'''
PROTOCOL_HELP_ANCHOR = 'ResourceInfo ReadResourceInfo(const extensions::ExtensionResource& resource,\n'
PROTOCOL_HELP = '''#if BUILDFLAG(IS_ANDROID)
// Optional trace-only witness for actual admitted file-loader requests. Never
// modify the resource, protocol, CSP, verifier, cache or loader sequence.
void SandiumMarkLateAwaitResource(content::BrowserContext* context,
                                  const Extension* extension,
                                  const network::ResourceRequest& request,
                                  content::ChildProcessId render_process_id,
                                  bool is_web_view_request) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  if (!ATrace_isEnabled() || !context || context->IsOffTheRecord() ||
      is_web_view_request || !extension || !extension->is_extension() ||
      !raws_pinned_ubo::IsPinnedManifest(
          extension->manifest_version(),
          extension->location() == mojom::ManifestLocation::kInternal ||
              (extension->location() == mojom::ManifestLocation::kExternalPref &&
               extension->was_installed_by_default()),
          extension->id(), extension->version().GetString(),
          extension->public_key()) ||
      !BackgroundInfo::HasPersistentBackgroundPage(extension) ||
      request.method != "GET" || !request.url.SchemeIs(kExtensionScheme) ||
      request.url.host() != raws_pinned_ubo::kExtensionId ||
      request.url.has_query() || request.url.has_ref() ||
      !request.request_initiator ||
      !request.request_initiator->IsSameOriginWith(
          url::Origin::Create(request.url))) {
    return;
  }
  const char* marker = nullptr;
  if (request.url.path() == "/js/scriptlet-begin.template.js") {
    marker = "SandiumUbo.LateAwait.TemplateBegin.Load";
  } else if (request.url.path() == "/js/scriptlet.template.js") {
    marker = "SandiumUbo.LateAwait.TemplateCore.Load";
  } else if (request.url.path() == "/js/scriptlet-end.template.js") {
    marker = "SandiumUbo.LateAwait.TemplateEnd.Load";
  } else if (request.url.path() ==
             "/lib/publicsuffixlist/publicsuffixlist.js") {
    marker = "SandiumUbo.LateAwait.Psl.Load";
  } else {
    return;
  }
  auto* registry = ExtensionRegistry::Get(context);
  if (!registry ||
      !registry->enabled_extensions().Contains(extension->id()) ||
      !registry->ready_extensions().Contains(extension->id())) {
    return;
  }
  const auto* process = content::RenderProcessHost::FromID(render_process_id);
  auto* manager = ProcessManager::Get(context);
  auto* host = manager ? manager->GetBackgroundHostForExtension(extension->id())
                       : nullptr;
  if (!host || host->browser_context() != context ||
      host->initial_url() != BackgroundInfo::GetBackgroundURL(extension) ||
      !process || host->render_process_host() != process) {
    return;
  }
  // Bounded fixed public names only; no actual URL/profile strings or content.
  static int remaining = 128;
  if (remaining == 0) {
    return;
  }
  --remaining;
  ATrace_beginSection(marker);
  ATrace_endSection();
}
#endif

'''
PROTOCOL_TASK_ANCHOR = '''    base::ThreadPool::PostTaskAndReplyWithResult(
        FROM_HERE, {base::MayBlock()},
        base::BindOnce(&ReadResourceInfo, resource, directory_path),'''
PROTOCOL_TASK_TRACE = '''#if BUILDFLAG(IS_ANDROID)
    if (!g_test_handler && ATrace_isEnabled()) {
      SandiumMarkLateAwaitResource(browser_context_, extension.get(), request_,
                                   render_process_id_, is_web_view_request_);
    }
#endif
'''
PROTOCOL_EDITS = (
    (PROTOCOL_INC, PROTOCOL_NEW_INC),
    (PROTOCOL_HELP_ANCHOR, PROTOCOL_HELP + PROTOCOL_HELP_ANCHOR),
    (PROTOCOL_TASK_ANCHOR, PROTOCOL_TASK_TRACE + PROTOCOL_TASK_ANCHOR),
)

def transform_protocol(raw):
    need(digest(raw)==PROTOCOL_PRE,'wrong exact extension protocol preimage')
    s=raw.decode(); out=s
    for a,b in PROTOCOL_EDITS: out=once(out,a,b)
    reverse=out
    for a,b in reversed(PROTOCOL_EDITS): reverse=once(reverse,b,a)
    need(reverse==s,'protocol transform not exactly reversible')
    for marker in ('TemplateBegin','TemplateCore','TemplateEnd','Psl'):
        need(out.count('SandiumUbo.LateAwait.'+marker+'.Load')==1,'missing fixed trace witness')
    need(out.count(PROTOCOL_TASK_ANCHOR)==1,'changed original task')
    return out.encode()

def verify_crx(path):
    data=path.read_bytes()
    need(len(data)==4450487 and digest(data)==CRX_SHA,'wrong exact package')
    with zipfile.ZipFile(path) as z:
        need(len(z.namelist())==791 and len(set(z.namelist()))==791,'wrong archive')
        m=json.loads(z.read('manifest.json'))
        need(m['manifest_version']==2 and m['version']=='1.78.2','wrong manifest')
        src=z.read('js/scriptlet-filtering.js').decode()
        for p,h in RESOURCES.items(): need(digest(z.read(p))==h,'changed resource: '+p)
        for p in list(RESOURCES)[:3]: need(src.count(f"fetch('/{p}').then(response => response.text())")==1,'changed exact template fetch')
        need('] = await Promise.all([' in src,'changed await sequence')
        psl=z.read('js/publicsuffix.js').decode()
        need("const publicSuffix = globalThis.browser?.publicSuffix;" in psl and "} : await import('../lib/publicsuffixlist/publicsuffixlist.js').then(module =>" in psl,'changed PSL dynamic import')
        need(b'<script src="js/start.js" type="module"></script>' in z.read('background.html') or b'js/start.js' in z.read('background.html'),'wrong background root')
    return {'crx_sha256':digest(data),'resources':RESOURCES,'header':FULL_LINKS}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--src',type=Path); p.add_argument('--crx',type=Path,required=True);p.add_argument('--preimage',type=Path);p.add_argument('--pin',type=Path);p.add_argument('--out',type=Path);p.add_argument('--protocol-preimage',type=Path);p.add_argument('--protocol-out',type=Path);p.add_argument('--apply',action='store_true'); opt=p.parse_args()
    if opt.src:
        need(not opt.preimage and not opt.pin,'use --src or exact input files')
        pre=opt.src/CHROME; pin=opt.src/PIN; protocol=opt.src/PROTOCOL
    else:
        need(opt.preimage and opt.pin and opt.protocol_preimage,'need exact input files'); pre=opt.preimage; pin=opt.pin; protocol=opt.protocol_preimage
    need(digest(pin.read_bytes())==PIN_SHA,'wrong signed-package pin')
    receipt=verify_crx(opt.crx)
    raw=pre.read_bytes(); changed=transform(raw); protocol_raw=protocol.read_bytes(); protocol_changed=transform_protocol(protocol_raw)
    receipt.update(pre_sha256=digest(raw),post_sha256=digest(changed),protocol_pre_sha256=digest(protocol_raw),protocol_post_sha256=digest(protocol_changed),pin_sha256=PIN_SHA,check='exact input and reversible native transform; Android reuse/timing pending')
    if opt.apply:
        need(opt.src and not opt.out and not opt.protocol_out,'apply only inside selected source checkout');pre.write_bytes(changed);protocol.write_bytes(protocol_changed)
    else:
        if opt.out: opt.out.write_bytes(changed)
        if opt.protocol_out: opt.protocol_out.write_bytes(protocol_changed)
    print(json.dumps(receipt,indent=2))
if __name__=='__main__':main()