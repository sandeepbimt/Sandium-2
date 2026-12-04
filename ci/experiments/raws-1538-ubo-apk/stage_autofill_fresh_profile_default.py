"""Use the selected Android autofill provider on an eligible Sandium first run."""

from hashlib import sha256
from pathlib import Path

UI = "chrome/browser/ui/autofill/"
FACTORY = UI + "autofill_client_provider_factory.cc"
PROVIDER = UI + "autofill_client_provider.cc"
HEADER = UI + "autofill_client_provider.h"
GN = UI + "BUILD.gn"
UTILS = ("chrome/browser/autofill/android/java/src/org/chromium/chrome/browser/"
         "autofill/AutofillClientProviderUtils.java")

PINS = {
    FACTORY: ("676ead6497f30997a64f97c6e31ef803f5feb0519f1bf13df24b06bb55aee4c3", "7a3c0bd1d04c077a0494cee6babff1870ac560d6172e92adcf7b0b1649e52809"),
    PROVIDER: ("2c128e9d51a645a1ab21113895bc6a431779c2abce30dcea92dda05d83c72ab5", "f6cdae2f7307ad183435d88b949533b08cd7f3a5809277373fb510f34af42295"),
    HEADER: ("f109766d65503c4f014fe88fe461fdfae625908bbaac03007f19b48e43431b46", "5ca9e2d1bd3341211bb0d6bc031b69e7bb9813ecef07c27bd20c35642d1c2312"),
    GN: ("a36929f7971dfe07c665cc2261ae9f09364ee0ee4d9a350a75da66139a558795", "94f2b67e09407e0e52deeea3d7c3cec69b5ec3d685f0c69b41b5c03473890c79"),
    UTILS: ("d37743c72b2e3daac84ca4a5ee775a12b40d193b3267a1ae97d48e0d0db847f7", "e54f3427ae8d623ef5a62a6dcb2a6e138cc72781896190efe42d60aae02884e9"),
}


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected fresh-profile Autofill source: " + old[:130])
    return s.replace(old, new, 1)


def factory(s):
    s = once(s, '''#include "chrome/browser/autofill/sms_otp_service_factory.h"
#endif''', '''#include "chrome/browser/autofill/sms_otp_service_factory.h"
#include "chrome/browser/policy/profile_policy_connector.h"
#include "components/policy/core/common/policy_service.h"
#endif''')
    s = once(s, """namespace autofill {

// static""", """namespace autofill {
namespace {

#if BUILDFLAG(IS_ANDROID)
bool CanChooseFreshProfileDefault(const Profile& profile) {
  if (!profile.IsRegularProfile() || !profile.IsNewProfile()) {
    return false;
  }
  // Policy defaults are not authoritative until the providers have loaded.
  const auto* connector = profile.GetProfilePolicyConnector();
  const auto* service = connector ? connector->policy_service() : nullptr;
  return service &&
         service->IsInitializationComplete(policy::POLICY_DOMAIN_CHROME) &&
         service->IsFirstPolicyLoadComplete(policy::POLICY_DOMAIN_CHROME);
}
#endif  // BUILDFLAG(IS_ANDROID)

}  // namespace

// static""")
    return once(s, """  return std::make_unique<AutofillClientProvider>(
      Profile::FromBrowserContext(context)->GetPrefs());""", """  auto* profile = Profile::FromBrowserContext(context);
#if BUILDFLAG(IS_ANDROID)
  return std::make_unique<AutofillClientProvider>(
      profile->GetPrefs(), CanChooseFreshProfileDefault(*profile));
#else
  return std::make_unique<AutofillClientProvider>(profile->GetPrefs());
#endif""")


def provider(s):
    s = once(s, '#include "components/prefs/android/pref_service_android.h"\n',
                '#include "components/prefs/android/pref_service_android.h"\n'
                '#include "components/prefs/pref_service.h"\n')
    s = once(s, """    PrefService& prefs) {
  return static_cast<AndroidAutofillAvailabilityStatus>(
      Java_AutofillClientProviderUtils_getAndroidAutofillFrameworkAvailability(
          base::android::AttachCurrentThread(), &prefs));
}""", """    PrefService& prefs,
    bool allow_fresh_profile_default) {
  const bool may_default =
      allow_fresh_profile_default && !prefs.ReadOnly() &&
      !prefs.HasPrefPath(prefs::kAutofillUsingPlatformAutofill) &&
      !prefs.HasPrefPath(prefs::kAutofillThirdPartyPackageUsedForPlatformAutofill) &&
      prefs.IsUserModifiablePreference(prefs::kAutofillUsingPlatformAutofill) &&
      prefs.IsUserModifiablePreference(
          prefs::kAutofillThirdPartyPackageUsedForPlatformAutofill);
  return static_cast<AndroidAutofillAvailabilityStatus>(
      Java_AutofillClientProviderUtils_getAndroidAutofillFrameworkAvailabilityAtStartup(
          base::android::AttachCurrentThread(), &prefs, may_default));
}""")
    s = once(s, """bool UsesVirtualViewStructureForAutofill(PrefService& prefs) {
#if BUILDFLAG(IS_ANDROID)
  const AndroidAutofillAvailabilityStatus availability =
      GetAndroidAutofillAvailabilityStatus(prefs);""", """bool UsesVirtualViewStructureForAutofill(PrefService& prefs,
                                         bool allow_fresh_profile_default) {
#if BUILDFLAG(IS_ANDROID)
  const AndroidAutofillAvailabilityStatus availability =
      GetAndroidAutofillAvailabilityStatus(prefs, allow_fresh_profile_default);""")
    return once(s, """AutofillClientProvider::AutofillClientProvider(PrefService* prefs)
    : uses_platform_autofill_(
          UsesVirtualViewStructureForAutofill(CHECK_DEREF(prefs))) {""", """AutofillClientProvider::AutofillClientProvider(PrefService* prefs,
                                               bool allow_fresh_profile_default)
    : uses_platform_autofill_(UsesVirtualViewStructureForAutofill(
          CHECK_DEREF(prefs), allow_fresh_profile_default)) {""")


def header(s):
    return once(s, "  explicit AutofillClientProvider(PrefService* prefs);",
                """  explicit AutofillClientProvider(PrefService* prefs,
                                  bool allow_fresh_profile_default = false);""")


def gn(s):
    start = s.index('source_set("impl")')
    a, b = s[:start], s[start:]
    end = b.index('\n  } else {')
    impl, remaining = b[:end], b[end:]
    marker = '      "//chrome/browser/keyboard_accessory/android:impl",\n'
    impl = once(impl, marker, marker + '      "//chrome/browser/policy",\n')
    marker = '      "//components/password_manager/core/browser/features:password_features",\n'
    impl = once(impl, marker, marker + '      "//components/policy/core/common",\n'
                '      "//components/prefs",\n')
    b = impl + remaining
    return a + b


def utils(s):
    s = once(s, """            @JniType("PrefService*") PrefService prefs) {
        if (sAndroidAutofillFrameworkAvailabilityForTesting != null) {""", """            @JniType("PrefService*") PrefService prefs) {
        return getAndroidAutofillFrameworkAvailabilityAtStartup(prefs, false);
    }

    @CalledByNative
    private static int getAndroidAutofillFrameworkAvailabilityAtStartup(
            @JniType("PrefService*") PrefService prefs, boolean allowFreshProfileDefault) {
        if (sAndroidAutofillFrameworkAvailabilityForTesting != null) {""")
    s = once(s, """        if (autofillServicePackage == null) {
            return AndroidAutofillAvailabilityStatus.UNKNOWN_ANDROID_AUTOFILL_SERVICE;""",
             """        if (autofillServicePackage == null || autofillServicePackage.isEmpty()) {
            return AndroidAutofillAvailabilityStatus.UNKNOWN_ANDROID_AUTOFILL_SERVICE;""")
    return once(s, """        // If the user explicitly chose the current Autofill Service before, use it again.""",
                """        if (allowFreshProfileDefault
                && "io.github.sandeepbimt.raws".equals(
                        ContextUtils.getApplicationContext().getPackageName())
                && AutofillManagerWrapper.isEnabled(manager)) {
            // Use only the provider Android already has enabled. The caller
            // persists the resulting availability, not an optimistic opt-in.
            return AndroidAutofillAvailabilityStatus.AVAILABLE;
        }
        // If the user explicitly chose the current Autofill Service before, use it again.""")


TRANSFORMS = {FACTORY: factory, PROVIDER: provider, HEADER: header, GN: gn, UTILS: utils}


def stage(root):
    writes = []
    for name, (before, after) in PINS.items():
        path = Path(root) / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing expected fresh-profile Autofill owner: " + name)
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != before:
            raise ValueError("Unexpected #1671 Autofill preimage: " + name)
        result = TRANSFORMS[name](raw.decode("utf-8")).encode("utf-8")
        if sha256(result).hexdigest() != after:
            raise ValueError("Unexpected fresh-profile Autofill postimage: " + name)
        writes.append((path, result))
    for path, data in writes:
        path.write_bytes(data)
