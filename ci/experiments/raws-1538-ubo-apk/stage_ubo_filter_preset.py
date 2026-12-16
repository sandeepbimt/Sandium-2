"""Stage only initial prefs for an explicit verified Sandium uBO install."""
import hashlib
import json
from pathlib import Path
import re

PRESET_SHA = 'be6f2243c4bf97a0e15b073ce0064a95b3b7a4db642b4ab1be433ec89a15a683'
CC = 'extensions/browser/crx_installer.cc'
HEADER = 'extensions/browser/crx_installer.h'
GN = 'extensions/browser/BUILD.gn'
WELCOME = 'chrome/browser/ui/android/extensions/extension_util_bridge.cc'
MANAGER = 'chrome/browser/extensions/api/developer_private/developer_private_functions.cc'

def replace(s, old, new):
    if s.count(old) != 1:
        raise ValueError("uBlock preset source drift at " + repr(old))
    return s.replace(old, new, 1)

def transform(src, preset):
    raw = preset.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PRESET_SHA:
        raise ValueError('Wrong approved uBlock preset')
    data = json.loads(raw)
    lists = data['selectedFilterLists']
    if (data['scope'] != 'fresh-install-only' or
        data['suspendUntilListsAreLoaded'] is not True or
        len(set(lists)) != len(lists) or 'ublock-badware' not in lists or
        not all(re.fullmatch(r'[A-Za-z0-9_-]+', key) for key in lists)):
        raise ValueError('Invalid approved uBlock preset shape')
    sources = {}
    def read(path):
        f = src/path
        if f.is_symlink() or not f.is_file():
            raise ValueError("Missing uBlock preset source: " + path)
        return f.read_text()

    fn = read(CC)
    fn = replace(fn, '#include "extensions/browser/extension_prefs_factory.h"',
        '''#if BUILDFLAG(IS_ANDROID)
#include "base/task/bind_post_task.h"
#include "components/value_store/value_store.h"
#include "extensions/browser/api/storage/storage_frontend.h"
#endif
#include "extensions/browser/extension_prefs_factory.h"''')
    old = '''void CrxInstaller::ReportSuccessFromUIThread() {
  DCHECK_CURRENTLY_ON(BrowserThread::UI);

  if (!browser_context_) {
    return;
  }

  extension()->permissions_data()->BindToCurrentThread();'''
    keys = '\n'.join('                             "' + k + '",' for k in lists).rstrip(',')
    fn = replace(fn, old, '''void CrxInstaller::ReportSuccessFromUIThread() {
  DCHECK_CURRENTLY_ON(BrowserThread::UI);
  if (!browser_context_) {
    return;
  }
#if BUILDFLAG(IS_ANDROID)
  // The signed archive has already passed the pinned SHA-256 check. Only
  // explicit Sandium install entry points opt into the fresh-install preset.
  if (raws_seed_ubo_preset_ && !browser_context_->IsOffTheRecord() &&
      !update_from_settings_page_ && !current_version_.IsValid() &&
      !ExtensionRegistry::Get(browser_context_)->GetInstalledExtension(
          extension()->id()) &&
      raws_pinned_ubo::IsPinnedManifest(
          extension()->manifest_version(),
          extension()->is_extension() &&
              extension()->location() == mojom::ManifestLocation::kInternal,
          extension()->id(), extension()->version().GetString(),
          extension()->public_key())) {
    auto* storage = StorageFrontend::Get(browser_context_);
    if (storage && storage->IsStorageEnabled(settings_namespace::LOCAL)) {
      // Run the empty check and seed in the same storage task. A concurrent
      // install must not replace an existing extension's preferences.
      storage->RunWithStorage(
          extension_, settings_namespace::LOCAL,
          base::BindOnce(
              [](base::OnceClosure continue_install,
                 value_store::ValueStore* store) {
                if (store) {
                  auto snapshot = store->Get();
                  if (snapshot.status().ok() && snapshot.settings().empty()) {
                    base::ListValue lists;
                    for (const char* key : {
''' + keys + '''}) {
                      lists.Append(key);
                    }
                    base::DictValue defaults;
                    defaults.Set("selectedFilterLists", std::move(lists));
                    defaults.Set("suspendUntilListsAreLoaded", true);
                    auto result = store->Set(value_store::ValueStore::DEFAULTS,
                                             defaults);
                    if (!result.status().ok()) {
                      LOG(WARNING) << "Could not seed uBlock Origin defaults";
                    }
                  } else if (!snapshot.status().ok()) {
                    LOG(WARNING) << "Could not read uBlock Origin defaults";
                  }
                }
                // Registration (and thus first startup) stays on UI and
                // comes strictly after the storage callback finishes.
                std::move(continue_install).Run();
              },
              base::BindPostTask(
                  content::GetUIThreadTaskRunner({}),
                  base::BindOnce(&CrxInstaller::FinalizeSuccessfulInstall,
                                 base::WrapRefCounted(this)))));
      return;
    }
  }
#endif
  FinalizeSuccessfulInstall();
}

void CrxInstaller::FinalizeSuccessfulInstall() {
  DCHECK_CURRENTLY_ON(BrowserThread::UI);
  if (!browser_context_) {
    return;
  }

  extension()->permissions_data()->BindToCurrentThread();''')
    sources[CC] = fn
    h = replace(read(HEADER), '  void SetRawSPinnedUboDownload();', '''  void SetRawSPinnedUboDownload();
  void set_raws_seed_ubo_preset() { raws_seed_ubo_preset_ = true; }''')
    h = replace(h, '  void ReportSuccessFromUIThread();', '''  void ReportSuccessFromUIThread();
  void FinalizeSuccessfulInstall();''')
    h = replace(h, '  bool raws_pinned_ubo_download_ = false;', '''  bool raws_pinned_ubo_download_ = false;
  bool raws_seed_ubo_preset_ = false;''')
    sources[HEADER] = h
    gn = read(GN)
    m = re.search(r'(?ms)^source_set\("crx_installer"\) \{.*?^\}', gn)
    if m is None:
        raise ValueError('Missing reviewed CRX installer GN target')
    block = m.group()
    new = replace(block, '  if (is_chromeos) {', '''  if (is_android) {
    deps += [
      "//components/value_store",
      "//extensions/browser/api/storage",
      "//extensions/browser/api/storage:settings_namespace",
    ]
  }

  if (is_chromeos) {''')
    sources[GN] = gn[:m.start()] + new + gn[m.end():]
    for path, anchor, handle in [
        (WELCOME, '    installer->set_expected_id(raws_pinned_ubo::kExtensionId);', 'installer'),
        (MANAGER, '  installer_->set_expected_id(raws_pinned_ubo::kExtensionId);', 'installer_'),
    ]:
        current = read(path)
        indent = re.match(r' *', anchor).group()
        sources[path] = replace(current, anchor, anchor + '\n' + indent
                                + handle + '->set_raws_seed_ubo_preset();')
    return sources

def stage(src, preset):
    for path, data in transform(Path(src), Path(preset)).items():
        (Path(src)/path).write_text(data)
