"""One regular-profile first-setup offer with stock CRX permissions."""
from pathlib import Path
from hashlib import sha256

NATIVE = "chrome/browser/ui/android/extensions/extension_util_bridge.cc"
JAVA = ("chrome/browser/ui/android/extensions/java/src/org/chromium/chrome/browser/"
        "ui/extensions/ExtensionUtilBridge.java")
CRX_CC = "extensions/browser/crx_installer.cc"
CRX_H = "extensions/browser/crx_installer.h"
PINS = {'chrome/browser/ui/android/extensions/extension_util_bridge.cc': ('3e65870b54b3959b96ad7fe1ca1b10eafb5a0a5b1943672e4aadead1ae5420d5',
                                                                   '158753b718be6527873e486dfbc68639b8b1f4fa461054a0f50e656e493e939b'),
 'chrome/browser/ui/android/extensions/java/src/org/chromium/chrome/browser/ui/extensions/ExtensionUtilBridge.java': ('24d6965af6a13cfa136e594262e19b0f69240634d13ab994922088b4e0149d75',
                                                                                                                      'f8d177b2d3da16d1b6fba08509c33c3d3ccd24f7884387e0c9499a15fa78fa1d'),
 'extensions/browser/crx_installer.cc': ('8b0ad5e4c8ee4b4446a9b1af8b87ebf31cdb6d91db3b9be686e61b9a832f1e26',
                                         '6aaea254ac65bab8c5f0ce59b52ec6248050717afa2344fea5f503586fd7da65'),
 'extensions/browser/crx_installer.h': ('ee603a9b95de00751c4bde69a5ec3fa1c9823f66c6a239022f8836465fa3d326',
                                        '85a69cd64a83a00709b7ce34d96ee58f3b8a3128c85fc9b313a7667dc071a25c')}

FIRST_RUN_REQUEST = '  static bool CanOfferFirstRun(Profile* profile) {\n    DCHECK_CURRENTLY_ON(content::BrowserThread::UI);\n    return IsFirstRunUblockProfileEligible(profile) && !Get(profile);\n  }\n\n  static bool RequestFromFirstRun(Profile* profile,\n                                  content::WebContents* contents) {\n    DCHECK_CURRENTLY_ON(content::BrowserThread::UI);\n    if (!CanOfferFirstRun(profile) ||\n        !IsActiveFirstRunUblockTab(profile, contents) ||\n        !contents->GetPrimaryMainFrame()) {\n      return false;\n    }\n    FirstRunUblockContext context{\n        contents->GetWeakPtr(),\n        contents->GetPrimaryMainFrame()->GetWeakDocumentPtr(),\n        base::TimeTicks::Now() + base::Seconds(12),\n        base::MakeRefCounted<base::RefCountedData<bool>>(false)};\n    if (!context.CanShowPrompt()) {\n      return false;\n    }\n    // One attempt for a newly created onboarding profile, including failure,\n    // cancellation or decline. The Java setup commit persists completion\n    // before dispatch. On restart this is no longer a new profile.\n    auto data = std::make_unique<WelcomeUblockInstall>(profile, context);\n    auto* job = data.get();\n    profile->SetUserData(&kWelcomeUblockInstallKey, std::move(data));\n    job->Start();\n    return true;\n  }\n'

FIRST_RUN_CONTEXT = "bool IsFirstRunUblockProfileEligible(Profile* profile) {\n  return IsWelcomeUblockAvailable(profile) && profile->IsNewProfile() &&\n         IsWelcomeUblockPolicyAllowed(profile) &&\n         ExtensionRegistry::Get(profile) &&\n         !ExtensionRegistry::Get(profile)->GetInstalledExtension(\n             raws_pinned_ubo::kExtensionId);\n}\n\nbool IsActiveFirstRunUblockTab(Profile* profile,\n                              content::WebContents* contents) {\n  if (!contents || contents->IsBeingDestroyed() ||\n      contents->GetBrowserContext() != profile ||\n      contents->GetVisibility() != content::Visibility::VISIBLE ||\n      !contents->GetTopLevelNativeWindow()) {\n    return false;\n  }\n  const GURL& url = contents->GetVisibleURL();\n  if (url != GURL(chrome::kChromeUINewTabURL) &&\n      url != GURL(chrome::kChromeUINativeNewTabURL)) {\n    return false;\n  }\n  auto* model = TabModelList::GetTabModelForWebContents(contents);\n  return model && model->GetProfile() == profile && model->IsActiveModel() &&\n         model->GetActiveWebContents() == contents;\n}\n\n// Bound to one foreground NTP document, not merely a tab or profile. The\n// document/tab guards are repeated after download, after unpack, after icon\n// load and when the real dialog delivers the user's response.\nstruct FirstRunUblockContext {\n  base::WeakPtr<content::WebContents> web_contents;\n  content::WeakDocumentPtr document;\n  base::TimeTicks prompt_deadline;\n  scoped_refptr<base::RefCountedData<bool>> invalidated;\n\n  bool IsCurrent() const {\n    auto* contents = web_contents.get();\n    auto* frame = document.AsRenderFrameHostIfValid();\n    if (!contents || !frame || contents->GetPrimaryMainFrame() != frame ||\n        invalidated->data) {\n      return false;\n    }\n    auto* profile = Profile::FromBrowserContext(contents->GetBrowserContext());\n    return IsFirstRunUblockProfileEligible(profile) &&\n           IsActiveFirstRunUblockTab(profile, contents);\n  }\n\n  bool CanShowPrompt() const {\n    return base::TimeTicks::Now() < prompt_deadline && IsCurrent();\n  }\n};\n\nclass FirstRunUblockPrompt final : public ExtensionInstallPrompt {\n public:\n  explicit FirstRunUblockPrompt(const FirstRunUblockContext& context)\n      : ExtensionInstallPrompt(\n            context.web_contents.get(),\n            std::make_unique<InstallPromptData>(InstallPromptData::INSTALL_PROMPT)),\n        context_(context) {}\n\n  void ConfirmInstall(DoneCallback callback, const Extension* extension) override {\n    if (!context_.CanShowPrompt()) {\n      std::move(callback).Run(DoneCallbackPayload(Result::ABORTED));\n      return;\n    }\n    ShowDialog(\n        std::move(callback), extension, nullptr,\n        base::BindRepeating(\n            [](const FirstRunUblockContext& context,\n               std::unique_ptr<ExtensionInstallPromptShowParams> params,\n               DoneCallback response, std::unique_ptr<InstallPromptData> prompt) {\n              if (!context.CanShowPrompt()) {\n                std::move(response).Run(DoneCallbackPayload(Result::ABORTED));\n                return;\n              }\n              auto show = GetDefaultShowDialogCallback();\n              show.Run(std::move(params),\n                       base::BindOnce(\n                           [](const FirstRunUblockContext& anchored,\n                              DoneCallback complete, DoneCallbackPayload payload) {\n                             if (!anchored.IsCurrent()) {\n                               std::move(complete).Run(DoneCallbackPayload(Result::ABORTED));\n                               return;\n                             }\n                             std::move(complete).Run(std::move(payload));\n                           },\n                           context, std::move(response)),\n                       std::move(prompt));\n            },\n            context_));\n  }\n\n  void ConfirmReEnable(DoneCallback callback, const Extension* extension,\n                       content::BrowserContext* context) override {\n    // The first-run job is never an update or permission-escalation flow.\n    std::move(callback).Run(DoneCallbackPayload(Result::ABORTED));\n  }\n\n private:\n  const FirstRunUblockContext context_;\n};\n\n"

FIRST_RUN_INSTALLER = '    auto prompt = std::make_unique<FirstRunUblockPrompt>(context_);\n    prompt->SetSkipPostInstallUI(true);\n    auto installer = CrxInstaller::Create(profile_, std::move(prompt));\n    installer->set_allow_silent_install(false);\n    installer->set_was_triggered_by_user_download();\n    // This narrow pinned off-store admission retains the real prompt. It is\n    // deliberately not the Settings install/update route, which can elide\n    // confirmation for an installed extension.\n    installer->SetRawSPinnedUboDownload();\n    installer->SetExpectedManifestForPromptedInstall(std::move(*manifest));\n    installer->set_expected_id(raws_pinned_ubo::kExtensionId);\n    installer->set_raws_seed_ubo_preset();\n    installer->set_expected_version(version, /*fail_if_unexpected=*/true);\n    installer->set_error_on_unsupported_requirements(true);\n    installer->set_install_immediately(true);\n    installer->set_delete_source(true);\n    installer->AddInstallerCallback(base::BindOnce(\n        &WelcomeUblockInstall::Installed, weak_factory_.GetWeakPtr()));\n    installer->InstallCrx(path);\n'

MANIFEST = '{\n  "author": "Raymond Hill & contributors",\n  "background": {\n    "page": "background.html"\n  },\n  "browser_action": {\n    "default_icon": {\n      "16": "img/icon_16.png",\n      "32": "img/icon_32.png",\n      "64": "img/icon_64.png"\n    },\n    "default_popup": "popup-fenix.html",\n    "default_title": "uBlock Origin"\n  },\n  "commands": {\n    "launch-element-picker": {\n      "description": "__MSG_popupTipPicker__"\n    },\n    "launch-element-zapper": {\n      "description": "__MSG_popupTipZapper__"\n    },\n    "launch-logger": {\n      "description": "__MSG_popupTipLog__"\n    },\n    "open-dashboard": {\n      "description": "__MSG_popupTipDashboard__"\n    },\n    "relax-blocking-mode": {\n      "description": "__MSG_relaxBlockingMode__"\n    },\n    "toggle-cosmetic-filtering": {\n      "description": "__MSG_toggleCosmeticFiltering__"\n    },\n    "toggle-javascript": {\n      "description": "__MSG_toggleJavascript__"\n    }\n  },\n  "content_scripts": [\n    {\n      "all_frames": true,\n      "js": [\n        "/js/vapi.js",\n        "/js/vapi-client.js",\n        "/js/contentscript.js"\n      ],\n      "match_about_blank": true,\n      "matches": [\n        "http://*/*",\n        "https://*/*"\n      ],\n      "run_at": "document_start"\n    },\n    {\n      "all_frames": false,\n      "js": [\n        "/js/scriptlets/subscriber.js"\n      ],\n      "matches": [\n        "https://easylist.to/*",\n        "https://*.fanboy.co.nz/*",\n        "https://filterlists.com/*",\n        "https://forums.lanik.us/*",\n        "https://github.com/*",\n        "https://*.github.io/*"\n      ],\n      "run_at": "document_idle"\n    },\n    {\n      "all_frames": false,\n      "js": [\n        "/js/scriptlets/updater.js"\n      ],\n      "matches": [\n        "https://github.com/uBlockOrigin/*",\n        "https://ublockorigin.github.io/*",\n        "https://*.reddit.com/r/uBlockOrigin/*"\n      ],\n      "run_at": "document_idle"\n    }\n  ],\n  "content_security_policy": "script-src \'self\'; object-src \'self\'",\n  "default_locale": "en",\n  "description": "__MSG_extShortDesc__",\n  "icons": {\n    "128": "img/icon_128.png",\n    "16": "img/icon_16.png",\n    "32": "img/icon_32.png",\n    "64": "img/icon_64.png"\n  },\n  "incognito": "split",\n  "manifest_version": 2,\n  "minimum_chrome_version": "98.0",\n  "name": "uBlock Origin",\n  "options_ui": {\n    "open_in_tab": true,\n    "page": "dashboard.html"\n  },\n  "permissions": [\n    "alarms",\n    "contextMenus",\n    "privacy",\n    "storage",\n    "tabs",\n    "unlimitedStorage",\n    "webNavigation",\n    "webRequest",\n    "webRequestBlocking",\n    "<all_urls>"\n  ],\n  "short_name": "uBlock₀",\n  "storage": {\n    "managed_schema": "managed_storage.json"\n  },\n  "update_url": "https://cdn.jsdelivr.net/gh/gorhill/uBlock@master/dist/chromium/update.xml",\n  "version": "1.77.4",\n  "web_accessible_resources": [\n    "/web_accessible_resources/*"\n  ]\n}\n'


def once(s, before, after):
    if s.count(before) != 1:
        raise ValueError("Missing exact first-run uBlock anchor: " + repr(before[:140]))
    return s.replace(before, after, 1)


def replace_span(s, start, end, value):
    if s.count(start) != 1 or s.count(end) != 1:
        raise ValueError("Changed first-run uBlock replacement span")
    return s[:s.index(start)] + value + s[s.index(end):]


def native(s):
    s = once(s, '#include "chrome/browser/extensions/extension_management.h"\n',
             '#include "base/memory/ref_counted.h"\n'
             '#include "chrome/browser/extensions/extension_install_prompt.h"\n'
             '#include "chrome/browser/extensions/extension_install_prompt_show_params.h"\n'
             '#include "chrome/browser/extensions/extension_management.h"\n')
    s = once(s, '#include "chrome/browser/profiles/profile.h"\n',
             '#include "chrome/browser/profiles/profile.h"\n'
             '#include "chrome/browser/ui/android/tab_model/tab_model.h"\n'
             '#include "chrome/browser/ui/android/tab_model/tab_model_list.h"\n'
             '#include "chrome/common/webui_url_constants.h"\n')
    s = once(s, '#include "content/public/browser/storage_partition.h"\n',
             '#include "content/public/browser/navigation_handle.h"\n'
             '#include "content/public/browser/render_frame_host.h"\n'
             '#include "content/public/browser/storage_partition.h"\n'
             '#include "content/public/browser/visibility.h"\n')
    s = once(s, '#include "content/public/browser/web_contents.h"\n',
             '#include "content/public/browser/web_contents.h"\n'
             '#include "content/public/browser/web_contents_observer.h"\n'
             '#include "content/public/browser/weak_document_ptr.h"\n')
    s = once(s, '#include "extensions/browser/install_approval.h"\n', '')
    s = replace_span(s, 'constexpr char kReviewedWelcomeManifest[] =',
                     'bool IsWelcomePackageUrl(',
                     'constexpr char kReviewedWelcomeManifest[] = R"rawsubo(\n'
                     + MANIFEST +
                     ')rawsubo";\nconstexpr size_t kPinnedWelcomeCrxSize = 6133658;\n\n')
    start = 'class WelcomeUblockInstall final : public base::SupportsUserData::Data {'
    s = once(s, start, FIRST_RUN_CONTEXT +
             'class WelcomeUblockInstall final : public base::SupportsUserData::Data,\n'
             '                                   public content::WebContentsObserver {')
    s = once(s, '  explicit WelcomeUblockInstall(Profile* profile) : profile_(profile) {}',
             '  WelcomeUblockInstall(Profile* profile, const FirstRunUblockContext& context)\n'
             '      : content::WebContentsObserver(context.web_contents.get()),\n'
             '        profile_(profile), context_(context) {}')
    anchor = '  void Start() {\n'
    s = once(s, anchor, '''  void OnVisibilityChanged(content::Visibility visibility) override {
    if (visibility != content::Visibility::VISIBLE) {
      InvalidateFirstRunTab();
    }
  }

  void DidStartNavigation(content::NavigationHandle* navigation) override {
    if (navigation->IsInPrimaryMainFrame()) {
      InvalidateFirstRunTab();
    }
  }

  void WebContentsDestroyed() override {
    InvalidateFirstRunTab();
  }

  void InvalidateFirstRunTab() {
    context_.invalidated->data = true;
    if (loader_) {
      loader_.reset();
      MarkFailed();
    }
  }

''' + anchor)
    s = once(s, 'loader_->SetTimeoutDuration(base::Minutes(2));',
             'loader_->SetTimeoutDuration(base::Seconds(12));')
    s = replace_span(s, '  static void RequestFromBrowserWelcome(Profile* profile) {',
                     '\n private:\n  static WelcomeUblockInstall* Get(Profile* profile)',
                     FIRST_RUN_REQUEST)
    s = replace_span(s, '            sender: "Sandium Welcome"',
                     '\n          })");',
                     '''            sender: "Sandium first setup"
            description: "Fetch one reviewed uBlock Origin package so Chrome "
                         "can ask the user whether to grant its permissions."
            trigger: "Initial setup finishes with the recommended option on."
            data: "Fixed download URL. No cookies, referrer, or page data."
            destination: OTHER
            destination_other: "GitHub releases and its download CDN."
          }
          policy {
            cookies_allowed: NO
            setting: "Not attempted if the user turns the first-setup option off."
            policy_exception_justification: "Uses standard extension permissions "
                "confirmation, installation policy and package verification."
          }''')
    s = once(s, '''    if (!accepted || !IsWelcomeUblockAvailable(profile_) ||
        !IsWelcomeUblockPolicyAllowed(profile_)) {''',
             '''    if (!accepted || !context_.CanShowPrompt()) {''')
    s = once(s, '''    if (path.empty() || !IsWelcomeUblockAvailable(profile_) ||
        !IsWelcomeUblockPolicyAllowed(profile_)) {''',
             '''    if (path.empty() || !context_.CanShowPrompt()) {''')
    s = replace_span(s, '    if (existing && (IsInstalledWelcomePin(*existing) ||',
                     '    auto manifest = base::JSONReader::ReadDict(kReviewedWelcomeManifest, 0);',
                     '''    if (existing) {
      DeleteWelcomeTempPackage(std::move(path));
      MarkFailed();
      return;
    }
''')
    s = once(s, '''    if (!manifest || !registry || !version.IsValid() ||
        (existing && existing->public_key() != raws_pinned_ubo::kSigningPublicKey) ||
        !manifest->FindString("version") ||''',
             '''    if (!manifest || !registry || !version.IsValid() ||
        manifest->FindInt("manifest_version") != 2 ||
        !manifest->FindString("version") ||''')
    s = replace_span(s, '    // The first-party click is the prompt for this exact, permission-disclosed',
                     '\n  }\n\n  void Installed(const std::optional<CrxInstallError>& error)',
                     FIRST_RUN_INSTALLER.rstrip("\n"))
    s = once(s, "    if (error || !IsWelcomeUblockAvailable(profile_)) {",
             '''    if (error && (error->detail() == CrxInstallErrorDetail::USER_CANCELED ||
                  error->detail() == CrxInstallErrorDetail::USER_ABORTED)) {
      // A declined or canceled optional offer is simply absent; the
      // surviving profile-owned job still prevents another startup prompt.
      failed_ = false;
      return;
    }
    if (error || !IsWelcomeUblockAvailable(profile_)) {''')
    s = once(s, '  const raw_ptr<Profile> profile_;\n',
             '  const raw_ptr<Profile> profile_;\n  const FirstRunUblockContext context_;\n')
    s = once(s, '''static void JNI_ExtensionUtilBridge_RequestWelcomeUblockInstall(
    JNIEnv* env,
    Profile* profile) {
  extensions::WelcomeUblockInstall::RequestFromBrowserWelcome(profile);
}''',
             '''static void JNI_ExtensionUtilBridge_RequestWelcomeUblockInstall(
    JNIEnv* env, Profile* profile) {
  // Retired legacy first-run entry point. The verified manager keeps its
  // separate explicit install action and normal permission dialog.
}

static bool JNI_ExtensionUtilBridge_CanOfferFirstRunUblockInstall(
    JNIEnv* env, Profile* profile) {
  return extensions::WelcomeUblockInstall::CanOfferFirstRun(profile);
}

static bool JNI_ExtensionUtilBridge_RequestFirstRunUblockInstall(
    JNIEnv* env, Profile* profile, content::WebContents* contents) {
  return extensions::WelcomeUblockInstall::RequestFromFirstRun(profile,
                                                                 contents);
}''')
    return s


def java(s):
    s = once(s, '    @NativeMethods\n    interface Natives {',
             '''    /** Reads whether one standard extension offer can run after first setup. */
    public static boolean canOfferFirstRunUblockInstall(Profile profile) {
        return ExtensionUtilBridgeJni.get().canOfferFirstRunUblockInstall(profile);
    }

    /** Called only after successful Welcome completion, on the initial foreground NTP. */
    public static boolean requestFirstRunUblockInstall(
            Profile profile, WebContents webContents) {
        return ExtensionUtilBridgeJni.get().requestFirstRunUblockInstall(profile, webContents);
    }

    @NativeMethods
    interface Natives {
        boolean canOfferFirstRunUblockInstall(@JniType("Profile*") Profile profile);
        boolean requestFirstRunUblockInstall(
                @JniType("Profile*") Profile profile,
                @JniType("content::WebContents*") WebContents webContents);
''')
    return s


def installer_header(s):
    return once(s, '  void SetRawSPinnedUboDownload();',
                '''  void SetRawSPinnedUboDownload();

  // Require an exact source manifest without recording permission approval.
  // The caller must use a real ExtensionInstallPromptClient.
  void SetExpectedManifestForPromptedInstall(base::DictValue manifest);''')


def installer_cc(s):
    s = once(s, 'void CrxInstaller::InstallCrx(const base::FilePath& source_file)',
             '''void CrxInstaller::SetExpectedManifestForPromptedInstall(
    base::DictValue manifest) {
  DCHECK_CURRENTLY_ON(BrowserThread::UI);
  CHECK(client_ && !approved_ && !allow_silent_install_);
  expected_manifest_ = std::make_unique<base::DictValue>(std::move(manifest));
  expected_manifest_check_level_ = ManifestCheckLevel::kStrict;
}

void CrxInstaller::InstallCrx(const base::FilePath& source_file)''')
    return once(s, '''  // Make sure the manifests match if we want to bypass the prompt.
  if (approved_) {''',
                '''  // Check the manifest for preapproved AND explicitly prompted exact installs.
  if (approved_ || expected_manifest_) {''')


def stage(src):
    transforms = ((NATIVE, native), (JAVA, java), (CRX_CC, installer_cc),
                  (CRX_H, installer_header))
    writes = []
    for rel, edit in transforms:
        path = Path(src) / rel
        before, after = PINS[rel]
        if path.is_symlink() or not path.is_file() or sha256(path.read_bytes()).hexdigest() != before:
            raise ValueError("Wrong first-run uBlock stock-prompt preimage: " + rel)
        output = edit(path.read_text()).encode("utf-8")
        if sha256(output).hexdigest() != after:
            raise ValueError("Wrong first-run uBlock stock-prompt result: " + rel)
        writes.append((path, output))
    for path, output in writes:
        path.write_bytes(output)
