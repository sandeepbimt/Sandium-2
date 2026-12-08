#!/usr/bin/env python3
"""Avoid eager usage accounting on the already-unlimited signed uBO cache write."""
from pathlib import Path
import argparse
from hashlib import sha256

DIR = Path('extensions/browser/api/storage')
CC = DIR / 'settings_storage_quota_enforcer.cc'
HH = DIR / 'settings_storage_quota_enforcer.h'
CACHE = DIR / 'local_value_store_cache.cc'
PINNED = Path('extensions/browser/raws_pinned_ubo.h')
PRE = {
    CC: 'abefd23d0c36094cac9f2502dcbd2e0ea8e60856e46ecdfcc59207d5ab1fadcf',
    HH: '1ee8cee6585130b736dfc177a9e901cdb6c2c317e1006caa5f92b11436519727',
    CACHE: 'e885a461236bb361dc4b92f16f759a82bfd0bb9270b8e5c9ed480266fca99671',
}
NEW = '''  // An already-unlimited, pinned uBO refresh of its single managed-cache
  // key does not require a quota decision. Keep writes and callbacks on the
  // original sequence, and calculate current usage on the next actual query.
  // Other keys, writes that enforce limits, and an initialized ledger use
  // the original path below.
  if (defer_pinned_admin_cache_accounting_ && !usage_calculated_ &&
      (options & IGNORE_QUOTA) && values.size() == 1 &&
      values.Find("cachedManagedStorage")) {
#if BUILDFLAG(IS_ANDROID)
    const bool tracing = ATrace_isEnabled();
    if (tracing) {
      ATrace_beginSection("SandiumUbo.AdminCacheWrite.DeferredAccounting");
    }
#endif
    WriteResult result = HandleResult(delegate_->Set(options, values));
#if BUILDFLAG(IS_ANDROID)
    if (tracing) {
      ATrace_endSection();
    }
#endif
    return result;
  }
'''

def one(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Expected one reviewed occurrence of {old!r}')
    return text.replace(old, new, 1)

def transform(path, payload):
    if sha256(payload).hexdigest() != PRE[path]:
        raise ValueError(f'Unexpected pinned preimage: {path}')
    t=payload.decode()
    if path == HH:
        t=one(t, '      std::unique_ptr<value_store::ValueStore> delegate);',
              '      std::unique_ptr<value_store::ValueStore> delegate,\n'
              '      bool defer_pinned_admin_cache_accounting = false);')
        t=one(t, '  const Limits limits_;\n', '  const Limits limits_;\n'
                 '  const bool defer_pinned_admin_cache_accounting_;\n')
    elif path == CC:
        t=one(t, '#include "extensions/common/extension_api.h"\n',
              '#include "extensions/common/extension_api.h"\n'
              '#include "build/build_config.h"\n\n'
              '#if BUILDFLAG(IS_ANDROID)\n#include <android/trace.h>\n#endif\n')
        t=one(t, '''    std::unique_ptr<ValueStore> delegate)
    : limits_(limits),
      delegate_(std::move(delegate)),''', '''    std::unique_ptr<ValueStore> delegate,
    bool defer_pinned_admin_cache_accounting)
    : limits_(limits),
      defer_pinned_admin_cache_accounting_(defer_pinned_admin_cache_accounting),
      delegate_(std::move(delegate)),''')
        a='''    const base::DictValue& values) {
  LazyCalculateUsage();'''
        t=one(t,a,'    const base::DictValue& values) {\n'+NEW+'  LazyCalculateUsage();')
    else:
        a='#include "extensions/common/permissions/permissions_data.h"\n'
        t=one(t,a,a+'#include "build/build_config.h"\n\n'
                     '#if BUILDFLAG(IS_ANDROID)\n'
                     '#include "extensions/browser/raws_pinned_ubo.h"\n#endif\n')
        a='''  std::unique_ptr<SettingsStorageQuotaEnforcer> storage(
      new SettingsStorageQuotaEnforcer(quota_, std::move(store)));'''
        b='''  bool defer_pinned_admin_cache_accounting = false;
#if BUILDFLAG(IS_ANDROID)
  defer_pinned_admin_cache_accounting =
      extension->id() == raws_pinned_ubo::kExtensionId &&
      extension->manifest_version() == 2 &&
      extension->version().GetString() == raws_pinned_ubo::kVersion &&
      extension->public_key() == raws_pinned_ubo::kSigningPublicKey &&
      extension->permissions_data()->HasAPIPermission(
          mojom::APIPermissionID::kUnlimitedStorage);
#endif
  std::unique_ptr<SettingsStorageQuotaEnforcer> storage(
      new SettingsStorageQuotaEnforcer(quota_, std::move(store),
                                       defer_pinned_admin_cache_accounting));'''
        t=one(t,a,b)
    return t.encode()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('--check',action='store_true')
    a=p.parse_args()
    pinned=(a.src/PINNED).read_text()
    if any(k not in pinned for k in ('kExtensionId[]','kVersion[] = "1.77.4"','kSigningPublicKey[]')):
        raise ValueError('Expected exact pinned uBO identity interface')
    outputs={}
    for path in PRE:
        f=a.src/path
        if f.is_symlink() or not f.is_file():
            raise ValueError(f'Missing exact source: {path}')
        outputs[f]=transform(path,f.read_bytes())
    for f,data in outputs.items():
        if not a.check:
            f.write_bytes(data)
        print('SANDIUM_UBO_DEFER_UNUSED_QUOTA_ACCOUNTING=1',f.relative_to(a.src),sha256(data).hexdigest())

if __name__=='__main__':
    main()
