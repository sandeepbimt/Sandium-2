"""Stage the MPL response interceptor into pinned Chromium's Android core."""
import hashlib
from pathlib import Path
import sys

CLIENT = Path("chrome/browser/chrome_content_browser_client.cc")
BUILD = Path("chrome/browser/BUILD.gn")
PAYLOAD = {
    "LICENSE": "3f3d9e0024b1921b067d6f7f88deb4a60cbe7a78e76c64e3f1d7fc3b779b9d04",
    "README.md": "7ed5d773abcd7c4ad4fd386ec2dfc0ba46aa99dd3462c247f273fdc88666486e",
    "amp_head.h": "c20601bd2feeffd7ee759c6087ec166906518eb5e56992aa5c04afab90957199",
    "body_sniffer_throttle.cc": "7d5c6e9be1ce0c26e9c8c6ed64f69c62a1511f5893a72d6af369269188a1d832",
    "body_sniffer_throttle.h": "e7f86461b5a5780c54d718173b86d0621fed769b356de715a16f9f2fd616b11c",
    "body_sniffer_url_loader.cc": "f84bb2ef42dca913296fbd3078fb3ea8926c1efdc947a0fcce16191bd290919b",
    "body_sniffer_url_loader.h": "aed5586b6db4c3f2f2883de4c7b4349879111a4a6d2e433a3788ba2520a78ed0",
    "handler.cc": "a93dc84957863ec81f16ebd9003394f8e3605cc9468cb6a1bfa129414444c939",
    "handler.h": "fffd19e6b25881a7307216e03f5a74dcce8c8b9e7f2558d5cdfc544204c60b89",
    "pending_url.h": "745680f3a341e3f3f528599f30772bf10f565e8743848ebcb3db4c6d051edf6e",
    "publisher_origin.h": "31236f16513cbd1a6d9e0b557d61c279565ac11e2a0b48a6b008c289d28ed45f",
}
HOOK = r'''
#if BUILDFLAG(IS_ANDROID)
  if (navigation_id && request.is_outermost_main_frame &&
      request.destination == network::mojom::RequestDestination::kDocument &&
      request.method == "GET" && request.url.SchemeIs("https") &&
      !profile->IsOffTheRecord() &&
      profile->GetPrefs()->GetBoolean(
          sandium::adblock_native::kRawSGoogleDeAmpPref)) {
    if (auto* contents = wc_getter.Run();
        contents && !contents->IsPrerenderedFrame(frame_tree_node_id)) {
      auto sniffer = std::make_unique<sandium_body_sniffer::BodySnifferThrottle>(
          base::SequencedTaskRunner::GetCurrentDefault());
      sniffer->AddHandler(std::make_unique<sandium_deamp::Handler>(
          request, wc_getter,
          base::BindRepeating([](content::WebContents* wc) {
            auto* profile = Profile::FromBrowserContext(wc->GetBrowserContext());
            return !profile->IsOffTheRecord() &&
                   profile->GetPrefs()->GetBoolean(
                       sandium::adblock_native::kRawSGoogleDeAmpPref);
          })));
      result.push_back(std::move(sniffer));
    }
  }
#endif
'''

def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected response De-AMP anchor: {old!r}")
    return text.replace(old, new, 1)

def stage(src):
    payload = Path(__file__).parent / "sandium-deamp-response"
    files = {}
    for name, digest in PAYLOAD.items():
        p = payload / name
        data = p.read_bytes()
        if p.is_symlink() or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected response De-AMP payload: {name}")
        files[name] = data
    client = (src / CLIENT).read_text()
    gn = (src / BUILD).read_text()
    include = '#include "chrome/browser/chrome_content_browser_client.h"\n'
    client = once(client, include, include + '''
#if BUILDFLAG(IS_ANDROID)
#include "chrome/browser/sandium_deamp/body_sniffer_throttle.h"
#include "chrome/browser/sandium_deamp/handler.h"
#endif
'''.replace('#if BUILDFLAG(IS_ANDROID)', '#include "build/build_config.h"\n#if BUILDFLAG(IS_ANDROID)'))
    # build_config.h already present lower in the normal include list.
    duplicate = '#include "build/build_config.h"\n'
    first, later = client.split(duplicate, 1)
    client = first + duplicate + once(later, duplicate, "")
    start = client.index("ChromeContentBrowserClient::CreateURLLoaderThrottles(")
    end = client.index("ChromeContentBrowserClient::CreateURLLoaderThrottlesForKeepAlive(", start)
    block = client[start:end]
    ret = block.rindex("  return result;")
    client = client[:start] + block[:ret] + HOOK + block[ret:] + client[end:]
    anchor = '    deps += [\n      "//chrome/android:jni_headers",\n      "//chrome/android/features/dev_ui:buildflags",\n'
    gn = once(gn, anchor, anchor + '      ":sandium_deamp_response",\n')
    listed = "".join(f'      "sandium_deamp/{n}",\n' for n in sorted(files) if n.endswith((".cc",".h")))
    gn += "\n" + f'''if (is_android) {{
  source_set("sandium_deamp_response") {{
    sources = [
{listed}    ]
    deps = [
      "//base",
      "//content/public/browser",
      "//mojo/public/cpp/bindings",
      "//mojo/public/cpp/system",
      "//net",
      "//services/network/public/cpp",
      "//services/network/public/mojom",
      "//third_party/blink/public/common",
      "//ui/base",
      "//url",
    ]
  }}
}}
'''
    path = src / "chrome/browser/sandium_deamp"
    path.mkdir()
    for name, data in files.items():
        (path / name).write_bytes(data)
    (src / CLIENT).write_text(client)
    (src / BUILD).write_text(gn)
    print("SANDIUM_RESPONSE_DEAMP_STAGED")

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
