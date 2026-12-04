"""Expose a fail-closed Sandium toggle for already installed pinned uBlock.

Never creates, acknowledges, upgrades, reinstalls, or preapproves an extension.
Apply after stage_ubo_filter_preset and before the independent CRX version repin.
"""
from hashlib import sha256
from pathlib import Path

NATIVE = "chrome/browser/ui/android/extensions/extension_util_bridge.cc"
JAVA = ("chrome/browser/ui/android/extensions/java/src/org/chromium/chrome/browser/"
        "ui/extensions/ExtensionUtilBridge.java")
PINS = {
    NATIVE: ("1e163560c1af5d5bb1304506b52d33e344e3d5f56f43da9b678ee60668107c0e", "3e65870b54b3959b96ad7fe1ca1b10eafb5a0a5b1943672e4aadead1ae5420d5"),
    JAVA: ("f0ddc2a41473300b8dc97e039002b3b266e0f6233feba1c6e70aa3ee2446e125", "24d6965af6a13cfa136e594262e19b0f69240634d13ab994922088b4e0149d75"),
}


def exactly_once(src, before, after):
    if src.count(before) != 1:
        raise ValueError("Unreviewed uBlock toggle anchor: " + repr(before[:120]))
    return src.replace(before, after, 1)


REGISTRY_LOGIC = r'''// Must match ExtensionUtilBridge and its ExtensionUi facade.
enum class SandiumUblockToggleState {
  kUnavailable = 0,
  kSettingUp = 1,
  kDisabled = 2,
  kEnabled = 3,
  kNotInstalled = 4,
};

bool IsVerifiedUblockForToggle(const Extension& extension) {
  if (IsInstalledWelcomePin(extension)) {
    return true;
  }
  // The already installed #1671 publisher-signed package was admitted only
  // through the same key/ID plus its then-current digest and strict MV2 gate.
  // Never use this compatibility predicate to install or approve any CRX.
  return extension.manifest_version() == 2 && extension.is_extension() &&
         extension.location() == mojom::ManifestLocation::kInternal &&
         extension.id() == raws_pinned_ubo::kExtensionId &&
         extension.version().GetString() == "1.77.2" &&
         extension.public_key() == raws_pinned_ubo::kSigningPublicKey;
}

SandiumUblockToggleState GetSandiumUblockToggleState(Profile* profile) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  if (!IsWelcomeUblockAvailable(profile) ||
      !IsWelcomeUblockPolicyAllowed(profile)) {
    return SandiumUblockToggleState::kUnavailable;
  }

  auto* registry = ExtensionRegistry::Get(profile);
  if (!registry) {
    return SandiumUblockToggleState::kUnavailable;
  }
  const auto* extension =
      registry->GetInstalledExtension(raws_pinned_ubo::kExtensionId);
  if (!extension) {
    // The only possible job here is the existing explicit, reviewed install.
    const auto state = WelcomeUblockInstall::State(profile);
    if (state == WelcomeUblockState::kInstalling) {
      return SandiumUblockToggleState::kSettingUp;
    }
    return state == WelcomeUblockState::kRetry
               ? SandiumUblockToggleState::kUnavailable
               : SandiumUblockToggleState::kNotInstalled;
  }
  if (!IsVerifiedUblockForToggle(*extension) ||
      registry->blocked_extensions().Contains(extension->id()) ||
      registry->blocklisted_extensions().Contains(extension->id())) {
    return SandiumUblockToggleState::kUnavailable;
  }

  const auto* policy = ExtensionSystem::Get(profile)->management_policy();
  if (!policy || !policy->UserMayModifySettings(extension, nullptr) ||
      policy->MustRemainEnabled(extension, nullptr) ||
      policy->MustRemainDisabled(extension, nullptr) ||
      policy->MustRemainInstalled(extension, nullptr) ||
      policy->ShouldForceUninstall(extension, nullptr)) {
    return SandiumUblockToggleState::kUnavailable;
  }

  if (registry->enabled_extensions().Contains(extension->id())) {
    return SandiumUblockToggleState::kEnabled;
  }
  auto* prefs = ExtensionPrefs::Get(profile);
  // The stock registrar clears all disable reasons on EnableExtension. Allow
  // this surface to call it only when the sole reason is a prior user choice.
  // Permissions-increase, malware, security, unknown and policy reasons remain.
  if (registry->disabled_extensions().Contains(extension->id()) && prefs &&
      prefs->HasOnlyDisableReason(extension->id(),
                                  disable_reason::DISABLE_USER_ACTION)) {
    return SandiumUblockToggleState::kDisabled;
  }
  return SandiumUblockToggleState::kUnavailable;
}

bool SetSandiumUblockEnabled(Profile* profile, bool enable) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  const auto state = GetSandiumUblockToggleState(profile);
  const auto desired = enable ? SandiumUblockToggleState::kEnabled
                              : SandiumUblockToggleState::kDisabled;
  if (state == desired) {
    return true;
  }
  if (state != (enable ? SandiumUblockToggleState::kDisabled
                       : SandiumUblockToggleState::kEnabled)) {
    return false;
  }

  auto* registrar = ExtensionRegistrar::Get(profile);
  if (!registrar) {
    return false;
  }
  if (enable) {
    registrar->EnableExtension(raws_pinned_ubo::kExtensionId);
  } else {
    registrar->DisableExtension(raws_pinned_ubo::kExtensionId,
                                {disable_reason::DISABLE_USER_ACTION});
  }
  return GetSandiumUblockToggleState(profile) == desired;
}

'''


def transform_native(src):
    src = exactly_once(src, '#include "extensions/browser/crx_installer.h"\n',
                      '#include "extensions/browser/crx_installer.h"\n'
                      '#include "extensions/browser/disable_reason.h"\n'
                      '#include "extensions/browser/extension_prefs.h"\n'
                      '#include "extensions/browser/extension_registrar.h"\n')
    src = exactly_once(src, '#include "extensions/browser/extension_registry.h"\n'
                           '#include "extensions/browser/extension_system.h"',
                      '#include "extensions/browser/extension_registry.h"\n'
                      '#include "extensions/browser/extension_system.h"\n'
                      '#include "extensions/browser/management_policy.h"')
    src = exactly_once(src, '};\n\n}  // namespace\n\n\n'
                           'std::optional<base::FilePath> GetFileUnderDownloads(',
                      '};\n\n' + REGISTRY_LOGIC + '}  // namespace\n\n'
                      'std::optional<base::FilePath> GetFileUnderDownloads(')
    return exactly_once(src, 'DEFINE_JNI(ExtensionUtilBridge)', '''static jint JNI_ExtensionUtilBridge_GetBundledUblockState(JNIEnv* env,
                                                         Profile* profile) {
  return static_cast<jint>(extensions::GetSandiumUblockToggleState(profile));
}

static bool JNI_ExtensionUtilBridge_SetBundledUblockEnabled(JNIEnv* env,
                                                            Profile* profile,
                                                            bool enable) {
  return extensions::SetSandiumUblockEnabled(profile, enable);
}

DEFINE_JNI(ExtensionUtilBridge)''')


def transform_java(src):
    return exactly_once(src, '    @NativeMethods\n    interface Natives {',
                        '''    /** 0 unavailable, 1 setting up, 2 disabled, 3 enabled, or 4 not installed. */
    public static int getBundledUblockState(Profile profile) {
        return ExtensionUtilBridgeJni.get().getBundledUblockState(profile);
    }

    /** Changes an existing eligible installation. Never installs it. */
    public static boolean setBundledUblockEnabled(Profile profile, boolean enabled) {
        return ExtensionUtilBridgeJni.get().setBundledUblockEnabled(profile, enabled);
    }

    @NativeMethods
    interface Natives {
        int getBundledUblockState(@JniType("Profile*") Profile profile);
        boolean setBundledUblockEnabled(@JniType("Profile*") Profile profile, boolean enabled);
''')


def stage(src):
    roots = ((NATIVE, transform_native), (JAVA, transform_java))
    writes = []
    for rel, transform in roots:
        path = Path(src) / rel
        before, after = PINS[rel]
        if path.is_symlink() or not path.is_file() or sha256(path.read_bytes()).hexdigest() != before:
            raise ValueError("Unexpected #1671 uBlock toggle preimage: " + rel)
        replacement = transform(path.read_text()).encode("utf-8")
        if sha256(replacement).hexdigest() != after:
            raise ValueError("Unexpected #1671 uBlock toggle postimage: " + rel)
        writes.append((path, replacement))
    for path, data in writes:
        path.write_bytes(data)
