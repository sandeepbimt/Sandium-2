"""Align the two #1692 uBO installation routes to the same signed package."""
from hashlib import sha256
from pathlib import Path
import argparse

HEADER = "extensions/browser/raws_pinned_ubo.h"
MANUAL = "chrome/browser/extensions/api/developer_private/developer_private_functions.cc"
MV2 = "extensions/browser/manifest_v2_handler.cc"
IMPL = "chrome/browser/extensions/external_provider_impl.cc"
MANAGER = "chrome/browser/extensions/external_provider_manager.cc"
BRIDGE = "chrome/browser/ui/android/extensions/extension_util_bridge.cc"
HEADER_BEFORE = "fc274cd1e8471f1fed14b7a0a2b915f7c1f30ee08790012f2600629bda18b21c"
MV2_BEFORE = "c4a098c6f08217ea9638cfb628564366c7c73c7da63af28152fc33aa57358c04"

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"Expected one reviewed anchor: {old[:130]}")
    return s.replace(old, new, 1)

def transform(name, s):
    if name in (HEADER, MV2):
        want = HEADER_BEFORE if name == HEADER else MV2_BEFORE
        if sha256(s.encode()).hexdigest() != want:
            raise ValueError("Unexpected #1692 source postimage: " + name)
    if name == HEADER:
        s = once(s, '#include <string_view>', '#include <cstddef>\n#include <string_view>')
        return once(s, 'inline constexpr char kVersion[] = "1.77.4";',
                    'inline constexpr char kVersion[] = "1.77.4";\n'
                    'inline constexpr std::size_t kCrxSize = 6133658;')
    if name == MANUAL:
        return once(s, "if (bytes.size() != 6127282u) {",
                    "if (bytes.size() != raws_pinned_ubo::kCrxSize) {")
    if name == MV2:
        return once(s, """    return false;
  }
#endif
  return manifest_v2_util::IsExtensionAffected(extension);""",
                    """    return false;
  }
  // The Android app bundle uses a removable external-pref location.
  // Only recognize the current signed publisher package with the app's
  // default-install marker. This is not a CRX admission or policy override.
  if (raws_pinned_ubo::IsPinnedManifest(
          extension.manifest_version(),
          extension.is_extension() && extension.was_installed_by_default() &&
              extension.location() == mojom::ManifestLocation::kExternalPref,
          extension.id(), extension.version().GetString(),
          extension.public_key())) {
    return false;
  }
#endif
  return manifest_v2_util::IsExtensionAffected(extension);""")
    if name == IMPL:
        s = once(s, "constexpr int64_t kBundledUblockSize = 6133658;\n", "")
        s = once(s, """      region.size != kBundledUblockSize) {
    return {};
  }
  std::string bytes(kBundledUblockSize, '\\0');""",
                    """      region.size != static_cast<int64_t>(raws_pinned_ubo::kCrxSize)) {
    LOG(ERROR) << "SandiumBundledUblock: asset open or length check failed";
    return {};
  }
  std::string bytes(raws_pinned_ubo::kCrxSize, '\\0');""")
        return once(s, """      !base::ImportantFileWriter::WriteFileAtomically(path, bytes)) {
    return {};
  }
  return path;""",
                    """      !base::ImportantFileWriter::WriteFileAtomically(path, bytes)) {
    LOG(ERROR) << "SandiumBundledUblock: asset verification or staging failed";
    return {};
  }
  return path;""")
    if name == MANAGER:
        return once(s, """  if (error != std::nullopt) {
    // When installation is finished, the extension should not remain in the""",
                    """  if (error != std::nullopt) {
#if BUILDFLAG(IS_ANDROID)
    if (extension_id == raws_pinned_ubo::kExtensionId) {
      LOG(ERROR) << "SandiumBundledUblock: external install failed; type="
                 << static_cast<int>(error->type())
                 << " detail=" << static_cast<int>(error->detail());
    }
#endif
    // When installation is finished, the extension should not remain in the""")
    if name == BRIDGE:
        s = once(s, "constexpr size_t kPinnedWelcomeCrxSize = 6133658;\n", "")
        if s.count("kPinnedWelcomeCrxSize") != 3:
            raise ValueError("Unexpected legacy Welcome package-size checks")
        return s.replace("kPinnedWelcomeCrxSize", "raws_pinned_ubo::kCrxSize")
    raise ValueError(name)

def stage(root):
    # Check all inputs before writing any source.
    updates = [(root / name, transform(name, (root / name).read_text()))
               for name in (HEADER, MANUAL, MV2, IMPL, MANAGER, BRIDGE)]
    for p, after in updates:
        p.write_text(after)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    stage(parser.parse_args().source)
